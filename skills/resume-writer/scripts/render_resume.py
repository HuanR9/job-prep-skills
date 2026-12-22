#!/usr/bin/env python3
"""Render self-contained resume HTML (visual themes and ATS single-column) from JSON.

Zero third-party dependencies (Python 3 standard library only).
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

VALID_THEMES = ("minimal", "classic", "sidebar-navy", "editorial", "ats")
DEFAULT_SECTIONS_ORDER = (
    "summary",
    "experience",
    "projects",
    "education",
    "campus",
    "skills",
    "awards",
)
SIDEBAR_SECTIONS = ("skills", "education", "awards")
HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
SAFE_PHOTO_URI_RE = re.compile(
    r"^data:image/(?:png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=\s]+$"
)
SAFE_URL_RE = re.compile(r"^(?:https?://|mailto:)", re.IGNORECASE)
UNRESOLVED_TOKEN_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"

SECTION_LABELS: dict[str, dict[str, str]] = {
    "zh": {
        "summary": "个人简介",
        "experience": "工作经历",
        "projects": "项目经历",
        "education": "教育背景",
        "campus": "校园经历",
        "skills": "专业技能",
        "awards": "荣誉奖项",
        "contact": "联系方式",
    },
    "en": {
        "summary": "Summary",
        "experience": "Experience",
        "projects": "Projects",
        "education": "Education",
        "campus": "Leadership & Campus",
        "skills": "Skills",
        "awards": "Awards & Honors",
        "contact": "Contact",
    },
}

UI_LABELS: dict[str, dict[str, str]] = {
    "zh": {
        "edit": "编辑模式",
        "exitEdit": "退出编辑",
        "densityCompact": "紧凑字距",
        "densityNormal": "标准字距",
        "export": "导出 PDF",
        "hint": "打印建议：纸张 A4 · 边距「无」· 勾选「背景图形」",
    },
    "en": {
        "edit": "Edit Mode",
        "exitEdit": "Done Editing",
        "densityCompact": "Compact Spacing",
        "densityNormal": "Normal Spacing",
        "export": "Export PDF",
        "hint": "Print tip: A4 · Margins: None · Enable Background graphics",
    },
}


def esc(value: Any) -> str:
    """Strictly HTML-escape arbitrary values."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def clean_str(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (int, float, bool)):
        return str(value)
    return str(value).strip()


def as_str_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    if isinstance(value, list):
        items: list[str] = []
        for item in value:
            if isinstance(item, dict):
                parts = [clean_str(v) for v in item.values() if clean_str(v)]
                if parts:
                    items.append(" — ".join(parts))
            else:
                text = clean_str(item)
                if text:
                    items.append(text)
        return items
    text = clean_str(value)
    return [text] if text else []


def validate_accent(accent: str | None) -> str | None:
    if not accent:
        return None
    accent = accent.strip()
    if not HEX_COLOR_RE.match(accent):
        raise ValueError(f"Invalid --accent hex color: {accent!r} (expected #RGB or #RRGGBB)")
    return accent


def sanitize_photo_uri(uri: Any) -> str | None:
    raw = clean_str(uri)
    if not raw:
        return None
    if not SAFE_PHOTO_URI_RE.match(raw):
        return None
    return re.sub(r"\s+", "", raw)


def sanitize_url(url: Any) -> str | None:
    raw = clean_str(url)
    if not raw:
        return None
    if SAFE_URL_RE.match(raw):
        return raw
    return None


def strip_css_block(template_text: str, start_marker: str, end_marker: str) -> str:
    pattern = re.compile(
        re.escape(start_marker) + r".*?" + re.escape(end_marker),
        re.DOTALL,
    )
    return pattern.sub("", template_text)


def normalize_lang(raw_lang: Any) -> str:
    val = clean_str(raw_lang).lower()
    if val.startswith("en"):
        return "en"
    return "zh"


