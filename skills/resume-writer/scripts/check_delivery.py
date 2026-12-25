#!/usr/bin/env python3
"""Zero-dependency delivery quality gate checker for visual resume and ATS HTML/PDF files.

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
import unicodedata
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

LEAKED_LABEL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("迁移句:", re.compile(r"迁移句\s*[:：]")),
    ("迁移说明:", re.compile(r"迁移说明\s*[:：]")),
    ("可迁移性:", re.compile(r"可迁移性\s*[:：]")),
    ("对应 JD:", re.compile(r"对应\s*JD\s*[:：]", re.IGNORECASE)),
    ("岗位映射:", re.compile(r"岗位映射\s*[:：]")),
    ("旧版标记", re.compile(r"旧版简历|旧版草稿|旧版\s*[:：]|[\[\【（(]旧版[\]\】）)]")),
    ("半成品", re.compile(r"半成品")),
    ("占位符", re.compile(r"占位符")),
    ("保留作参考", re.compile(r"保留作参考")),
    ("TBD", re.compile(r"\bTBD\b", re.IGNORECASE)),
    ("TODO", re.compile(r"\bTODO\b", re.IGNORECASE)),
    ("FIXME", re.compile(r"\bFIXME\b", re.IGNORECASE)),
    ("DEMO watermark", re.compile(r"DEMO\s*[·・.]\s*虚构示例内容")),
    ("[待补", re.compile(r"[\[\【]待补")),
    ("待确认", re.compile(r"待确认")),
)

UNRESOLVED_PLACEHOLDER_RE = re.compile(r"\{\{[^{}\n]{1,64}\}\}")

EMPTY_BUZZWORDS: tuple[str, ...] = (
    "赋能",
    "闭环",
    "抓手",
    "拉通",
    "组合拳",
    "深度参与",
    "全面负责",
    "深入理解",
)

CORRUPTED_CHAR_RANGES: tuple[tuple[int, int, str], ...] = (
    (0x2F00, 0x2FDF, "Kangxi Radical (U+2F00..U+2FDF)"),
    (0x2E80, 0x2EFF, "CJK Radicals Supplement (U+2E80..U+2EFF)"),
    (0xE000, 0xF8FF, "Private Use Area (U+E000..U+F8FF)"),
)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

CJK_OR_FULLWIDTH_CLASS = (
    r"\u3000-\u303f\u3040-\u309f\u30a0-\u30ff"
    r"\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef"
)
_CJK_TO_NON_CJK_SPACE_RE = re.compile(rf"([{CJK_OR_FULLWIDTH_CLASS}])\s+([^\s{CJK_OR_FULLWIDTH_CLASS}])")
_NON_CJK_TO_CJK_SPACE_RE = re.compile(rf"([^\s{CJK_OR_FULLWIDTH_CLASS}])\s+([{CJK_OR_FULLWIDTH_CLASS}])")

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

VALID_MODES = ("resume", "ats")
FACTS_REQUIRED_KEYS = {
    "schema_version",
    "vault_meta",
    "profile",
    "education",
    "experience",
    "projects",
    "campus",
    "skills",
    "awards",
    "confirmed_claims",
    "pending_claims",
    "display_preferences",
}
FACTS_LIST_KEYS = {
    "education",
    "experience",
    "projects",
    "campus",
    "skills",
    "awards",
    "confirmed_claims",
    "pending_claims",
}
FACTS_MAPPING_KEYS = {"vault_meta", "profile", "display_preferences"}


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


class DeliveryHTMLParser(HTMLParser):
    """Extract visible text (excluding scripts/styles/no-print toolbars) and structural facts."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.visible_parts: list[str] = []
        self.style_blocks: list[str] = []
        self.h1_texts: list[str] = []
        self.h2_texts: list[str] = []
        self.img_count = 0
        self.svg_count = 0
        self.table_count = 0
        self.aside_count = 0
        self.sidebar_class_found = False
        self.data_theme: str | None = None
        self.sections: list[str] = []
        self.project_entries: list[dict[str, bool]] = []
        self.rendered_entries: dict[str, list[str]] = {
            "experience": [],
            "education": [],
            "campus": [],
            "awards": [],
        }

        self._open_stack: list[tuple[str, bool, bool, str | None]] = []
        self._ignored_depth = 0
        self._in_style = False
        self._capture_h1: list[str] | None = None
        self._capture_h2: list[str] | None = None
        self._current_project: dict[str, bool] | None = None
        self._entry_capture_stack: list[tuple[str, list[str]]] = []

    def _append_sep(self) -> None:
        if self._ignored_depth == 0:
            if self.visible_parts and not self.visible_parts[-1].endswith(" "):
                self.visible_parts.append(" ")
            for _, parts in self._entry_capture_stack:
                if parts and not parts[-1].endswith(" "):
                    parts.append(" ")

    @staticmethod
    def _entry_kind_for_classes(classes: set[str]) -> str | None:
        if "entry-experience" in classes:
            return "experience"
        if "entry-education" in classes or "sidebar-edu-item" in classes:
            return "education"
        if "entry-campus" in classes:
            return "campus"
        if "award-row" in classes or "sidebar-award-item" in classes or "ats-award-line" in classes:
            return "awards"
        return None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        classes = set(attr_map.get("class", "").split())

        if tag == "html" and "data-theme" in attr_map:
            self.data_theme = attr_map["data-theme"].strip().lower()

        if tag == "style":
            self._in_style = True

        ignored_here = (
            tag in {"head", "script", "style", "template", "svg"}
            or "no-print" in classes
            or "export-bar" in classes
            or "export-bar-ats" in classes
        )

        entry_kind: str | None = None
        if self._ignored_depth == 0:
            if tag == "img":
                self.img_count += 1
            elif tag == "svg":
                self.svg_count += 1
            elif tag == "table":
                self.table_count += 1
            elif tag == "aside":
                self.aside_count += 1
            if "sidebar" in classes or "resume-two-col" in classes:
                self.sidebar_class_found = True
            if tag == "section":
                self.sections.append(attr_map.get("data-section", ""))
            if "entry-project" in classes:
                entry = {"has_context": False}
                self.project_entries.append(entry)
                self._current_project = entry
            if self._current_project is not None and "entry-context" in classes:
                self._current_project["has_context"] = True
            if not ignored_here:
                entry_kind = self._entry_kind_for_classes(classes)

        if tag in VOID_HTML_TAGS:
            if tag == "br":
                self._append_sep()
            return

        is_project = self._ignored_depth == 0 and ("entry-project" in classes)
        is_h1 = self._ignored_depth == 0 and not ignored_here and tag == "h1"
        is_h2 = self._ignored_depth == 0 and not ignored_here and tag == "h2"
        self._open_stack.append((tag, ignored_here, is_project, entry_kind))

        if ignored_here:
            self._ignored_depth += 1
            return

        if entry_kind is not None:
            self._entry_capture_stack.append((entry_kind, []))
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
                for p_tag, ignored_here, is_project, entry_kind in reversed(popped):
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
                    if entry_kind is not None and self._entry_capture_stack:
                        cap_kind, cap_parts = self._entry_capture_stack.pop()
                        entry_text = re.sub(r"\s+", " ", "".join(cap_parts)).strip()
                        if entry_text:
                            self.rendered_entries[cap_kind].append(entry_text)
                    if is_project:
                        self._current_project = None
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
            for _, parts in self._entry_capture_stack:
                parts.append(data)


