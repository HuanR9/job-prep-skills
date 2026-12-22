#!/usr/bin/env python3
"""Zero-dependency delivery quality gate checker for mock-interview report HTML/PDF files.

Uses Python 3 standard library only, with optional automatic feature detection
for pdfinfo, pdftotext, pypdf, and fitz (PyMuPDF).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

# Allows official round-confidence label "待确认" in interview reports while blocking
# leaked internal tags, draft markers, and unresolved placeholders.
REPORT_LEAKED_LABEL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("迁移句:", re.compile(r"迁移句\s*[:：]")),
    ("迁移说明:", re.compile(r"迁移说明\s*[:：]")),
    ("可迁移性:", re.compile(r"可迁移性\s*[:：]")),
    ("对应 JD:", re.compile(r"对应\s*JD\s*[:：]", re.IGNORECASE)),
    ("岗位映射:", re.compile(r"岗位映射\s*[:：]")),
    ("旧版标记", re.compile(r"旧版简历|旧版草稿|旧版\s*[:：]|[\[\【（(]旧版[\]\】）)]")),
    ("半成品", re.compile(r"半成品")),
    ("占位符", re.compile(r"占位符")),
    ("保留作参考", re.compile(r"保留作参考")),
    ("[待补", re.compile(r"[\[\【]待补")),
    ("TBD", re.compile(r"\bTBD\b", re.IGNORECASE)),
    ("TODO", re.compile(r"\bTODO\b", re.IGNORECASE)),
    ("FIXME", re.compile(r"\bFIXME\b", re.IGNORECASE)),
    ("DEMO watermark", re.compile(r"DEMO\s*[·・.]\s*虚构示例内容")),
)

UNRESOLVED_PLACEHOLDER_RE = re.compile(r"\{\{[^{}\n]{1,64}\}\}")

CORRUPTED_CHAR_RANGES: tuple[tuple[int, int, str], ...] = (
    (0x2F00, 0x2FDF, "Kangxi Radical (U+2F00..U+2FDF)"),
    (0x2E80, 0x2EFF, "CJK Radicals Supplement (U+2E80..U+2EFF)"),
    (0xE000, 0xF8FF, "Private Use Area (U+E000..U+F8FF)"),
)

CJK_OR_FULLWIDTH_CLASS = (
    r"\u3000-\u303f\u3040-\u309f\u30a0-\u30ff"
    r"\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef"
)
_CJK_TO_NON_CJK_SPACE_RE = re.compile(
    rf"([{CJK_OR_FULLWIDTH_CLASS}])\s+([^\s{CJK_OR_FULLWIDTH_CLASS}])"
)
_NON_CJK_TO_CJK_SPACE_RE = re.compile(
    rf"([^\s{CJK_OR_FULLWIDTH_CLASS}])\s+([{CJK_OR_FULLWIDTH_CLASS}])"
)

HTML_BLOCK_TAGS = {
    "address", "article", "aside", "blockquote", "br", "dd", "div", "dl", "dt",
    "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6",
    "header", "hr", "li", "main", "nav", "ol", "p", "pre", "section",
    "table", "tbody", "td", "tfoot", "th", "thead", "tr", "ul",
}
VOID_HTML_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}

REQUIRED_REPORT_SECTIONS = ("overall", "dimensions", "rounds")


@dataclass
class CheckResult:
    name: str
    severity: str  # P0 | P1 | P2
    status: str  # pass | warn | fail
    message: str

    def as_dict(self) -> dict[str, str]:
        return {
            "name": self.name,
            "severity": self.severity,
            "status": self.status,
            "message": self.message,
        }


class ReportHTMLParser(HTMLParser):
    """Extract visible report text (excluding scripts/styles/no-print toolbars) and structural markers."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.visible_parts: list[str] = []
        self.style_blocks: list[str] = []
        self.h1_texts: list[str] = []
        self.h2_texts: list[str] = []
        self.sections: list[str] = []

        self._open_stack: list[tuple[str, bool]] = []
        self._ignored_depth = 0
        self._in_style = False
        self._capture_h1: list[str] | None = None
        self._capture_h2: list[str] | None = None

    def _append_sep(self) -> None:
        if self._ignored_depth == 0:
            if self.visible_parts and not self.visible_parts[-1].endswith(" "):
                self.visible_parts.append(" ")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        classes = set(attr_map.get("class", "").split())

        if tag == "style":
            self._in_style = True

        ignored_here = (
            tag in {"head", "script", "style", "template", "svg"}
            or "no-print" in classes
            or "export-bar" in classes
        )

        if self._ignored_depth == 0 and tag == "section":
            self.sections.append(attr_map.get("data-section", ""))

        if tag in VOID_HTML_TAGS:
            if tag == "br":
                self._append_sep()
            return

        is_h1 = self._ignored_depth == 0 and not ignored_here and tag == "h1"
        is_h2 = self._ignored_depth == 0 and not ignored_here and tag == "h2"
        self._open_stack.append((tag, ignored_here))

        if ignored_here:
            self._ignored_depth += 1
            return

        if tag in HTML_BLOCK_TAGS:
            self._append_sep()
        if is_h1:
            self._capture_h1 = []
        elif is_h2:
            self._capture_h2 = []

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() not in VOID_HTML_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "style":
            self._in_style = False
        if tag in VOID_HTML_TAGS:
            return
        for idx in range(len(self._open_stack) - 1, -1, -1):
            if self._open_stack[idx][0] == tag:
                popped = self._open_stack[idx:]
                del self._open_stack[idx:]
                for p_tag, ignored_here in reversed(popped):
                    if p_tag == "h1" and self._capture_h1 is not None:
                        text = re.sub(r"\s+", " ", "".join(self._capture_h1)).strip()
                        if text:
                            self.h1_texts.append(text)
                        self._capture_h1 = None
                    if p_tag == "h2" and self._capture_h2 is not None:
                        text = re.sub(r"\s+", " ", "".join(self._capture_h2)).strip()
                        if text:
                            self.h2_texts.append(text)
                        self._capture_h2 = None
                    if ignored_here and self._ignored_depth:
                        self._ignored_depth -= 1
                    elif p_tag in HTML_BLOCK_TAGS:
                        self._append_sep()
                break

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self.style_blocks.append(data)
            return
        if self._ignored_depth:
            return
        if data:
            self.visible_parts.append(data)
            if self._capture_h1 is not None:
                self._capture_h1.append(data)
            if self._capture_h2 is not None:
                self._capture_h2.append(data)


def normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def normalize_pdf_text(text: str) -> str:
    collapsed = normalize_space(text)
    collapsed = _CJK_TO_NON_CJK_SPACE_RE.sub(r"\1\2", collapsed)
    return _NON_CJK_TO_CJK_SPACE_RE.sub(r"\1\2", collapsed)


def contains_text(haystack: str, needle: str) -> bool:
    n = normalize_space(needle)
    if not n:
        return True
    if n in haystack or n in normalize_space(haystack):
        return True
    return normalize_pdf_text(n) in normalize_pdf_text(haystack)


def _extract_pdf_info(pdf_path: Path) -> tuple[int | None, str, str]:
    """Return (page_count, extracted_text, extractor_name)."""
    page_count: int | None = None
    text = ""
    extractor = "none"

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
                    page_count = int(m.group(1))
        except (OSError, subprocess.SubprocessError):
            pass

    pdftotext = shutil.which("pdftotext")
    if pdftotext:
        try:
            proc = subprocess.run(
                [pdftotext, "-enc", "UTF-8", str(pdf_path), "-"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
            )
            if proc.returncode == 0:
                text = proc.stdout
                extractor = "pdftotext"
        except (OSError, subprocess.SubprocessError):
            pass

    if page_count is None or extractor == "none":
        try:
            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(str(pdf_path))
            if page_count is None:
                page_count = len(reader.pages)
            if extractor == "none":
                text = "\n".join(page.extract_text() or "" for page in reader.pages)
                extractor = "pypdf"
        except Exception:
            pass

    if page_count is None or extractor == "none":
        try:
            import fitz  # type: ignore

            with fitz.open(str(pdf_path)) as doc:
                if page_count is None:
                    page_count = len(doc)
                if extractor == "none":
                    text = "\n".join(page.get_text() or "" for page in doc)
                    extractor = "fitz"
        except Exception:
            pass

    if page_count is None or extractor == "none":
        try:
            raw = pdf_path.read_bytes()
            if page_count is None:
                pages = re.findall(rb"/Type\s*/Page(?![sA-Za-z])", raw)
                if pages:
                    page_count = len(pages)
            if extractor == "none":
                decoded = raw.decode("latin-1", errors="ignore")
                pieces = [
                    m.group(1).replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
                    for m in re.finditer(r"\(((?:\\.|[^()\\])*)\)\s*T[Jj]", decoded)
                ]
                text = "\n".join(pieces)
                extractor = "raw_fallback"
        except OSError:
            pass

    return page_count, text, extractor


def check_html(html_text: str, checks: list[CheckResult]) -> tuple[ReportHTMLParser, str]:
    parser = ReportHTMLParser()
    parser.feed(html_text)
    parser.close()

    visible_text = normalize_space(" ".join(parser.visible_parts))
    css_text = "\n".join(parser.style_blocks)

    # P0: Non-empty visible body
    if len(visible_text) >= 20:
        checks.append(
            CheckResult("non_empty_body", "P0", "pass", f"Visible text length is {len(visible_text)} chars")
        )
    else:
        checks.append(
            CheckResult("non_empty_body", "P0", "fail", "HTML body is empty or too short (< 20 chars)")
        )

    # P0: Print CSS present
    if re.search(r"@media\s+print\b", css_text, re.IGNORECASE):
        checks.append(CheckResult("print_styles", "P0", "pass", "Found @media print rules"))
    else:
        checks.append(CheckResult("print_styles", "P0", "fail", "Missing @media print styles for PDF export"))

    # P0: Unresolved template tokens {{...}}
    html_no_script = re.sub(r"<script\b[^>]*>.*?</script>", "", html_text, flags=re.IGNORECASE | re.DOTALL)
    tokens = sorted(set(UNRESOLVED_PLACEHOLDER_RE.findall(html_no_script)))
    if not tokens:
        checks.append(CheckResult("no_unresolved_tokens", "P0", "pass", "No unresolved {{...}} placeholders"))
    else:
        checks.append(
            CheckResult(
                "no_unresolved_tokens",
                "P0",
                "fail",
                f"Unresolved template placeholder(s): {', '.join(tokens[:6])}",
            )
        )

    # P0: Leaked internal working labels (allows official round-confidence label "待确认")
    leaked = [label for label, pat in REPORT_LEAKED_LABEL_PATTERNS if pat.search(visible_text)]
    if not leaked:
        checks.append(
            CheckResult("no_leaked_labels", "P0", "pass", "No internal working labels or draft markers leaked")
        )
    else:
        checks.append(
            CheckResult(
                "no_leaked_labels",
                "P0",
                "fail",
                f"Leaked internal label(s) found in report: {', '.join(leaked)}",
            )
        )

    # P0: Core interview report sections present
    missing_sections = [sec for sec in REQUIRED_REPORT_SECTIONS if sec not in parser.sections]
    if not missing_sections:
        checks.append(CheckResult("report_structure", "P0", "pass", "Core interview report sections present"))
    else:
        checks.append(
            CheckResult(
                "report_structure",
                "P0",
                "fail",
                f"Report missing required core section(s): {', '.join(missing_sections)}",
            )
        )

    return parser, visible_text


def check_pdf(
    pdf_path: Path,
    parser: ReportHTMLParser | None,
    max_pages: int | None,
    checks: list[CheckResult],
) -> None:
    if not pdf_path.is_file():
        checks.append(CheckResult("pdf_exists", "P0", "fail", f"PDF file not found: {pdf_path}"))
        return
    try:
        header = pdf_path.read_bytes()[:5]
    except OSError as exc:
        checks.append(CheckResult("pdf_exists", "P0", "fail", f"Cannot read PDF: {exc}"))
        return
    if header != b"%PDF-":
        checks.append(CheckResult("pdf_exists", "P0", "fail", "File is not a valid PDF (missing %PDF- header)"))
        return

    page_count, text, extractor = _extract_pdf_info(pdf_path)

    if page_count is None or page_count <= 0:
        checks.append(CheckResult("pdf_page_count", "P0", "fail", "Could not detect any pages in PDF"))
    elif max_pages is not None and max_pages > 0 and page_count > max_pages:
        checks.append(
            CheckResult(
                "pdf_page_count",
                "P0",
                "fail",
                f"PDF has {page_count} pages, exceeding --max-pages {max_pages}",
            )
        )
    else:
        limit_note = f" (limit {max_pages})" if max_pages else ""
        checks.append(CheckResult("pdf_page_count", "P0", "pass", f"PDF has {page_count} page(s){limit_note}"))

    if text.strip():
        checks.append(
            CheckResult(
                "pdf_text_extracted",
                "P0",
                "pass",
                f"Extracted {len(text.strip())} chars via {extractor}",
            )
        )
    else:
        checks.append(
            CheckResult(
                "pdf_text_extracted",
                "P0",
                "fail",
                f"No extractable text in PDF (extractor={extractor}); may be blank or rasterized",
            )
        )
        return

    glyph_issues: list[str] = []
    if "\ufffd" in text:
        glyph_issues.append("replacement char U+FFFD")
    for low, high, label in CORRUPTED_CHAR_RANGES:
        hits = [ch for ch in text if low <= ord(ch) <= high]
        if hits:
            uniq = list(dict.fromkeys(hits))[:4]
            codes = ", ".join(f"U+{ord(c):04X}" for c in uniq)
            glyph_issues.append(f"{label}: {''.join(uniq)!r} ({codes})")
    if not glyph_issues:
        checks.append(CheckResult("pdf_text_quality", "P0", "pass", "No garbled glyphs, Kangxi radicals, or PUA chars"))
    else:
        checks.append(CheckResult("pdf_text_quality", "P0", "fail", "; ".join(glyph_issues)))

    if parser is not None and parser.h1_texts:
        title_text = parser.h1_texts[0]
        if contains_text(text, title_text):
            checks.append(CheckResult("pdf_key_identity", "P0", "pass", "Report title verified in PDF text layer"))
        else:
            checks.append(
                CheckResult(
                    "pdf_key_identity",
                    "P0",
                    "fail",
                    f"Report title missing from extracted PDF text: h1={title_text!r}",
                )
            )


def run_delivery_checks(
    html_path: Path,
    pdf_path: Path | None = None,
    mode: str = "report",
    max_pages: int | None = None,
) -> dict[str, Any]:
    if mode != "report":
        raise ValueError(f"Unsupported mode {mode!r}; mock-interview only supports 'report'")

    html_path = html_path.expanduser()
    pdf_path = pdf_path.expanduser() if pdf_path is not None else None

    checks: list[CheckResult] = []
    parser: ReportHTMLParser | None = None
    try:
        raw_bytes = html_path.read_bytes()
        html_text = raw_bytes.decode("utf-8-sig")
    except OSError as exc:
        checks.append(CheckResult("html_file", "P0", "fail", f"Cannot read HTML file {html_path}: {exc}"))
        html_text = None
    except UnicodeDecodeError as exc:
        checks.append(CheckResult("html_utf8", "P0", "fail", f"HTML is not valid UTF-8: {exc}"))
        html_text = None

    if html_text is not None:
        parser, _ = check_html(html_text, checks=checks)

    if pdf_path is not None:
        check_pdf(pdf_path=pdf_path, parser=parser, max_pages=max_pages, checks=checks)

    counts = {s: sum(1 for c in checks if c.status == s) for s in ("pass", "warn", "fail")}
    p0_failures = [c.as_dict() for c in checks if c.status == "fail"]
    warnings = [c.as_dict() for c in checks if c.status == "warn"]
    ok = counts["fail"] == 0
    verdict = "block" if not ok else ("pass_with_warnings" if counts["warn"] > 0 else "pass")

    return {
        "ok": ok,
        "verdict": verdict,
        "mode": mode,
        "html": str(html_path.resolve()) if html_path.exists() else str(html_path),
        "pdf": str(pdf_path.resolve()) if (pdf_path and pdf_path.exists()) else (str(pdf_path) if pdf_path else None),
        "summary": counts,
        "p0_failures": p0_failures,
        "warnings": warnings,
        "checks": [c.as_dict() for c in checks],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Automated quality gate checker for mock-interview debrief report deliverables."
    )
    parser.add_argument(
        "--mode",
        default="report",
        choices=("report",),
        help="Check mode (default: report)",
    )
    parser.add_argument("--html", required=True, type=Path, help="Path to HTML report deliverable")
    parser.add_argument("--pdf", default=None, type=Path, help="Optional path to exported PDF")
    parser.add_argument(
        "--max-pages",
        default=None,
        type=int,
        help="Optional maximum allowed PDF pages for the report",
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Print structured JSON report")
    return parser


def ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    args = build_parser().parse_args(argv)
    report = run_delivery_checks(
        html_path=args.html.expanduser(),
        pdf_path=args.pdf.expanduser() if args.pdf else None,
        mode=args.mode,
        max_pages=args.max_pages,
    )
    if args.as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"[VERDICT] {report['verdict'].upper()} (mode={report['mode']})")
        for c in report["checks"]:
            print(f"  [{c['status'].upper()}][{c['severity']}] {c['name']}: {c['message']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