def resolve_sections_order(data: dict[str, Any]) -> list[str]:
    raw_order = data.get("sections_order")
    order: list[str] = []
    if isinstance(raw_order, list):
        for item in raw_order:
            key = clean_str(item).lower()
            if key in DEFAULT_SECTIONS_ORDER and key not in order:
                order.append(key)
    for key in DEFAULT_SECTIONS_ORDER:
        if key not in order:
            order.append(key)
    return order


def _render_contact_items(profile: dict[str, Any], *, plain: bool = False) -> list[str]:
    items: list[str] = []
    for key in ("phone", "email", "location", "work_authorization"):
        val = clean_str(profile.get(key))
        if val:
            items.append(esc(val))
    links = profile.get("links")
    if isinstance(links, list):
        for link in links:
            if not isinstance(link, dict):
                continue
            label = clean_str(link.get("label"))
            safe_url = sanitize_url(link.get("url"))
            if safe_url and label:
                if plain:
                    items.append(f"{esc(label)}: {esc(safe_url)}")
                else:
                    items.append(
                        f'<a href="{esc(safe_url)}" target="_blank" rel="noopener noreferrer">{esc(label)}</a>'
                    )
            elif safe_url:
                if plain:
                    items.append(esc(safe_url))
                else:
                    items.append(
                        f'<a href="{esc(safe_url)}" target="_blank" rel="noopener noreferrer">{esc(safe_url)}</a>'
                    )
            elif label:
                items.append(esc(label))
    return items


def _render_export_bar(lang: str, *, ats: bool) -> str:
    ui = UI_LABELS[lang]
    if ats:
        return (
            '<div class="export-bar-ats no-print">\n'
            f'  <button type="button" id="editBtn" onclick="toggleEdit()"><span id="editBtnText">{esc(ui["edit"])}</span></button>\n'
            f'  <button type="button" id="densityBtn" onclick="toggleDensity()"><span id="densityBtnText">{esc(ui["densityCompact"])}</span></button>\n'
            f'  <button type="button" class="primary" onclick="exportPDF()">{esc(ui["export"])}</button>\n'
            f'  <span class="export-hint">{esc(ui["hint"])}</span>\n'
            "</div>"
        )
    return (
        '<div class="export-bar no-print">\n'
        '  <button class="toolbar-btn" type="button" id="editBtn" onclick="toggleEdit()">\n'
        '    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25zM20.71 7.04a1 1 0 0 0 0-1.41l-2.34-2.34a1 1 0 0 0-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z"/></svg>\n'
        f'    <span id="editBtnText">{esc(ui["edit"])}</span>\n'
        "  </button>\n"
        '  <button class="toolbar-btn" type="button" id="densityBtn" onclick="toggleDensity()">\n'
        '    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16v2H4V6zm0 5h16v2H4v-2zm0 5h16v2H4v-2z"/></svg>\n'
        f'    <span id="densityBtnText">{esc(ui["densityCompact"])}</span>\n'
        "  </button>\n"
        '  <button class="toolbar-btn primary" type="button" onclick="exportPDF()">\n'
        '    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 8H5c-1.66 0-3 1.34-3 3v6h4v4h12v-4h4v-6c0-1.66-1.34-3-3-3zm-3 11H8v-5h8v5zm3-7c-.55 0-1-.45-1-1s.45-1 1-1 1 .45 1 1-.45 1-1 1zm-1-9H6v4h12V3z"/></svg>\n'
        f'    <span>{esc(ui["export"])}</span>\n'
        "  </button>\n"
        f'  <span class="export-hint">{esc(ui["hint"])}</span>\n'
        "</div>"
    )