# ========== Lightweight Stdlib YAML Parser for 13-key facts.yaml ==========

def _strip_yaml_comment(line: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            continue
        if ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx].rstrip()
    return line.rstrip()


def _parse_yaml_scalar(raw: str) -> Any:
    val = raw.strip()
    if val == "" or val in {"null", "Null", "NULL", "~"}:
        return None
    if val == "[]":
        return []
    if val == "{}":
        return {}
    if val in {"true", "True", "TRUE"}:
        return True
    if val in {"false", "False", "FALSE"}:
        return False
    if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
        inner = val[1:-1]
        return (
            inner.replace('\\"', '"')
            .replace("\\n", "\n")
            .replace("\\t", "\t")
            .replace("\\\\", "\\")
        )
    if len(val) >= 2 and val[0] == "'" and val[-1] == "'":
        return val[1:-1].replace("''", "'")
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        try:
            parsed = json.loads(val)
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            pass
        return [_parse_yaml_scalar(part) for part in inner.split(",") if part.strip()]
    return val


def _split_key_value(content: str) -> tuple[str, str] | None:
    in_single = False
    in_double = False
    for idx, ch in enumerate(content):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == ":" and not in_single and not in_double:
            if idx + 1 == len(content) or content[idx + 1].isspace():
                key = content[:idx].strip().strip('"').strip("'")
                rest = content[idx + 1 :].strip()
                return key, rest
    return None


