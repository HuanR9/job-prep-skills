#!/usr/bin/env python3
"""Render self-contained mock-interview debrief report HTML from structured JSON.

Zero third-party dependencies (Python 3 standard library only).
"""

from __future__ import annotations

import argparse
import html
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
UNRESOLVED_TOKEN_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"

REPORT_LABELS: dict[str, dict[str, str]] = {
    "zh": {
        "badge": "模拟面试复盘报告",
        "title_suffix": "模拟面试复盘报告",
        "export_btn": "导出 PDF",
        "export_hint": "打印建议：纸张 A4 · 勾选「背景图形」",
        "candidate": "候选人",
        "role": "目标岗位",
        "company": "目标公司",
        "mode": "面试模式",
        "style": "面试官风格",
        "rounds": "轮次安排",
        "date": "日期",
        "overall_heading": "本次练习评估",
        "dimensions_heading": "六维练习评分",
        "rounds_heading": "逐轮问答与深度复盘",
        "answer_label": "你的回答概要：",
        "inner_os_label": "可能的考官顾虑",
        "strengths": "做得好的地方",
        "weaknesses": "暴露的短板",
        "improvements": "可执行改法",
        "tailored_answer": "基于你真实经历的参考改答",
        "loop_heading": "简历双向闭环建议",
        "fix_heading": "以面修简：建议回改或补练的简历条目",
        "gold_heading": "挖矿反哺：面试中讲出的高光细节（可写回简历）",
        "suggested_target": "建议反哺位置：",
        "action_heading": "备考行动清单",
        "top_priorities": "优先攻克项",
        "expression_tips": "表达与话术优化",
        "study_items": "待补材料与知识点",
        "empty_fix": "本场未发现必须回改的失真或高危简历条目。",
        "empty_gold": "本场暂无待反哺的新增高光细节。",
        "round_score": "本轮评分",
    },
    "en": {
        "badge": "Mock Interview Review",
        "title_suffix": "Mock Interview Report",
        "export_btn": "Export PDF",
        "export_hint": "Print tip: A4 · Enable Background graphics",
        "candidate": "Candidate",
        "role": "Target Role",
        "company": "Company",
        "mode": "Mode",
        "style": "Style",
        "rounds": "Rounds",
        "date": "Date",
        "overall_heading": "Practice Summary",
        "dimensions_heading": "Six-Dimension Rubric",
        "rounds_heading": "Round-by-Round Breakdown",
        "answer_label": "Answer Summary: ",
        "inner_os_label": "Possible Interviewer Concerns",
        "strengths": "Strengths",
        "weaknesses": "Gaps",
        "improvements": "Actionable Fixes",
        "tailored_answer": "Personalized Tailored Answer",
        "loop_heading": "Resume Feedback Loop",
        "fix_heading": "Revise Resume from Interview",
        "gold_heading": "Authentic Details to Promote Back to Resume",
        "suggested_target": "Suggested Target: ",
        "action_heading": "Next-Step Action Plan",
        "top_priorities": "Top Priorities",
        "expression_tips": "Delivery & Phrasing",
        "study_items": "Study & Prep Items",
        "empty_fix": "No high-risk resume bullets require revision from this session.",
        "empty_gold": "No new authentic highlights flagged to add back yet.",
        "round_score": "Round Score",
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


def normalize_lang(raw_lang: Any) -> str:
    val = clean_str(raw_lang).lower()
    if val.startswith("en"):
        return "en"
    return "zh"


def _format_score(val: Any) -> tuple[float, str]:
    try:
        num = float(val)
    except (TypeError, ValueError):
        return 0.0, "0"
    if not math.isfinite(num):
        return 0.0, "0"
    if abs(num - round(num)) < 1e-6:
        return num, str(int(round(num)))
    return num, f"{num:.1f}"


def _dim_tone(score_10: float) -> tuple[str, str]:
    if score_10 >= 8.0:
        return "tone-high", "bar-high"
    if score_10 >= 5.0:
        return "tone-mid", "bar-mid"
    return "tone-low", "bar-low"


def _overall_tone(score_100: float) -> tuple[str, str]:
    if score_100 >= 72.0:
        return "tone-high", "#16a34a"
    if score_100 >= 58.0:
        return "tone-mid", "#d97706"
    return "tone-low", "#dc2626"


def _render_fb_block(css_cls: str, heading: str, value: Any) -> str:
    items = as_str_list(value)
    if not items:
        return ""
    if len(items) == 1:
        body = f"<p>{esc(items[0])}</p>"
    else:
        body = "<ul>" + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>"
    return f'        <div class="fb-box {css_cls}"><h4>{esc(heading)}</h4>{body}</div>'


def render_report_html(data: dict[str, Any], accent: str | None = None) -> str:
    if not isinstance(data, dict):
        raise ValueError("Report JSON root must be an object")
    meta = data.get("meta")
    overall = data.get("overall")
    if not isinstance(meta, dict):
        raise ValueError("Report JSON requires 'meta' object")
    if not isinstance(overall, dict) or "score" not in overall:
        raise ValueError("Report JSON requires 'overall.score'")

    valid_accent = validate_accent(accent)
    lang = normalize_lang(meta.get("lang") or data.get("lang"))
    lang_attr = "en" if lang == "en" else "zh-CN"
    lbl = REPORT_LABELS[lang]

    candidate = clean_str(meta.get("candidate")) or ("Candidate" if lang == "en" else "候选人")
    target_role = clean_str(meta.get("target_role"))
    company = clean_str(meta.get("company"))
    mode = clean_str(meta.get("mode"))
    style = clean_str(meta.get("style"))
    date = clean_str(meta.get("date"))
    rounds_meta = meta.get("rounds")
    rounds_str = (
        " / ".join(as_str_list(rounds_meta))
        if isinstance(rounds_meta, list)
        else clean_str(rounds_meta)
    )

    page_title = f"{candidate} — {lbl['title_suffix']}"
    hero_title = f"{candidate} · {target_role}" if target_role else f"{candidate} · {lbl['title_suffix']}"

    meta_colon = ": " if lang == "en" else "："
    meta_items: list[str] = []
    for key_label, val in (
        (lbl["company"], company),
        (lbl["mode"], mode),
        (lbl["style"], style),
        (lbl["rounds"], rounds_str),
        (lbl["date"], date),
    ):
        if val:
            meta_items.append(
                f'<span class="meta-item"><strong>{esc(key_label)}{meta_colon}</strong>{esc(val)}</span>'
            )

    hero_html = (
        '  <header class="report-hero">\n'
        f'    <div class="hero-badge">{esc(lbl["badge"])}</div>\n'
        f'    <h1 class="hero-title">{esc(hero_title)}</h1>\n'
        '    <div class="meta-pills">\n'
        + "\n".join(f"      {m}" for m in meta_items)
        + "\n    </div>\n"
        "  </header>"
    )

    # Overall section
    score_val, score_text = _format_score(overall.get("score"))
    clamped = max(0.0, min(100.0, score_val))
    radius = 44.0
    circ = 2.0 * math.pi * radius
    dashoffset = circ * (1.0 - clamped / 100.0)
    tone_cls, stroke_color = _overall_tone(clamped)
    recommendation = clean_str(overall.get("recommendation"))
    summary = clean_str(overall.get("summary"))

    rec_html = (
        f'      <div class="rec-badge {tone_cls}">{esc(recommendation)}</div>\n'
        if recommendation
        else ""
    )
    overall_html = (
        '  <section class="report-section" data-section="overall">\n'
        f'    <h2 class="section-heading">{esc(lbl["overall_heading"])}</h2>\n'
        '    <div class="overall-grid">\n'
        '      <div class="score-ring-wrap">\n'
        '        <svg class="score-ring-svg" viewBox="0 0 112 112" role="img" aria-label="Overall Score">\n'
        '          <circle class="ring-track" cx="56" cy="56" r="44"></circle>\n'
        f'          <circle class="ring-progress" cx="56" cy="56" r="44" stroke="{stroke_color}" '
        f'stroke-dasharray="{circ:.2f}" stroke-dashoffset="{dashoffset:.2f}"></circle>\n'
        "        </svg>\n"
        '        <div class="ring-center">\n'
        f'          <span class="ring-score">{esc(score_text)}</span>\n'
        '          <span class="ring-max">/ 100</span>\n'
        "        </div>\n"
        "      </div>\n"
        '      <div class="overall-content">\n'
        f"{rec_html}"
        f'        <p class="overall-summary">{esc(summary)}</p>\n'
        "      </div>\n"
        "    </div>\n"
        "  </section>"
    )

    # 6 Dimensions section
    dim_cards: list[str] = []
    dims = data.get("dimensions")
    if isinstance(dims, list):
        for dim in dims:
            if not isinstance(dim, dict):
                continue
            dname = clean_str(dim.get("name"))
            if not dname:
                continue
            dscore, dscore_text = _format_score(dim.get("score"))
            dclamped = max(0.0, min(10.0, dscore))
            pct = dclamped * 10.0
            pill_cls, bar_cls = _dim_tone(dclamped)
            comment = clean_str(dim.get("comment"))
            dim_cards.append(
                '      <div class="dim-card">\n'
                '        <div class="dim-top">\n'
                f'          <span class="dim-name">{esc(dname)}</span>\n'
                f'          <span class="score-pill {pill_cls}">{esc(dscore_text)} / 10</span>\n'
                "        </div>\n"
                '        <div class="dim-bar-track">\n'
                f'          <div class="dim-bar-fill {bar_cls}" style="width: {pct:.1f}%"></div>\n'
                "        </div>\n"
                f'        <p class="dim-comment">{esc(comment)}</p>\n'
                "      </div>"
            )
    dims_html = ""
    if dim_cards:
        dims_html = (
            '  <section class="report-section" data-section="dimensions">\n'
            f'    <h2 class="section-heading">{esc(lbl["dimensions_heading"])}</h2>\n'
            '    <div class="dims-grid">\n'
            + "\n".join(dim_cards)
            + "\n    </div>\n"
            "  </section>"
        )

    # Rounds & per-question cards
    round_blocks: list[str] = []
    rounds_detail = data.get("rounds_detail")
    if isinstance(rounds_detail, list):
        for r_idx, rnd in enumerate(rounds_detail, start=1):
            if not isinstance(rnd, dict):
                continue
            rname = clean_str(rnd.get("round_name")) or f"Round {r_idx}"
            rscore_raw = rnd.get("round_score")
            rscore_badge = ""
            if rscore_raw is not None and clean_str(rscore_raw) != "":
                rnum, rtxt = _format_score(rscore_raw)
                rtone, _ = _overall_tone(rnum if rnum > 10 else rnum * 10.0)
                suffix = "/ 100" if rnum > 10 else "/ 10"
                rscore_badge = (
                    f'<span class="score-pill {rtone}">{esc(lbl["round_score"])} {esc(rtxt)} {suffix}</span>'
                )

            q_cards: list[str] = []
            questions = rnd.get("questions")
            if isinstance(questions, list):
                for q_idx, q in enumerate(questions, start=1):
                    if not isinstance(q, dict):
                        continue
                    q_text = clean_str(q.get("question"))
                    ans = clean_str(q.get("answer_summary"))
                    qscore_val, qscore_txt = _format_score(q.get("score"))
                    qtone, _ = _dim_tone(max(0.0, min(10.0, qscore_val)))
                    inner_os = clean_str(q.get("interviewer_os"))
                    tailored = clean_str(q.get("tailored_answer"))

                    fb_parts = [
                        part
                        for part in (
                            _render_fb_block("fb-strengths", lbl["strengths"], q.get("strengths")),
                            _render_fb_block("fb-weaknesses", lbl["weaknesses"], q.get("weaknesses")),
                            _render_fb_block("fb-improvements", lbl["improvements"], q.get("improvements")),
                        )
                        if part
                    ]
                    fb_html = (
                        '      <div class="feedback-grid">\n' + "\n".join(fb_parts) + "\n      </div>\n"
                        if fb_parts
                        else ""
                    )
                    ans_html = (
                        f'      <div class="q-answer"><strong>{esc(lbl["answer_label"])}</strong>{esc(ans)}</div>\n'
                        if ans
                        else ""
                    )
                    os_html = (
                        '      <div class="inner-os-box">\n'
                        f'        <div class="inner-os-label">{esc(lbl["inner_os_label"])}</div>\n'
                        f'        <div class="inner-os-text">{esc(inner_os)}</div>\n'
                        "      </div>\n"
                        if inner_os
                        else ""
                    )
                    tailored_html = (
                        '      <div class="tailored-box">\n'
                        f'        <div class="tailored-label">{esc(lbl["tailored_answer"])}</div>\n'
                        f'        <div class="tailored-text">{esc(tailored)}</div>\n'
                        "      </div>\n"
                        if tailored
                        else ""
                    )
                    q_cards.append(
                        '      <article class="q-card">\n'
                        '        <div class="q-head">\n'
                        f'          <div class="q-title"><span class="q-num">Q{q_idx}</span>{esc(q_text)}</div>\n'
                        f'          <span class="score-pill {qtone}">{esc(qscore_txt)} / 10</span>\n'
                        "        </div>\n"
                        f"{ans_html}{os_html}{fb_html}{tailored_html}"
                        "      </article>"
                    )

            round_blocks.append(
                '    <div class="round-block">\n'
                '      <div class="round-header">\n'
                f'        <div class="round-title">{esc(rname)}</div>\n'
                f"        {rscore_badge}\n"
                "      </div>\n"
                + "\n".join(q_cards)
                + "\n    </div>"
            )

    rounds_html = ""
    if round_blocks:
        rounds_html = (
            '  <section class="report-section" data-section="rounds">\n'
            f'    <h2 class="section-heading">{esc(lbl["rounds_heading"])}</h2>\n'
            + "\n".join(round_blocks)
            + "\n  </section>"
        )

    # Cross-skill Resume Feedback Loop section
    resume_loop = data.get("resume_loop")
    loop_html = ""
    if isinstance(resume_loop, dict):
        fix_cards: list[str] = []
        raw_fixes = resume_loop.get("fix_proposals")
        if isinstance(raw_fixes, list):
            for fp in raw_fixes:
                if not isinstance(fp, dict):
                    continue
                bref = clean_str(fp.get("bullet_ref"))
                issue = clean_str(fp.get("issue"))
                options = as_str_list(fp.get("options"))
                if not any((bref, issue, options)):
                    continue
                opts_html = (
                    '          <ul class="loop-options">'
                    + "".join(f"<li>{esc(o)}</li>" for o in options)
                    + "</ul>\n"
                    if options
                    else ""
                )
                fix_cards.append(
                    '        <div class="loop-card fix-card">\n'
                    + (f'          <div class="loop-ref">{esc(bref)}</div>\n' if bref else "")
                    + (f'          <div class="loop-desc">{esc(issue)}</div>\n' if issue else "")
                    + opts_html
                    + "        </div>"
                )

        gold_cards: list[str] = []
        raw_golds = resume_loop.get("gold_mines")
        if isinstance(raw_golds, list):
            for gm in raw_golds:
                if not isinstance(gm, dict):
                    continue
                detail = clean_str(gm.get("detail"))
                target = clean_str(gm.get("suggested_target"))
                if not any((detail, target)):
                    continue
                target_html = (
                    f'          <div class="loop-target">{esc(lbl["suggested_target"])}{esc(target)}</div>\n'
                    if target
                    else ""
                )
                gold_cards.append(
                    '        <div class="loop-card gold-card">\n'
                    f'          <div class="loop-desc">{esc(detail)}</div>\n'
                    f"{target_html}"
                    "        </div>"
                )

        fix_col = (
            "\n".join(fix_cards)
            if fix_cards
            else f'        <p class="empty-note">{esc(lbl["empty_fix"])}</p>'
        )
        gold_col = (
            "\n".join(gold_cards)
            if gold_cards
            else f'        <p class="empty-note">{esc(lbl["empty_gold"])}</p>'
        )
        loop_html = (
            '  <section class="report-section" data-section="resume-loop">\n'
            f'    <h2 class="section-heading">{esc(lbl["loop_heading"])}</h2>\n'
            '    <div class="loop-grid">\n'
            "      <div>\n"
            f'        <div class="loop-col-title">{esc(lbl["fix_heading"])}</div>\n'
            f"{fix_col}\n"
            "      </div>\n"
            "      <div>\n"
            f'        <div class="loop-col-title">{esc(lbl["gold_heading"])}</div>\n'
            f"{gold_col}\n"
            "      </div>\n"
            "    </div>\n"
            "  </section>"
        )

    # Action Plan section
    action_plan = data.get("action_plan")
    action_html = ""
    if isinstance(action_plan, dict):
        cols: list[str] = []
        for field_key, heading_key, ordered in (
            ("top_priorities", "top_priorities", True),
            ("expression_tips", "expression_tips", False),
            ("study_items", "study_items", False),
        ):
            items = as_str_list(action_plan.get(field_key))
            if not items:
                continue
            tag = "ol" if ordered else "ul"
            li_html = "".join(f"<li>{esc(i)}</li>" for i in items)
            cols.append(
                '      <div class="action-card">\n'
                f'        <h3>{esc(lbl[heading_key])}</h3>\n'
                f'        <{tag} class="action-list">{li_html}</{tag}>\n'
                "      </div>"
            )
        if cols:
            action_html = (
                '  <section class="report-section" data-section="action-plan">\n'
                f'    <h2 class="section-heading">{esc(lbl["action_heading"])}</h2>\n'
                '    <div class="action-grid">\n'
                + "\n".join(cols)
                + "\n    </div>\n"
                "  </section>"
            )

    sections = [s for s in (hero_html, overall_html, dims_html, rounds_html, loop_html, action_html) if s]
    report_content = "\n".join(sections)

    template_path = TEMPLATES_DIR / "interview-report.html"
    tpl = template_path.read_text(encoding="utf-8")
    accent_css = (
        f":root {{ --accent: {valid_accent}; --accent-soft: #e9f4f1; --accent-soft: color-mix(in srgb, {valid_accent} 10%, #ffffff); }}"
        if valid_accent
        else ""
    )

    replacements = {
        "{{LANG_ATTR}}": esc(lang_attr),
        "{{PAGE_TITLE}}": esc(page_title),
        "{{ACCENT_OVERRIDE}}": accent_css,
        "{{EXPORT_BTN_LABEL}}": esc(lbl["export_btn"]),
        "{{EXPORT_HINT_LABEL}}": esc(lbl["export_hint"]),
        "{{REPORT_CONTENT}}": report_content,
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
        description="Render self-contained mock-interview debrief report HTML from structured JSON."
    )
    parser.add_argument("--input", required=True, type=Path, help="Path to input report JSON file")
    parser.add_argument(
        "--accent",
        default=None,
        help="Optional custom accent hex color (e.g. '#2d6b5f')",
    )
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
        rendered = render_report_html(data, accent=args.accent)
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
        "type": "report",
        "output": str(output_path.resolve()),
        "bytes": len(rendered.encode("utf-8")),
    }
    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Rendered report -> {result['output']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