def _render_section_single(key: str, data: dict[str, Any], labels: dict[str, str], *, ats: bool) -> str:
    heading = esc(labels[key])
    if key == "summary":
        summary_lines = as_str_list(data.get("summary"))
        if not summary_lines:
            return ""
        text = " ".join(summary_lines)
        return (
            '  <section class="resume-section" data-section="summary">\n'
            f'    <h2 class="section-heading">{heading}</h2>\n'
            f'    <p class="summary-text">{esc(text)}</p>\n'
            "  </section>"
        )

    if key == "experience":
        entries = data.get("experience")
        if not isinstance(entries, list) or not entries:
            return ""
        blocks: list[str] = []
        for item in entries:
            if not isinstance(item, dict):
                continue
            company = clean_str(item.get("company"))
            role = clean_str(item.get("role"))
            dates = clean_str(item.get("dates"))
            location = clean_str(item.get("location"))
            context = clean_str(item.get("context"))
            bullets = as_str_list(item.get("bullets"))
            if not any((company, role, dates, context, bullets)):
                continue
            meta_parts = [p for p in (dates, location) if p]
            meta = " · ".join(meta_parts)
            if ats:
                title_parts = [p for p in (company, role) if p]
                line_html = f'<div class="entry-line">{esc(" — ".join(title_parts))}'
                if meta:
                    line_html += f'<span class="entry-dates">({esc(meta)})</span>'
                line_html += "</div>"
                ctx_html = f'\n      <p class="entry-context">{esc(context)}</p>' if context else ""
                b_html = (
                    '\n      <ul class="ats-bullets">\n'
                    + "\n".join(f"        <li>{esc(b)}</li>" for b in bullets)
                    + "\n      </ul>"
                    if bullets
                    else ""
                )
                blocks.append(f'    <article class="entry entry-experience">\n      {line_html}{ctx_html}{b_html}\n    </article>')
            else:
                sec = f' <span class="entry-secondary">· {esc(role)}</span>' if role and company else (
                    f'<span class="entry-primary">{esc(role)}</span>' if role and not company else ""
                )
                prim = f'<span class="entry-primary">{esc(company)}</span>' if company else ""
                meta_html = f'<span class="entry-meta">{esc(meta)}</span>' if meta else ""
                ctx_html = f'\n      <p class="entry-context">{esc(context)}</p>' if context else ""
                b_html = (
                    '\n      <ul class="bullet-list">\n'
                    + "\n".join(f"        <li>{esc(b)}</li>" for b in bullets)
                    + "\n      </ul>"
                    if bullets
                    else ""
                )
                blocks.append(
                    '    <article class="entry entry-experience">\n'
                    '      <div class="entry-header">\n'
                    f'        <div class="entry-title-group">{prim}{sec}</div>\n'
                    f'        {meta_html}\n'
                    f"      </div>{ctx_html}{b_html}\n"
                    "    </article>"
                )
        if not blocks:
            return ""
        return (
            '  <section class="resume-section" data-section="experience">\n'
            f'    <h2 class="section-heading">{heading}</h2>\n'
            + "\n".join(blocks)
            + "\n  </section>"
        )

    if key == "projects":
        entries = data.get("projects")
        if not isinstance(entries, list) or not entries:
            return ""
        blocks = []
        for item in entries:
            if not isinstance(item, dict):
                continue
            name = clean_str(item.get("name"))
            role = clean_str(item.get("role"))
            dates = clean_str(item.get("dates"))
            context = clean_str(item.get("context"))
            bullets = as_str_list(item.get("bullets"))
            if not any((name, role, dates, context, bullets)):
                continue
            if ats:
                title_parts = [p for p in (name, role) if p]
                line_html = f'<div class="entry-line">{esc(" — ".join(title_parts))}'
                if dates:
                    line_html += f'<span class="entry-dates">({esc(dates)})</span>'
                line_html += "</div>"
                ctx_html = f'\n      <p class="entry-context">{esc(context)}</p>' if context else ""
                b_html = (
                    '\n      <ul class="ats-bullets">\n'
                    + "\n".join(f"        <li>{esc(b)}</li>" for b in bullets)
                    + "\n      </ul>"
                    if bullets
                    else ""
                )
                blocks.append(f'    <article class="entry entry-project">\n      {line_html}{ctx_html}{b_html}\n    </article>')
            else:
                prim = f'<span class="entry-primary">{esc(name)}</span>' if name else ""
                sec = f' <span class="entry-secondary">· {esc(role)}</span>' if role and name else (
                    f'<span class="entry-primary">{esc(role)}</span>' if role and not name else ""
                )
                meta_html = f'<span class="entry-meta">{esc(dates)}</span>' if dates else ""
                ctx_html = f'\n      <p class="entry-context">{esc(context)}</p>' if context else ""
                b_html = (
                    '\n      <ul class="bullet-list">\n'
                    + "\n".join(f"        <li>{esc(b)}</li>" for b in bullets)
                    + "\n      </ul>"
                    if bullets
                    else ""
                )
                blocks.append(
                    '    <article class="entry entry-project">\n'
                    '      <div class="entry-header">\n'
                    f'        <div class="entry-title-group">{prim}{sec}</div>\n'
                    f'        {meta_html}\n'
                    f"      </div>{ctx_html}{b_html}\n"
                    "    </article>"
                )
        if not blocks:
            return ""
        return (
            '  <section class="resume-section" data-section="projects">\n'
            f'    <h2 class="section-heading">{heading}</h2>\n'
            + "\n".join(blocks)
            + "\n  </section>"
        )

    if key == "education":
        entries = data.get("education")
        if not isinstance(entries, list) or not entries:
            return ""
        blocks = []
        for item in entries:
            if not isinstance(item, dict):
                continue
            school = clean_str(item.get("school"))
            degree = clean_str(item.get("degree"))
            major = clean_str(item.get("major"))
            dates = clean_str(item.get("dates"))
            details = as_str_list(item.get("details"))
            gpa = clean_str(item.get("gpa"))
            if gpa and not any(gpa in d for d in details):
                details = [f"GPA: {gpa}", *details]
            if not any((school, degree, major, dates, details)):
                continue
            sub_parts = [p for p in (major, degree) if p]
            sub = " · ".join(sub_parts)
            if ats:
                title_parts = [p for p in (school, sub) if p]
                line_html = f'<div class="entry-line">{esc(" — ".join(title_parts))}'
                if dates:
                    line_html += f'<span class="entry-dates">({esc(dates)})</span>'
                line_html += "</div>"
                d_html = (
                    '\n      <ul class="ats-bullets">\n'
                    + "\n".join(f"        <li>{esc(d)}</li>" for d in details)
                    + "\n      </ul>"
                    if details
                    else ""
                )
                blocks.append(f'    <article class="entry entry-education">\n      {line_html}{d_html}\n    </article>')
            else:
                prim = f'<span class="entry-primary">{esc(school)}</span>' if school else ""
                sec = f' <span class="entry-secondary">· {esc(sub)}</span>' if sub and school else (
                    f'<span class="entry-primary">{esc(sub)}</span>' if sub and not school else ""
                )
                meta_html = f'<span class="entry-meta">{esc(dates)}</span>' if dates else ""
                d_html = (
                    '\n      <ul class="bullet-list">\n'
                    + "\n".join(f"        <li>{esc(d)}</li>" for d in details)
                    + "\n      </ul>"
                    if details
                    else ""
                )
                blocks.append(
                    '    <article class="entry entry-education">\n'
                    '      <div class="entry-header">\n'
                    f'        <div class="entry-title-group">{prim}{sec}</div>\n'
                    f'        {meta_html}\n'
                    f"      </div>{d_html}\n"
                    "    </article>"
                )
        if not blocks:
            return ""
        return (
            '  <section class="resume-section" data-section="education">\n'
            f'    <h2 class="section-heading">{heading}</h2>\n'
            + "\n".join(blocks)
            + "\n  </section>"
        )

    if key == "campus":
        entries = data.get("campus")
        if not isinstance(entries, list) or not entries:
            return ""
        blocks = []
        for item in entries:
            if not isinstance(item, dict):
                continue
            org = clean_str(item.get("org"))
            role = clean_str(item.get("role"))
            dates = clean_str(item.get("dates"))
            context = clean_str(item.get("context"))
            bullets = as_str_list(item.get("bullets"))
            if not any((org, role, dates, context, bullets)):
                continue
            if ats:
                title_parts = [p for p in (org, role) if p]
                line_html = f'<div class="entry-line">{esc(" — ".join(title_parts))}'
                if dates:
                    line_html += f'<span class="entry-dates">({esc(dates)})</span>'
                line_html += "</div>"
                ctx_html = f'\n      <p class="entry-context">{esc(context)}</p>' if context else ""
                b_html = (
                    '\n      <ul class="ats-bullets">\n'
                    + "\n".join(f"        <li>{esc(b)}</li>" for b in bullets)
                    + "\n      </ul>"
                    if bullets
                    else ""
                )
                blocks.append(f'    <article class="entry entry-campus">\n      {line_html}{ctx_html}{b_html}\n    </article>')
            else:
                prim = f'<span class="entry-primary">{esc(org)}</span>' if org else ""
                sec = f' <span class="entry-secondary">· {esc(role)}</span>' if role and org else (
                    f'<span class="entry-primary">{esc(role)}</span>' if role and not org else ""
                )
                meta_html = f'<span class="entry-meta">{esc(dates)}</span>' if dates else ""
                ctx_html = f'\n      <p class="entry-context">{esc(context)}</p>' if context else ""
                b_html = (
                    '\n      <ul class="bullet-list">\n'
                    + "\n".join(f"        <li>{esc(b)}</li>" for b in bullets)
                    + "\n      </ul>"
                    if bullets
                    else ""
                )
                blocks.append(
                    '    <article class="entry entry-campus">\n'
                    '      <div class="entry-header">\n'
                    f'        <div class="entry-title-group">{prim}{sec}</div>\n'
                    f'        {meta_html}\n'
                    f"      </div>{ctx_html}{b_html}\n"
                    "    </article>"
                )
        if not blocks:
            return ""
        return (
            '  <section class="resume-section" data-section="campus">\n'
            f'    <h2 class="section-heading">{heading}</h2>\n'
            + "\n".join(blocks)
            + "\n  </section>"
        )

    if key == "skills":
        entries = data.get("skills")
        if not isinstance(entries, list) or not entries:
            return ""
        rows: list[str] = []
        sep = "、" if labels["skills"] == "专业技能" else ", "
        colon = "：" if labels["skills"] == "专业技能" else ": "
        for item in entries:
            if not isinstance(item, dict):
                continue
            cat = clean_str(item.get("category"))
            items = as_str_list(item.get("items"))
            if not cat and not items:
                continue
            joined = sep.join(items)
            if ats:
                if cat:
                    rows.append(f'    <p class="ats-skill-line"><strong>{esc(cat)}{colon}</strong>{esc(joined)}</p>')
                else:
                    rows.append(f'    <p class="ats-skill-line">{esc(joined)}</p>')
            else:
                rows.append(
                    f'      <div class="skill-category">{esc(cat)}</div>\n'
                    f'      <div class="skill-items">{esc(joined)}</div>'
                )
        if not rows:
            return ""
        if ats:
            return (
                '  <section class="resume-section" data-section="skills">\n'
                f'    <h2 class="section-heading">{heading}</h2>\n'
                + "\n".join(rows)
                + "\n  </section>"
            )
        return (
            '  <section class="resume-section" data-section="skills">\n'
            f'    <h2 class="section-heading">{heading}</h2>\n'
            '    <div class="skills-list">\n'
            + "\n".join(rows)
            + "\n    </div>\n  </section>"
        )

    if key == "awards":
        entries = data.get("awards")
        if not isinstance(entries, list) or not entries:
            return ""
        rows = []
        for item in entries:
            if not isinstance(item, dict):
                continue
            name = clean_str(item.get("name"))
            issuer = clean_str(item.get("issuer"))
            date = clean_str(item.get("date"))
            if not any((name, issuer, date)):
                continue
            if ats:
                parts = [p for p in (name, issuer, date) if p]
                rows.append(f'    <p class="ats-award-line">{esc(" · ".join(parts))}</p>')
            else:
                issuer_html = f'<span class="award-issuer">· {esc(issuer)}</span>' if issuer else ""
                date_html = f'<span class="award-date">{esc(date)}</span>' if date else ""
                rows.append(
                    '    <div class="award-row">\n'
                    f'      <div><span class="award-name">{esc(name)}</span>{issuer_html}</div>\n'
                    f'      {date_html}\n'
                    "    </div>"
                )
        if not rows:
            return ""
        return (
            '  <section class="resume-section" data-section="awards">\n'
            f'    <h2 class="section-heading">{heading}</h2>\n'
            + "\n".join(rows)
            + "\n  </section>"
        )

    return ""