def parse_facts_yaml(text: str) -> dict[str, Any]:
    """Parse standard 2-space block YAML used by 13-key facts.yaml without PyYAML."""
    lines: list[tuple[int, str]] = []
    for raw_line in text.splitlines():
        cleaned = _strip_yaml_comment(raw_line)
        if not cleaned.strip():
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        lines.append((indent, cleaned.lstrip(" ")))

    def parse_block(idx: int, min_indent: int) -> tuple[Any, int]:
        if idx >= len(lines) or lines[idx][0] < min_indent:
            return None, idx
        block_indent = lines[idx][0]
        if lines[idx][1].startswith("- ") or lines[idx][1] == "-":
            result_list: list[Any] = []
            while idx < len(lines) and lines[idx][0] == block_indent and (
                lines[idx][1].startswith("- ") or lines[idx][1] == "-"
            ):
                item_content = lines[idx][1][2:].strip() if lines[idx][1].startswith("- ") else ""
                idx += 1
                if not item_content:
                    nested, idx = parse_block(idx, block_indent + 1)
                    result_list.append(nested)
                    continue
                kv = _split_key_value(item_content)
                if kv is not None:
                    item_dict: dict[str, Any] = {}
                    k, v_raw = kv
                    if v_raw == "":
                        next_min = block_indent + 2
                        nested, idx = parse_block(idx, next_min)
                        item_dict[k] = nested
                    else:
                        item_dict[k] = _parse_yaml_scalar(v_raw)
                    while idx < len(lines) and lines[idx][0] > block_indent:
                        sub_indent = lines[idx][0]
                        sub_kv = _split_key_value(lines[idx][1])
                        if sub_kv is None:
                            idx += 1
                            continue
                        sk, sv_raw = sub_kv
                        idx += 1
                        if sv_raw == "":
                            next_min = sub_indent if (
                                idx < len(lines)
                                and lines[idx][0] == sub_indent
                                and (lines[idx][1].startswith("- ") or lines[idx][1] == "-")
                            ) else sub_indent + 1
                            nested, idx = parse_block(idx, next_min)
                            item_dict[sk] = nested
                        else:
                            item_dict[sk] = _parse_yaml_scalar(sv_raw)
                    result_list.append(item_dict)
                else:
                    result_list.append(_parse_yaml_scalar(item_content))
            return result_list, idx

        result_dict: dict[str, Any] = {}
        while idx < len(lines) and lines[idx][0] == block_indent:
            kv = _split_key_value(lines[idx][1])
            if kv is None:
                idx += 1
                continue
            k, v_raw = kv
            idx += 1
            if v_raw == "":
                next_min = block_indent if (
                    idx < len(lines)
                    and lines[idx][0] == block_indent
                    and (lines[idx][1].startswith("- ") or lines[idx][1] == "-")
                ) else block_indent + 1
                nested, idx = parse_block(idx, next_min)
                result_dict[k] = nested
            else:
                result_dict[k] = _parse_yaml_scalar(v_raw)
        return result_dict, idx

    parsed, _ = parse_block(0, 0)
    return parsed if isinstance(parsed, dict) else {}


