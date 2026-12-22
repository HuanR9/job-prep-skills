#!/usr/bin/env python3
"""Optional headless HTML-to-PDF exporter with graceful browser-print fallback.

HARD SAFETY RULE:
NEVER discovers, references, or invokes /Applications/Google Chrome.app (or any
user-installed system Chrome app). Only uses:
  1. Explicit CHROME_FOR_TESTING env var (validated not to be system Google Chrome.app)
  2. Playwright Python API (bundled Chromium only, never channel='chrome')
  3. Playwright / Puppeteer local cache binaries (chrome-headless-shell / Chrome for Testing)
  4. WeasyPrint (optional CLI or Python package)

When none are available, never crashes — returns structured JSON with
fallback='browser_print' and exit code 0 (or 1 if --strict is passed).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

FORBIDDEN_PATH_PATTERNS = (
    # macOS system Chrome apps
    re.compile(r"/Applications/Google Chrome(?: Canary| Beta| Dev)?\.app(?:/|$)", re.IGNORECASE),
    re.compile(r"Google Chrome\.app/Contents/MacOS/Google Chrome$", re.IGNORECASE),
    # Windows system Chrome installations
    re.compile(r"(?:^|/)Program Files(?: \(x86\))?/Google/Chrome(?: Beta| Dev| SxS)?/Application/chrome\.exe$", re.IGNORECASE),
    re.compile(r"/AppData/Local/Google/Chrome(?: Beta| Dev| SxS)?/Application/chrome\.exe$", re.IGNORECASE),
    # Linux system Chrome installations
    re.compile(r"(?:^|/)(?:usr/bin|usr/local/bin|opt/google/chrome[^/]*)/google-chrome(?:-stable|-beta|-unstable)?$", re.IGNORECASE),
    re.compile(r"/opt/google/chrome/chrome$", re.IGNORECASE),
)

REVISION_RE = re.compile(r"(\d+)$")


def is_forbidden_browser_path(path: str | Path) -> bool:
    """Return True if path points to system Google Chrome.app (strictly forbidden)."""
    raw = str(path)
    candidates = [raw]
    try:
        candidates.append(str(Path(raw).expanduser().resolve()))
    except OSError:
        pass
    for candidate in candidates:
        normalized = candidate.replace("\\", "/")
        if "Google Chrome for Testing.app" in normalized:
            continue
        for pat in FORBIDDEN_PATH_PATTERNS:
            if pat.search(normalized):
                return True
    return False


def _is_executable(path: Path) -> bool:
    return path.is_file() and os.access(path, os.X_OK) and not is_forbidden_browser_path(path)


def _revision_sort_key(path: Path) -> tuple[int, str]:
    for part in reversed(path.parts):
        m = REVISION_RE.search(part)
        if m:
            return (int(m.group(1)), str(path))
    return (0, str(path))


def discover_cache_binaries(
    cache_roots: list[Path] | None = None,
    env: dict[str, str] | None = None,
) -> list[dict[str, str]]:
    """Discover Playwright/Puppeteer headless-shell and Chrome for Testing binaries."""
    env_map = os.environ if env is None else env
    found: list[dict[str, str]] = []
    seen: set[str] = set()

    # 1. Explicit CHROME_FOR_TESTING env var
    explicit = env_map.get("CHROME_FOR_TESTING", "").strip()
    if explicit:
        p = Path(explicit).expanduser()
        if _is_executable(p):
            resolved = str(p.resolve())
            seen.add(resolved)
            kind = "headless_shell" if "headless" in p.name.lower() else "chrome_for_testing"
            found.append({"kind": kind, "path": resolved, "source": "CHROME_FOR_TESTING"})

    # 2. Playwright / Puppeteer cache directories
    if cache_roots is None:
        roots: list[Path] = []
        pw_env = env_map.get("PLAYWRIGHT_BROWSERS_PATH", "").strip()
        if pw_env and pw_env != "0":
            roots.append(Path(pw_env).expanduser())
        home = Path.home()
        roots.extend(
            [
                home / "Library" / "Caches" / "ms-playwright",
                home / ".cache" / "ms-playwright",
                home / ".cache" / "puppeteer",
            ]
        )
        local_app_data = env_map.get("LOCALAPPDATA", "").strip()
        if local_app_data:
            roots.append(Path(local_app_data) / "ms-playwright")
            roots.append(Path(local_app_data) / "puppeteer")
    else:
        roots = list(cache_roots)

    shell_candidates: list[Path] = []
    cft_candidates: list[Path] = []
    for root in roots:
        if not root.is_dir():
            continue
        # Headless shell patterns
        for pattern in (
            "chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
            "chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell.exe",
            "chrome-headless-shell/*/chrome-headless-shell-*/chrome-headless-shell",
            "chrome-headless-shell/*/chrome-headless-shell-*/chrome-headless-shell.exe",
        ):
            shell_candidates.extend(root.glob(pattern))
        # Chrome for Testing patterns
        for pattern in (
            "chromium-*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
            "chromium-*/chrome-linux/chrome",
            "chromium-*/chrome-win*/chrome.exe",
            "chrome/*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
            "chrome/*/chrome-linux*/chrome",
            "chrome/*/chrome-win*/chrome.exe",
        ):
            cft_candidates.extend(root.glob(pattern))

    for kind, candidates in (("headless_shell", shell_candidates), ("chrome_for_testing", cft_candidates)):
        for p in sorted(candidates, key=_revision_sort_key, reverse=True):
            if not _is_executable(p):
                continue
            resolved = str(p.resolve())
            if resolved in seen:
                continue
            seen.add(resolved)
            found.append({"kind": kind, "path": resolved, "source": "browser_cache"})

    return found


def _pdf_looks_valid(pdf_path: Path) -> bool:
    try:
        if not pdf_path.is_file() or pdf_path.stat().st_size < 100:
            return False
        with pdf_path.open("rb") as fh:
            return fh.read(5) == b"%PDF-"
    except OSError:
        return False


def _export_with_chromium_binary(binary_info: dict[str, str], html_path: Path, pdf_path: Path) -> tuple[bool, str]:
    exe = binary_info["path"]
    if is_forbidden_browser_path(exe):
        return False, "Refused forbidden browser binary"
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    html_uri = html_path.resolve().as_uri()
    pdf_abs = str(pdf_path.resolve())

    cmd = [exe]
    if binary_info["kind"] == "chrome_for_testing":
        cmd.append("--headless=new")
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        cmd.append("--no-sandbox")
    cmd.extend(
        [
            "--disable-gpu",
            "--no-first-run",
            "--disable-extensions",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_abs}",
            html_uri,
        ]
    )
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"Chromium execution error: {exc}"

    if _pdf_looks_valid(pdf_path):
        return True, f"Exported via {binary_info['kind']}"
    err = (proc.stderr or proc.stdout or "").strip()[:300]
    return False, f"Chromium failed (rc={proc.returncode}): {err}"


def _export_with_playwright_python(html_path: Path, pdf_path: Path) -> tuple[bool, str]:
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except ImportError:
        return False, "playwright Python package not installed"

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    html_uri = html_path.resolve().as_uri()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                page.goto(html_uri, wait_until="load", timeout=30000)
                page.pdf(
                    path=str(pdf_path.resolve()),
                    format="A4",
                    print_background=True,
                    margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
                )
            finally:
                browser.close()
    except Exception as exc:
        return False, f"Playwright PDF export failed: {exc}"

    if _pdf_looks_valid(pdf_path):
        return True, "Exported via playwright-python"
    return False, "Playwright produced invalid or empty PDF"


def _export_with_weasyprint(html_path: Path, pdf_path: Path) -> tuple[bool, str]:
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    wp_cli = shutil.which("weasyprint")
    if wp_cli:
        try:
            proc = subprocess.run(
                [wp_cli, str(html_path.resolve()), str(pdf_path.resolve())],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=45,
            )
            if proc.returncode == 0 and _pdf_looks_valid(pdf_path):
                return True, "Exported via weasyprint CLI"
        except (OSError, subprocess.SubprocessError) as exc:
            return False, f"weasyprint CLI failed: {exc}"

    try:
        import weasyprint  # type: ignore

        weasyprint.HTML(filename=str(html_path.resolve())).write_pdf(str(pdf_path.resolve()))
        if _pdf_looks_valid(pdf_path):
            return True, "Exported via weasyprint Python API"
    except ImportError:
        return False, "weasyprint not installed"
    except Exception as exc:
        return False, f"weasyprint Python export failed: {exc}"
    return False, "weasyprint failed to produce valid PDF"


def _count_pdf_pages(pdf_path: Path) -> int | None:
    pdfinfo = shutil.which("pdfinfo")
    if pdfinfo:
        try:
            proc = subprocess.run(
                [pdfinfo, str(pdf_path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
            )
            if proc.returncode == 0:
                m = re.search(r"^Pages:\s*(\d+)", proc.stdout, re.MULTILINE)
                if m:
                    return int(m.group(1))
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        raw = pdf_path.read_bytes()
        matches = re.findall(rb"/Type\s*/Page(?![sA-Za-z])", raw)
        if matches:
            return len(matches)
    except OSError:
        pass
    return None


def _generate_previews(pdf_path: Path, preview_dir: Path) -> list[str]:
    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        return []
    preview_dir.mkdir(parents=True, exist_ok=True)
    prefix = preview_dir / f"{pdf_path.stem}-page"
    # Clean stale previews for this stem before generating
    for old in preview_dir.glob(f"{pdf_path.stem}-page-*.png"):
        old.unlink(missing_ok=True)
    try:
        proc = subprocess.run(
            [pdftoppm, "-png", "-r", "150", str(pdf_path.resolve()), str(prefix)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []
    return [str(p.resolve()) for p in sorted(preview_dir.glob(f"{pdf_path.stem}-page-*.png"))]


def export_html_to_pdf(
    html_path: Path,
    pdf_path: Path,
    preview_dir: Path | None = None,
    *,
    cache_roots: list[Path] | None = None,
    env: dict[str, str] | None = None,
    allow_playwright_python: bool = True,
    allow_weasyprint: bool = True,
) -> dict[str, Any]:
    """Attempt headless PDF export; return structured report (never raises on missing renderer)."""
    env_map = os.environ if env is None else env
    html_path = html_path.expanduser()
    pdf_path = pdf_path.expanduser()
    if preview_dir is not None:
        preview_dir = preview_dir.expanduser()
    html_abs = str(html_path.resolve())
    pdf_abs = str(pdf_path.resolve())

    if not html_path.is_file():
        return {
            "ok": False,
            "error": "html_not_found",
            "fallback": None,
            "renderer": None,
            "html": html_abs,
            "pdf": pdf_abs,
            "previews": [],
            "page_count": None,
            "message": f"Input HTML file does not exist: {html_abs}",
        }

    attempts: list[str] = []
    renderer_used: dict[str, str] | None = None

    disabled = env_map.get("JOB_PREP_DISABLE_RENDERERS", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }

    if not disabled:
        # 1. Explicit CHROME_FOR_TESTING or cached Playwright Chromium / headless shell
        binaries = discover_cache_binaries(cache_roots=cache_roots, env=env_map)
        for info in binaries:
            ok, msg = _export_with_chromium_binary(info, html_path, pdf_path)
            attempts.append(f"{info['kind']}({info['source']}): {msg}")
            if ok:
                renderer_used = info
                break

        # 2. Playwright Python API (bundled Chromium only)
        if renderer_used is None and allow_playwright_python:
            ok, msg = _export_with_playwright_python(html_path, pdf_path)
            attempts.append(f"playwright_python: {msg}")
            if ok:
                renderer_used = {"kind": "playwright_python", "path": "playwright", "source": "python"}

        # 3. WeasyPrint fallback
        if renderer_used is None and allow_weasyprint:
            ok, msg = _export_with_weasyprint(html_path, pdf_path)
            attempts.append(f"weasyprint: {msg}")
            if ok:
                renderer_used = {"kind": "weasyprint", "path": "weasyprint", "source": "weasyprint"}

    if renderer_used is not None:
        previews = _generate_previews(pdf_path, preview_dir) if preview_dir else []
        page_count = _count_pdf_pages(pdf_path)
        return {
            "ok": True,
            "fallback": None,
            "renderer": renderer_used,
            "html": html_abs,
            "pdf": pdf_abs,
            "page_count": page_count,
            "previews": previews,
            "message": f"PDF exported successfully via {renderer_used['kind']}.",
        }

    return {
        "ok": False,
        "fallback": "browser_print",
        "renderer": None,
        "html": html_abs,
        "pdf": pdf_abs,
        "page_count": None,
        "previews": [],
        "attempts": attempts,
        "message": (
            "未检测到 Playwright Chromium、Chrome for Testing 或 WeasyPrint（已遵守规则不启动系统 Google Chrome）。"
            "已自动降级：请用浏览器打开 HTML 后点击顶部「导出 PDF」（纸张 A4、边距无、勾选背景图形）。"
        ),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Export HTML to A4 PDF using Playwright/Chrome for Testing/WeasyPrint with graceful fallback."
    )
    parser.add_argument("--html", required=True, type=Path, help="Path to input HTML file")
    parser.add_argument("--pdf", required=True, type=Path, help="Path to output PDF file")
    parser.add_argument(
        "--preview-dir",
        default=None,
        type=Path,
        help="Optional directory to render per-page PNG previews (requires pdftoppm)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with non-zero code when no headless renderer is available",
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Print structured JSON output")
    return parser


def ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    args = build_parser().parse_args(argv)
    report = export_html_to_pdf(
        args.html.expanduser(),
        args.pdf.expanduser(),
        preview_dir=args.preview_dir.expanduser() if args.preview_dir else None,
    )

    if args.as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        if report["ok"]:
            pages_note = f" ({report['page_count']} pages)" if report.get("page_count") else ""
            print(f"[OK] {report['pdf']}{pages_note} via {report['renderer']['kind']}")
            if report["previews"]:
                print(f"[PREVIEWS] {', '.join(report['previews'])}")
        else:
            print(f"[FALLBACK] {report['message']}")

    if report.get("error") == "html_not_found":
        return 1
    if not report["ok"] and args.strict:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