def _render_sidebar_navy(data: dict[str, Any], lang: str, labels: dict[str, str], order: list[str]) -> str:
    profile = data["profile"]
    name = clean_str(profile.get("name"))
    role = clean_str(profile.get("target_role"))
    photo_uri = sanitize_photo_uri(profile.get("photo_data_uri"))
    contact_items = _render_contact_items(profile, plain=False)

    sidebar_parts: list[str] = []
    hdr_cls = "sidebar-header has-photo" if photo_uri else "sidebar-header"
    photo_html = f'      <img class="profile-photo" src="{esc(photo_uri)}" alt="{esc(name)}">\n' if photo_uri else ""
    role_html = f'      <div class="candidate-role">{esc(role)}</div>\n' if role else ""
    sidebar_parts.append(
        f'    <header class="{hdr_cls}">\n'
        f"{photo_html}"
        f'      <h1 class="candidate-name">{esc(name)}</h1>\n'
        f"{role_html}"
        "    </header>"
    )

    if contact_items:
        c_list = "\n".join(f"        <li>{item}</li>" for item in contact_items)
        sidebar_parts.append(
            '    <section class="sidebar-section" data-section="contact">\n'
            f'      <h2 class="sidebar-heading">{esc(labels["contact"])}</h2>\n'
            '      <ul class="sidebar-contact-list">\n'
            f"{c_list}\n"
            "      </ul>\n"
            "    </section>"
        )

    sidebar_order = [k for k in order if k in SIDEBAR_SECTIONS]
    main_order = [k for k in order if k not in SIDEBAR_SECTIONS]

    main_blocks = [
        block for k in main_order if (block := _render_section_single(k, data, labels, ats=False))
    ]
    moved_to_main: set[str] = set()
    if not main_blocks and "education" in sidebar_order:
        edu_block = _render_section_single("education", data, labels, ats=False)
        if edu_block:
            main_blocks.append(edu_block)
            moved_to_main.add("education")

    for k in sidebar_order:
        if k in moved_to_main:
            continue
        if k == "skills":
            entries = data.get("skills")
            if not isinstance(entries, list) or not entries:
                continue
            groups: list[str] = []
            for item in entries:
                if not isinstance(item, dict):
                    continue
                cat = clean_str(item.get("category"))
                items = as_str_list(item.get("items"))
                if not cat and not items:
                    continue
                cat_html = f'        <div class="sidebar-skill-cat">{esc(cat)}</div>\n' if cat else ""
                tags_html = "".join(f'<span class="sidebar-tag">{esc(t)}</span>' for t in items)
                groups.append(
                    '      <div class="sidebar-skill-group">\n'
                    f"{cat_html}"
                    f'        <div class="sidebar-tags">{tags_html}</div>\n'
                    "      </div>"
                )
            if groups:
                sidebar_parts.append(
                    '    <section class="sidebar-section" data-section="skills">\n'
                    f'      <h2 class="sidebar-heading">{esc(labels["skills"])}</h2>\n'
                    + "\n".join(groups)
                    + "\n    </section>"
                )
        elif k == "education":
            entries = data.get("education")
            if not isinstance(entries, list) or not entries:
                continue
            edus: list[str] = []
            for item in entries:
                if not isinstance(item, dict):
                    continue
                school = clean_str(item.get("school"))
                degree = clean_str(item.get("degree"))
                major = clean_str(item.get("major"))
                dates = clean_str(item.get("dates"))
                details = as_str_list(item.get("details"))
                gpa = clean_str(item.get("gpa"))
                if gpa and not any(gpa in d for d in details):
                    details = [f"GPA: {gpa}", *details]
                if not any((school, degree, major, dates, details)):
                    continue
                sub = " · ".join(p for p in (major, degree) if p)
                d_lines = "".join(f'\n        <div class="sidebar-item-sub">{esc(d)}</div>' for d in details)
                edus.append(
                    '      <div class="sidebar-edu-item">\n'
                    f'        <div class="sidebar-item-title">{esc(school)}</div>\n'
                    + (f'        <div class="sidebar-item-sub">{esc(sub)}</div>\n' if sub else "")
                    + (f'        <div class="sidebar-item-date">{esc(dates)}</div>' if dates else "")
                    + f"{d_lines}\n"
                    "      </div>"
                )
            if edus:
                sidebar_parts.append(
                    '    <section class="sidebar-section" data-section="education">\n'
                    f'      <h2 class="sidebar-heading">{esc(labels["education"])}</h2>\n'
                    + "\n".join(edus)
                    + "\n    </section>"
                )
        elif k == "awards":
            entries = data.get("awards")
            if not isinstance(entries, list) or not entries:
                continue
            awds: list[str] = []
            for item in entries:
                if not isinstance(item, dict):
                    continue
                aname = clean_str(item.get("name"))
                issuer = clean_str(item.get("issuer"))
                date = clean_str(item.get("date"))
                if not any((aname, issuer, date)):
                    continue
                sub = " · ".join(p for p in (issuer, date) if p)
                awds.append(
                    '      <div class="sidebar-award-item">\n'
                    f'        <div class="sidebar-item-title">{esc(aname)}</div>\n'
                    + (f'        <div class="sidebar-item-date">{esc(sub)}</div>\n' if sub else "")
                    + "      </div>"
                )
            if awds:
                sidebar_parts.append(
                    '    <section class="sidebar-section" data-section="awards">\n'
                    f'      <h2 class="sidebar-heading">{esc(labels["awards"])}</h2>\n'
                    + "\n".join(awds)
                    + "\n    </section>"
                )

    return (
        '<div class="resume-two-col">\n'
        '  <aside class="sidebar">\n'
        + "\n".join(sidebar_parts)
        + "\n  </aside>\n"
        '  <div class="main-column">\n'
        + "\n".join(main_blocks)
        + "\n  </div>\n"
        "</div>"
    )