def validate_facts_shape(facts: dict[str, Any]) -> list[str]:
    """Check the supported facts.yaml top-level contract before trusting it."""
    errors: list[str] = []
    missing = sorted(FACTS_REQUIRED_KEYS - set(facts))
    if missing:
        errors.append("missing required top-level key(s): " + ", ".join(missing))
    if "schema_version" in facts and not isinstance(facts["schema_version"], str):
        errors.append("schema_version must be a string")

    for key in FACTS_MAPPING_KEYS:
        if key in facts and not isinstance(facts[key], dict):
            errors.append(f"{key} must be a mapping")
    for key in FACTS_LIST_KEYS:
        if key in facts and not isinstance(facts[key], list):
            errors.append(f"{key} must be a list")
    if "resume_feedback_queue" in facts and not isinstance(facts["resume_feedback_queue"], list):
        errors.append("resume_feedback_queue must be a list")

    display_preferences = facts.get("display_preferences")
    if isinstance(display_preferences, dict):
        for key in ("hidden_sections", "hidden_entry_ids"):
            if key in display_preferences and not isinstance(display_preferences[key], list):
                errors.append(f"display_preferences.{key} must be a list")

    for key in FACTS_LIST_KEYS | {"resume_feedback_queue"}:
        value = facts.get(key)
        if isinstance(value, list) and any(not isinstance(item, dict) for item in value):
            errors.append(f"{key} entries must be mappings")

    return errors


# ========== Text Matching & PDF Extraction Helpers ==========

def normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def normalize_pdf_text(text: str) -> str:
    collapsed = normalize_space(text)
    collapsed = _CJK_TO_NON_CJK_SPACE_RE.sub(r"\1\2", collapsed)
    return _NON_CJK_TO_CJK_SPACE_RE.sub(r"\1\2", collapsed)


def normalize_order_key(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text)
    return re.sub(r"[\s\u200b-\u200f\ufeff\xad]+", "", normalized)


def contains_fact(haystack: str, needle: str) -> bool:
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


# ========== Core Verification Routines ==========

def check_html(
    html_text: str,
    mode: str,
    facts: dict[str, Any] | None,
    checks: list[CheckResult],
) -> tuple[DeliveryHTMLParser, str]:
    if mode not in VALID_MODES:
        raise ValueError(f"Unsupported mode {mode!r}; expected one of {', '.join(VALID_MODES)}")

    parser = DeliveryHTMLParser()
    parser.feed(html_text)
    parser.close()

    visible_text = normalize_space(" ".join(parser.visible_parts))
    css_text = "\n".join(parser.style_blocks)

    # P0: Non-empty visible body
    if len(visible_text) >= 20:
        checks.append(CheckResult("non_empty_body", "P0", "pass", f"Visible text length is {len(visible_text)} chars"))
    else:
        checks.append(CheckResult("non_empty_body", "P0", "fail", "HTML body is empty or too short (< 20 chars)"))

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

    # P0: Leaked internal working labels
    leaked: list[str] = []
    for label, pat in LEAKED_LABEL_PATTERNS:
        if pat.search(visible_text):
            leaked.append(label)
    if not leaked:
        checks.append(CheckResult("no_leaked_labels", "P0", "pass", "No internal working labels or draft markers leaked"))
    else:
        checks.append(
            CheckResult(
                "no_leaked_labels",
                "P0",
                "fail",
                f"Leaked internal label(s) found in deliverable: {', '.join(leaked)}",
            )
        )

    # P0: ATS structural compliance
    if mode == "ats":
        ats_issues: list[str] = []
        if parser.data_theme == "sidebar-navy":
            ats_issues.append("data-theme is 'sidebar-navy' (two-column)")
        if parser.aside_count > 0 or parser.sidebar_class_found:
            ats_issues.append("sidebar/aside two-column markup detected")
        if parser.img_count > 0:
            ats_issues.append(f"contains {parser.img_count} <img> element(s)")
        if parser.svg_count > 0:
            ats_issues.append(f"contains {parser.svg_count} <svg> element(s)")
        if parser.table_count > 0:
            ats_issues.append(f"contains {parser.table_count} <table> layout element(s)")
        if re.search(
            r"(?:grid-template-columns\s*:\s*(?:repeat\s*\(\s*[2-9]|[^;{}]*\S+\s+\S+)|column-count\s*:\s*[2-9]|columns\s*:\s*[2-9])",
            css_text,
            re.IGNORECASE,
        ):
            ats_issues.append("multi-column CSS grid/columns detected")
        if re.search(r"position\s*:\s*fixed\b", css_text, re.IGNORECASE):
            ats_issues.append("position: fixed CSS detected")
        if re.search(r"overflow(?:-x|-y)?\s*:\s*hidden\b", css_text, re.IGNORECASE):
            ats_issues.append("overflow: hidden CSS detected")
        if len(parser.h1_texts) != 1:
            ats_issues.append(f"expected exactly 1 <h1>, found {len(parser.h1_texts)}")

        if not ats_issues:
            checks.append(CheckResult("ats_structure", "P0", "pass", "Strict single-column ATS structure verified"))
        else:
            checks.append(
                CheckResult(
                    "ats_structure",
                    "P0",
                    "fail",
                    "ATS structural violation(s): " + "; ".join(ats_issues),
                )
            )

    # P0: Hard-facts alignment vs facts.yaml
    if facts is not None:
        _check_hard_facts(visible_text, facts, parser, checks)

    # P1: Empty buzzword warnings
    buzz_hits = [word for word in EMPTY_BUZZWORDS if word in visible_text]
    if not buzz_hits:
        checks.append(CheckResult("no_empty_buzzwords", "P1", "pass", "No banned empty buzzwords detected"))
    else:
        checks.append(
            CheckResult(
                "no_empty_buzzwords",
                "P1",
                "warn",
                f"Empty buzzword(s) found (replace with concrete actions/outcomes): {', '.join(buzz_hits)}",
            )
        )

    # P1: One-line project context warning
    if parser.project_entries:
        missing_ctx = sum(1 for entry in parser.project_entries if not entry["has_context"])
        if missing_ctx == 0:
            checks.append(
                CheckResult(
                    "project_context",
                    "P1",
                    "pass",
                    f"All {len(parser.project_entries)} project entry(ies) include one-line context",
                )
            )
        else:
            checks.append(
                CheckResult(
                    "project_context",
                    "P1",
                    "warn",
                    f"{missing_ctx} of {len(parser.project_entries)} project entry(ies) missing one-line context",
                )
            )

    return parser, visible_text


def _entry_matches_fact_item(entry_text: str, fact_item: dict[str, Any], fields: tuple[str, ...]) -> bool:
    checked = 0
    for field in fields:
        val = fact_item.get(field)
        if isinstance(val, str) and val.strip():
            checked += 1
            if not contains_fact(entry_text, val):
                return False
    return checked > 0