def render_resume_html(data: dict[str, Any], theme: str, accent: str | None = None) -> str:
    if not isinstance(data, dict):
        raise ValueError("Resume JSON root must be an object")
    profile = data.get("profile")
    if not isinstance(profile, dict) or not clean_str(profile.get("name")):
        raise ValueError("Resume JSON requires non-empty 'profile.name'")
    if theme not in VALID_THEMES:
        raise ValueError(f"Unsupported theme {theme!r}; expected one of {', '.join(VALID_THEMES)}")

    valid_accent = validate_accent(accent)
    lang = normalize_lang(data.get("lang"))
    lang_attr = "en" if lang == "en" else "zh-CN"
    labels = SECTION_LABELS[lang]
    order = resolve_sections_order(data)
    ats = theme == "ats"

    name = clean_str(profile.get("name"))
    target_role = clean_str(profile.get("target_role"))
    page_title = f"{name} — {target_role}" if target_role else name

    template_path = TEMPLATES_DIR / "resume-base.html"
    tpl = template_path.read_text(encoding="utf-8")

    if ats:
        tpl = strip_css_block(tpl, "/* === VISUAL_THEMES_START === */", "/* === VISUAL_THEMES_END === */")
    else:
        tpl = strip_css_block(tpl, "/* === ATS_THEME_START === */", "/* === ATS_THEME_END === */")

    accent_css = ""
    if valid_accent and not ats:
        accent_css = (
            f'html[data-theme] {{ --accent: {valid_accent}; }}\n'
            f'  html[data-theme="sidebar-navy"] {{ --sidebar-accent: #7dd3fc; --sidebar-accent: color-mix(in srgb, {valid_accent} 28%, #ffffff); }}'
        )

    if theme == "sidebar-navy":
        body_html = _render_sidebar_navy(data, lang, labels, order)
    elif ats:
        contact_items = _render_contact_items(profile, plain=True)
        header_lines = [
            '<header class="ats-header">',
            f'  <h1 class="ats-name">{esc(name)}</h1>',
        ]
        if target_role:
            header_lines.append(f'  <div class="ats-role">{esc(target_role)}</div>')
        if contact_items:
            header_lines.append(f'  <div class="ats-contact">{" | ".join(contact_items)}</div>')
        header_lines.append("</header>")
        section_blocks = [
            block for k in order if (block := _render_section_single(k, data, labels, ats=True))
        ]
        body_html = "\n".join(header_lines + section_blocks)
    else:
        photo_uri = sanitize_photo_uri(profile.get("photo_data_uri"))
        contact_items = _render_contact_items(profile, plain=False)
        hdr_cls = "resume-header has-photo" if photo_uri else "resume-header no-photo"
        contact_html = (
            '      <ul class="contact-list">\n'
            + "\n".join(f"        <li>{c}</li>" for c in contact_items)
            + "\n      </ul>\n"
            if contact_items
            else ""
        )
        photo_html = (
            f'    <img class="profile-photo" src="{esc(photo_uri)}" alt="{esc(name)}">\n'
            if photo_uri
            else ""
        )
        role_html = f'      <div class="candidate-role">{esc(target_role)}</div>\n' if target_role else ""
        header_html = (
            f'  <header class="{hdr_cls}">\n'
            '    <div class="header-info">\n'
            f'      <h1 class="candidate-name">{esc(name)}</h1>\n'
            f"{role_html}"
            f"{contact_html}"
            "    </div>\n"
            f"{photo_html}"
            "  </header>"
        )
        section_blocks = [
            block for k in order if (block := _render_section_single(k, data, labels, ats=False))
        ]
        body_html = '<div class="resume-single">\n' + "\n".join([header_html, *section_blocks]) + "\n</div>"

    ui_json = json.dumps(UI_LABELS[lang], ensure_ascii=False).replace("</", "<\\/")
    export_bar_html = _render_export_bar(lang, ats=ats)

    replacements = {
        "{{LANG_ATTR}}": esc(lang_attr),
        "{{PAGE_TITLE}}": esc(page_title),
        "{{THEME}}": esc(theme),
        "{{ACCENT_OVERRIDE}}": accent_css,
        "{{EXPORT_BAR}}": export_bar_html,
        "{{RESUME_CONTENT}}": body_html,
        "{{UI_LABELS_JSON}}": ui_json,
    }
    output = tpl
    for token, value in replacements.items():
        output = output.replace(token, value)

    leftover = UNRESOLVED_TOKEN_RE.findall(output)
    if leftover:
        raise RuntimeError(f"Unresolved template placeholders: {leftover}")
    return output


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Render self-contained resume HTML (visual themes or ATS single-column) from structured JSON."
    )
    parser.add_argument("--input", required=True, type=Path, help="Path to input resume JSON file")
    parser.add_argument(
        "--theme",
        default="minimal",
        choices=VALID_THEMES,
        help="Resume theme (default: minimal)",
    )
    parser.add_argument("--accent", default=None, help="Optional custom accent hex color (e.g. '#1e3a5f')")
    parser.add_argument("--output", required=True, type=Path, help="Path to output HTML file")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit structured JSON summary")
    return parser


def ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    args = build_parser().parse_args(argv)
    input_path = args.input.expanduser()
    output_path = args.output.expanduser()
    try:
        raw_text = input_path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        print(f"Error: cannot read input file {input_path}: {exc}", file=sys.stderr)
        return 1
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        print(f"Error: invalid JSON in {input_path}: {exc}", file=sys.stderr)
        return 1

    try:
        rendered = render_resume_html(data, theme=args.theme, accent=args.accent)
    except (ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered, encoding="utf-8")
    except OSError as exc:
        print(f"Error: cannot write output file {output_path}: {exc}", file=sys.stderr)
        return 1

    result = {
        "ok": True,
        "theme": args.theme,
        "output": str(output_path.resolve()),
        "bytes": len(rendered.encode("utf-8")),
    }
    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Rendered resume ({result['theme']}) -> {result['output']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