def _check_hard_facts(
    visible_text: str,
    facts: dict[str, Any],
    parser: DeliveryHTMLParser,
    checks: list[CheckResult],
) -> None:
    display_prefs = facts.get("display_preferences")
    if not isinstance(display_prefs, dict):
        display_prefs = {}
    hidden_entries = {str(x) for x in (display_prefs.get("hidden_entry_ids") or []) if x}
    hidden_sections = {str(x) for x in (display_prefs.get("hidden_sections") or []) if x}
    rendered_sections = set(parser.sections)

    mismatches: list[str] = []

    profile = facts.get("profile")
    if isinstance(profile, dict):
        for field in ("name", "email", "phone"):
            val = profile.get(field)
            if isinstance(val, str) and val.strip():
                if not contains_fact(visible_text, val):
                    mismatches.append(f"profile.{field}={val!r}")

    section_specs: tuple[tuple[str, tuple[str, ...], bool], ...] = (
        ("education", ("school", "degree", "major", "dates"), True),
        ("experience", ("company", "role", "dates"), True),
        ("campus", ("org", "role", "dates"), False),
        ("awards", ("name", "issuer", "date"), False),
    )

    for sec, fields, always_fallback in section_specs:
        raw_items = [item for item in (facts.get(sec) or []) if isinstance(item, dict)]
        visible_items = (
            []
            if sec in hidden_sections
            else [item for item in raw_items if str(item.get("id") or "") not in hidden_entries]
        )
        rendered_list = parser.rendered_entries.get(sec, [])

        if rendered_list:
            if sec in hidden_sections:
                mismatches.append(f"hidden section '{sec}' was rendered")
                continue
            for idx, entry_text in enumerate(rendered_list, start=1):
                matched_items = [fi for fi in visible_items if _entry_matches_fact_item(entry_text, fi, fields)]
                if not matched_items:
                    snippet = entry_text[:48]
                    mismatches.append(f"{sec}[{idx}] unmatched/tampered: {snippet!r}")
                elif sec == "education" and re.search(r"\bGPA\s*[:：]", entry_text, re.IGNORECASE):
                    source_gpas = [
                        str(fi.get("gpa")).strip()
                        for fi in matched_items
                        if fi.get("gpa") is not None and str(fi.get("gpa")).strip()
                    ]
                    if source_gpas and not any(contains_fact(entry_text, gpa) for gpa in source_gpas):
                        mismatches.append(f"education[{idx}].gpa does not match facts.yaml")
        elif not rendered_sections and (always_fallback or sec in rendered_sections):
            for item in visible_items:
                for field in fields:
                    val = item.get(field)
                    if isinstance(val, str) and val.strip() and not contains_fact(visible_text, val):
                        mismatches.append(f"{sec}.{field}={val!r}")

    if not mismatches:
        checks.append(CheckResult("hard_facts_match", "P0", "pass", "Hard facts match facts.yaml verbatim"))
    else:
        checks.append(
            CheckResult(
                "hard_facts_match",
                "P0",
                "fail",
                f"Hard facts missing or tampered vs facts.yaml: {', '.join(mismatches[:8])}",
            )
        )

    # P0: Ensure hidden claims (include_in_resume: false) did not leak
    leaked_hidden: list[str] = []
    for claim in facts.get("confirmed_claims") or []:
        if not isinstance(claim, dict):
            continue
        if claim.get("include_in_resume") is False:
            text = claim.get("claim")
            if isinstance(text, str) and len(text.strip()) >= 8 and contains_fact(visible_text, text):
                leaked_hidden.append(str(claim.get("claim_id") or text[:24]))
    if not leaked_hidden:
        checks.append(CheckResult("hidden_claims_isolated", "P0", "pass", "No hidden claims leaked into deliverable"))
    else:
        checks.append(
            CheckResult(
                "hidden_claims_isolated",
                "P0",
                "fail",
                f"Claim(s) marked include_in_resume=false leaked into deliverable: {', '.join(leaked_hidden)}",
            )
        )


def check_pdf(
    pdf_path: Path,
    mode: str,
    max_pages: int,
    parser: DeliveryHTMLParser | None,
    html_visible_text: str | None,
    facts: dict[str, Any] | None,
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
    elif page_count > max_pages:
        checks.append(
            CheckResult(
                "pdf_page_count",
                "P0",
                "fail",
                f"PDF has {page_count} pages, exceeding --max-pages {max_pages}",
            )
        )
    else:
        checks.append(CheckResult("pdf_page_count", "P0", "pass", f"PDF has {page_count} page(s) (limit {max_pages})"))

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

    key_targets: list[tuple[str, str]] = []
    if facts and isinstance(facts.get("profile"), dict):
        for field in ("name", "email"):
            val = facts["profile"].get(field)
            if isinstance(val, str) and val.strip():
                key_targets.append((field, val.strip()))
    if not key_targets and parser is not None:
        if parser.h1_texts:
            key_targets.append(("h1", parser.h1_texts[0]))
        if html_visible_text:
            em = EMAIL_RE.search(html_visible_text)
            if em:
                key_targets.append(("email", em.group(0)))

    missing_keys = [f"{k}={v!r}" for k, v in key_targets if not contains_fact(text, v)]
    if not missing_keys:
        checks.append(CheckResult("pdf_key_identity", "P0", "pass", "Key identity fields verified in PDF text layer"))
    else:
        checks.append(
            CheckResult(
                "pdf_key_identity",
                "P0",
                "fail",
                f"Key field(s) missing from extracted PDF text: {', '.join(missing_keys)}",
            )
        )

    if mode == "ats" and parser is not None:
        headings = [*parser.h1_texts, *parser.h2_texts]
        norm_pdf = normalize_order_key(text)
        cursor = 0
        out_of_order: str | None = None
        for h in headings:
            key = normalize_order_key(h)
            if not key:
                continue
            pos = norm_pdf.find(key, cursor)
            if pos < 0:
                out_of_order = h
                break
            cursor = pos + len(key)
        if out_of_order is None:
            checks.append(CheckResult("pdf_reading_order", "P0", "pass", "PDF heading order matches ATS HTML order"))
        else:
            checks.append(
                CheckResult(
                    "pdf_reading_order",
                    "P0",
                    "fail",
                    f"ATS heading missing or out of order in PDF text: {out_of_order!r}",
                )
            )


def run_delivery_checks(
    mode: str,
    html_path: Path,
    pdf_path: Path | None = None,
    facts_path: Path | None = None,
    max_pages: int = 2,
) -> dict[str, Any]:
    if mode not in VALID_MODES:
        raise ValueError(f"Unsupported mode {mode!r}; expected one of {', '.join(VALID_MODES)}")

    html_path = html_path.expanduser()
    pdf_path = pdf_path.expanduser() if pdf_path is not None else None
    facts_path = facts_path.expanduser() if facts_path is not None else None

    checks: list[CheckResult] = []
    facts_data: dict[str, Any] | None = None

    if facts_path is not None:
        try:
            facts_text = facts_path.read_text(encoding="utf-8-sig")
            facts_data = parse_facts_yaml(facts_text)
            schema_errors = validate_facts_shape(facts_data)
            if schema_errors:
                checks.append(
                    CheckResult(
                        "facts_schema",
                        "P0",
                        "fail",
                        "facts.yaml is not a supported archive: " + "; ".join(schema_errors),
                    )
                )
                facts_data = None
            else:
                checks.append(
                    CheckResult("facts_schema", "P0", "pass", "facts.yaml top-level structure is supported")
                )
        except OSError as exc:
            checks.append(CheckResult("facts_file", "P0", "fail", f"Cannot read facts file {facts_path}: {exc}"))

    parser: DeliveryHTMLParser | None = None
    visible_text: str | None = None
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
        parser, visible_text = check_html(html_text, mode=mode, facts=facts_data, checks=checks)

    if facts_path is None:
        checks.append(
            CheckResult(
                "hard_facts_unverified",
                "P1",
                "warn",
                "No facts.yaml supplied; identity, hidden-entry, and claim-source checks were not performed",
            )
        )

    if pdf_path is not None:
        check_pdf(
            pdf_path=pdf_path,
            mode=mode,
            max_pages=max_pages,
            parser=parser,
            html_visible_text=visible_text,
            facts=facts_data,
            checks=checks,
        )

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
        "facts": str(facts_path.resolve()) if (facts_path and facts_path.exists()) else (str(facts_path) if facts_path else None),
        "summary": counts,
        "p0_failures": p0_failures,
        "warnings": warnings,
        "checks": [c.as_dict() for c in checks],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Automated quality gate checker for visual resume and ATS HTML/PDF deliverables."
    )
    parser.add_argument("--mode", required=True, choices=VALID_MODES, help="Check mode: 'resume' or 'ats'")
    parser.add_argument("--html", required=True, type=Path, help="Path to HTML deliverable")
    parser.add_argument("--pdf", default=None, type=Path, help="Optional path to exported PDF")
    parser.add_argument("--facts", default=None, type=Path, help="Optional path to facts.yaml for hard-facts check")
    parser.add_argument("--max-pages", default=2, type=int, help="Max allowed PDF pages for resume/ats (default: 2)")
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
        mode=args.mode,
        html_path=args.html.expanduser(),
        pdf_path=args.pdf.expanduser() if args.pdf else None,
        facts_path=args.facts.expanduser() if args.facts else None,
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
