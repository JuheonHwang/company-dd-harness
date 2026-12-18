#!/usr/bin/env python3
"""Convert a due-diligence Markdown report into a print-quality PDF with figures.

Usage:
    python3 scripts/export_pdf.py <report.md> [-o OUTPUT] [--html-only]

Pure standard library. The Markdown is rendered to styled HTML (A4 print CSS),
a "Visual Dashboard (Figures)" section built from the optional ``dd-metrics``
JSON block is inserted between Section 1 and Section 2, and a headless
Chromium-family browser prints the HTML to PDF. Without a browser the HTML is
saved and the command exits non-zero (``--html-only`` always exits 0).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import charts  # noqa: E402

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "google-chrome",
    "chromium",
    "chromium-browser",
]

METRICS_RE = re.compile(r"^```dd-metrics[ \t]*\r?\n(.*?)^```[ \t]*$", re.S | re.M)
STATUS_EMOJI = {"🟢": "strong", "🟡": "watch", "🔴": "red", "⚪": "unknown"}
FALLBACK_SCORES = {"strong": 4.0, "watch": 3.0, "red": 1.5, "unknown": None}


# --------------------------------------------------------------------------- #
# dd-metrics extraction
# --------------------------------------------------------------------------- #
def extract_metrics(md: str) -> tuple[dict | None, str]:
    """Return (metrics or None, markdown with every dd-metrics block removed)."""
    metrics: dict | None = None
    for m in METRICS_RE.finditer(md):
        if metrics is not None:
            break
        try:
            data = json.loads(m.group(1))
        except json.JSONDecodeError as exc:
            print(f"warning: dd-metrics block is not valid JSON ({exc}); using fallback", file=sys.stderr)
            continue
        if isinstance(data, dict):
            metrics = data
    return metrics, METRICS_RE.sub("", md)


def _strip_inline(text: str) -> str:
    text = re.sub(r"`\[[^\]]+\]`|\[[SERA]\d+\]|`[SERA]\d+`", "", text)
    text = re.sub(r"\[(사실|추정|미확인-면접확인필요)\]", "", text)
    text = re.sub(r"[`*]", "", text)
    return re.sub(r"\s+", " ", text).strip(" -·")


def fallback_axis_scores(md: str) -> list[dict]:
    """Minimal axis_scores from the Executive Summary table (| 평가 축 | 상태 | ... |)."""
    out: list[dict] = []
    in_table = False
    for line in md.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            if in_table:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not in_table:
            if len(cells) >= 3 and "평가 축" in cells[0] and "상태" in cells[1]:
                in_table = True
            continue
        if re.fullmatch(r"[\s:\-|]+", s):
            continue
        if len(cells) < 3:
            continue
        status = "unknown"
        found = [v for k, v in STATUS_EMOJI.items() if k in cells[1]]
        if len(found) == 1:  # templates list all four emoji -> ambiguous -> unknown
            status = found[0]
        out.append({
            "label": re.sub(r"^\d+\.\s*", "", _strip_inline(cells[0])),
            "status": status,
            "score": FALLBACK_SCORES[status],
            "note": _strip_inline(cells[2]),
        })
    return out


# --------------------------------------------------------------------------- #
# Inline Markdown
# --------------------------------------------------------------------------- #
FACT_TAGS = {"사실": "fact", "추정": "est", "미확인-면접확인필요": "unk"}
REF_CLASS = {"S": "ref-s", "E": "ref-e", "R": "ref-r", "A": "ref-a"}
DOT_RE = re.compile("|".join(STATUS_EMOJI))
CODE_RE = re.compile(r"(`+)(.+?)\1")
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
URL_RE = re.compile(r"https?://[^\s<>\x00]+")
TAG_RE = re.compile(r"\[(사실|추정|미확인-면접확인필요)\]|\[([SERA])(\d+)\]")


def _pill(label: str) -> str | None:
    m = re.fullmatch(r"\[(사실|추정|미확인-면접확인필요)\]", label)
    if m:
        return f'<span class="pill {FACT_TAGS[m.group(1)]}">{escape(label)}</span>'
    m = re.fullmatch(r"\[?([SERA])(\d+)\]?", label)
    if m:
        return f'<span class="pill {REF_CLASS[m.group(1)]}">{escape(label)}</span>'
    return None


def render_inline(text: str) -> str:
    stash: list[str] = []

    def keep(html: str) -> str:
        stash.append(html)
        return f"\x00{len(stash) - 1}\x00"

    def code(m: re.Match) -> str:
        body = m.group(2).strip()
        tags = re.findall(r"\[[^\]]+\]", body)
        pills = [_pill(t) for t in tags]
        if tags and "".join(tags) == re.sub(r"\s+", "", body) and all(pills):
            return keep(" ".join(p for p in pills if p))  # e.g. `[S9][S11]` -> separate pills
        return keep(_pill(body) or f"<code>{escape(m.group(2))}</code>")

    text = CODE_RE.sub(code, text)
    text = escape(text)
    text = LINK_RE.sub(lambda m: keep(
        f'<a href="{m.group(2)}">{m.group(1)}</a>'), text)

    def url(m: re.Match) -> str:
        raw = m.group(0)
        trail = ""
        while raw and raw[-1] in ".,;:)":
            trail = raw[-1] + trail
            raw = raw[:-1]
        return keep(f'<a href="{raw}">{raw}</a>') + trail

    text = URL_RE.sub(url, text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![*\w])\*(?!\s)([^*]+?)(?<!\s)\*(?![*\w])", r"<em>\1</em>", text)
    text = TAG_RE.sub(lambda m: _pill(m.group(0)) or m.group(0), text)
    text = DOT_RE.sub(lambda m: f'<span class="dot {STATUS_EMOJI[m.group(0)]}">●</span>', text)
    return re.sub(r"\x00(\d+)\x00", lambda m: stash[int(m.group(1))], text)


# --------------------------------------------------------------------------- #
# Block Markdown
# --------------------------------------------------------------------------- #
LIST_RE = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
HR_RE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)\s*([\w-]*)")
TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)*\|?\s*$")


def _indent(line: str) -> int:
    return len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip())


def _split_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]


def _is_block_start(lines: list[str], i: int) -> bool:
    line = lines[i]
    if HEADING_RE.match(line) or HR_RE.match(line) or FENCE_RE.match(line):
        return True
    if line.lstrip().startswith(">") or LIST_RE.match(line):
        return True
    return "|" in line and i + 1 < len(lines) and bool(TABLE_SEP_RE.match(lines[i + 1])) and "|" in lines[i + 1]


def render_blocks(lines: list[str]) -> str:
    out: list[str] = []
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        fm = FENCE_RE.match(line)
        if fm:
            fence = fm.group(1)
            i += 1
            body: list[str] = []
            while i < n and not lines[i].strip().startswith(fence):
                body.append(lines[i])
                i += 1
            i += 1
            out.append(f"<pre><code>{escape(chr(10).join(body))}</code></pre>")
            continue
        hm = HEADING_RE.match(line)
        if hm:
            lvl = len(hm.group(1))
            out.append(f"<h{lvl}>{render_inline(hm.group(2))}</h{lvl}>")
            i += 1
            continue
        if HR_RE.match(line):
            out.append("<hr>")
            i += 1
            continue
        if line.lstrip().startswith(">"):
            quote: list[str] = []
            while i < n and lines[i].lstrip().startswith(">"):
                quote.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append(f"<blockquote>{render_blocks(quote)}</blockquote>")
            continue
        if "|" in line and i + 1 < n and "|" in lines[i + 1] and TABLE_SEP_RE.match(lines[i + 1]):
            html, i = _render_table(lines, i)
            out.append(html)
            continue
        if LIST_RE.match(line):
            html, i = _render_list(lines, i)
            out.append(html)
            continue
        para = [line.strip()]
        i += 1
        while i < n and lines[i].strip() and not _is_block_start(lines, i):
            para.append(lines[i].strip())
            i += 1
        out.append(f"<p>{render_inline(' '.join(para))}</p>")
    return "\n".join(out)


def _render_table(lines: list[str], i: int) -> tuple[str, int]:
    header = _split_row(lines[i])
    aligns = []
    for cell in _split_row(lines[i + 1]):
        c = cell.strip()
        aligns.append("center" if c.startswith(":") and c.endswith(":") else
                      "right" if c.endswith(":") else "left")
    i += 2
    rows: list[list[str]] = []
    while i < len(lines) and lines[i].strip() and "|" in lines[i]:
        rows.append(_split_row(lines[i]))
        i += 1

    def td(tag: str, k: int, cell: str) -> str:
        a = aligns[k] if k < len(aligns) else "left"
        return f'<{tag} style="text-align:{a}">{render_inline(cell)}</{tag}>'

    head = "".join(td("th", k, c) for k, c in enumerate(header))
    body = "".join(
        "<tr>" + "".join(td("td", k, c) for k, c in enumerate(r + [""] * (len(header) - len(r)))) + "</tr>"
        for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>", i


def _render_list(lines: list[str], i: int) -> tuple[str, int]:
    n = len(lines)
    first = LIST_RE.match(lines[i])
    assert first
    base = _indent(lines[i])
    ordered = first.group(2)[0].isdigit()
    start = int(first.group(2).rstrip(".)")) if ordered else 1
    items: list[str] = []
    while i < n:
        m = LIST_RE.match(lines[i])
        if not m or _indent(lines[i]) != base or m.group(2)[0].isdigit() != ordered:
            break
        text = m.group(3)
        i += 1
        child: list[str] = []
        while i < n:
            if not lines[i].strip():
                j = i
                while j < n and not lines[j].strip():
                    j += 1
                if j < n and _indent(lines[j]) > base:
                    child.extend([""] * (j - i))
                    i = j
                    continue
                break
            if _indent(lines[i]) <= base:
                break
            child.append(lines[i])
            i += 1
        cont: list[str] = []
        k = 0
        while k < len(child) and not LIST_RE.match(child[k]):
            if child[k].strip():
                cont.append(child[k].strip())
            k += 1
        text = " ".join([text] + cont)
        cls: list[str] = []
        task = re.match(r"^\[([ xX])\]\s+(.*)$", text)
        prefix = ""
        if task:
            checked = task.group(1).lower() == "x"
            prefix = f'<span class="chk{" on" if checked else ""}">{"✓" if checked else ""}</span>'
            text = task.group(2)
            cls.append("task")
        if text.startswith("**긍정 시그널"):
            cls.append("sig-green")
        elif text.startswith("**경고 시그널"):
            cls.append("sig-red")
        sub = render_blocks(child[k:]) if k < len(child) else ""
        if sub:
            cls.append("has-sub")
        attr = f' class="{" ".join(cls)}"' if cls else ""
        items.append(f"<li{attr}>{prefix}{render_inline(text)}{sub}</li>")
    tag = "ol" if ordered else "ul"
    start_attr = f' start="{start}"' if ordered and start != 1 else ""
    return f"<{tag}{start_attr}>{''.join(items)}</{tag}>", i


def split_sections(md: str) -> list[tuple[str, list[str]]]:
    """Split at H2 lines outside fences -> [(heading_text, lines)], first is preface ('')."""
    sections: list[tuple[str, list[str]]] = [("", [])]
    fence = ""
    for line in md.splitlines():
        fm = FENCE_RE.match(line)
        if fm:
            fence = "" if fence == fm.group(1) else (fence or fm.group(1))
        if not fence and re.match(r"^##\s+\S", line):
            sections.append((line[2:].strip(), [line]))
        else:
            sections[-1][1].append(line)
    return sections


# --------------------------------------------------------------------------- #
# Dashboard
# --------------------------------------------------------------------------- #
def build_dashboard(metrics: dict, fallback_scores: list[dict] | None = None) -> str:
    cards: list[tuple[str, str, str]] = []
    scores = metrics.get("axis_scores")
    caption_extra = ""
    if not scores and fallback_scores:
        scores, caption_extra = fallback_scores, " (Executive Summary 상태 기반 환산 점수)"
    figs = [
        ("5대 평가 축 스코어카드" + caption_extra, charts.render_scorecard_svg(scores or [])),
        ("자금 런웨이 시나리오 vs 24~36개월 안전선", charts.render_runway_svg(metrics.get("runway") or {})),
        ("연도별 매출 vs 영업손익", charts.render_financials_svg(metrics.get("financials") or {})),
        ("투자 라운드 & 산업 섹터 자금 흐름",
         charts.render_funding_sector_svg(metrics.get("funding_rounds") or [], metrics.get("sector_flow") or {})),
    ]
    for title, svg in figs:
        if svg:
            cards.append(("full", title, svg))
    if not cards:
        return ""
    html = ['<section class="dashboard"><h2>Visual Dashboard (Figures)</h2>',
            '<p class="fig-note">리포트 하단 <code>dd-metrics</code> 데이터를 시각화한 요약 Figure입니다. '
            "수치의 근거와 계산 가정은 Section 4를 참조하십시오.</p><div class=\"fig-grid\">"]
    for k, (span, title, svg) in enumerate(cards, 1):
        html.append(f'<figure class="fig-card {span}"><figcaption><span class="fig-no">Figure {k}</span>'
                    f"{escape(title)}</figcaption>{svg}</figure>")
    html.append("</div></section>")
    return "".join(html)


# --------------------------------------------------------------------------- #
# HTML assembly
# --------------------------------------------------------------------------- #
CSS = """
@page { size: A4; margin: 14mm 14mm 16mm 14mm; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; color: #0F172A; background: #FFFFFF; font-size: 9.6pt; line-height: 1.58;
  font-family: 'Apple SD Gothic Neo', 'Pretendard', 'Noto Sans KR', 'Malgun Gothic', sans-serif;
  word-break: keep-all; overflow-wrap: break-word; }
.cover { background: linear-gradient(135deg, #0F172A 0%, #1E3A5F 100%); color: #FFFFFF;
  border-radius: 10px; padding: 22px 26px 20px; margin: 0 0 14px; break-inside: avoid; }
.cover .kicker { font-size: 8.5pt; letter-spacing: .14em; text-transform: uppercase; color: #93C5FD; font-weight: 700; }
.cover h1 { margin: 6px 0 4px; font-size: 22pt; line-height: 1.25; color: #FFFFFF; border: 0; padding: 0; }
.cover .sub { font-size: 9pt; color: #CBD5E1; }
.meta { border: 1px solid #E2E8F0; border-radius: 8px; padding: 8px 14px; background: #F8FAFC; margin-bottom: 8px; }
.meta ul { margin: 0; padding: 0; list-style: none; }
.meta li { margin: 2px 0; font-size: 8.8pt; color: #334155; }
.meta hr, .meta p { display: none; }
h2, h3, h4 { break-after: avoid; page-break-after: avoid; }
h2 { font-size: 14pt; color: #0F172A; margin: 20px 0 8px; padding: 4px 0 4px 10px; border-left: 5px solid #2563EB;
  background: linear-gradient(90deg, #EFF6FF, rgba(255,255,255,0)); }
h3 { font-size: 11pt; color: #1E3A5F; margin: 14px 0 6px; padding-bottom: 3px; border-bottom: 1px solid #E2E8F0; }
h4 { font-size: 10pt; color: #475569; margin: 10px 0 4px; }
p { margin: 5px 0; }
hr { border: 0; border-top: 1px solid #E2E8F0; margin: 10px 0; }
ul, ol { margin: 4px 0 6px; padding-left: 1.35em; }
li { margin: 2.5px 0; }
li > ul, li > ol { margin-top: 3px; }
li.has-sub { break-inside: avoid; page-break-inside: avoid; }
ol > li.has-sub { margin: 8px 0; padding: 6px 10px; border: 1px solid #E2E8F0; border-radius: 8px; background: #FFFFFF; }
li.sig-green { color: #166534; } li.sig-red { color: #991B1B; }
li.task { list-style: none; margin-left: -1.2em; }
.chk { display: inline-block; width: 11px; height: 11px; line-height: 10px; margin-right: 7px; text-align: center;
  border: 1.4px solid #94A3B8; border-radius: 3px; font-size: 8pt; font-weight: 800; vertical-align: -1px; }
.chk.on { background: #10B981; border-color: #10B981; color: #FFFFFF; }
blockquote { margin: 8px 0; padding: 8px 14px; border-left: 4px solid #0F172A; background: #F1F5F9;
  border-radius: 0 8px 8px 0; color: #1E293B; break-inside: avoid; }
blockquote p { margin: 2px 0; }
table { width: 100%; border-collapse: collapse; margin: 8px 0 10px; font-size: 8.7pt; border: 1px solid #E2E8F0; }
thead { display: table-header-group; }
th { background: #0F172A; color: #FFFFFF; font-weight: 700; padding: 5px 8px; text-align: left; border: 1px solid #0F172A; }
td { padding: 5px 8px; border: 1px solid #E2E8F0; vertical-align: top; }
tbody tr:nth-child(even) td { background: #F8FAFC; }
tr { break-inside: avoid; page-break-inside: avoid; }
td a { font-size: .88em; word-break: break-all; }
a { color: #1D4ED8; text-decoration: none; }
code { font-family: ui-monospace, 'SF Mono', Menlo, Consolas, monospace; font-size: .88em; background: #F1F5F9;
  border: 1px solid #E2E8F0; border-radius: 4px; padding: 0 4px; color: #0F172A; word-break: break-all; }
pre { background: #0F172A; color: #E2E8F0; padding: 10px 12px; border-radius: 8px; font-size: 8.2pt;
  white-space: pre-wrap; break-inside: avoid; }
pre code { background: none; border: 0; color: inherit; padding: 0; }
.pill { display: inline-block; padding: 0 6px; margin: 0 1px; border-radius: 999px; font-size: .78em; font-weight: 700;
  line-height: 1.55; white-space: nowrap; border: 1px solid transparent; vertical-align: 1px; word-break: normal; overflow-wrap: normal; }
.pill.fact { background: #DCFCE7; color: #166534; border-color: #BBF7D0; }
.pill.est { background: #FEF3C7; color: #92400E; border-color: #FDE68A; }
.pill.unk { background: #FEE2E2; color: #991B1B; border-color: #FECACA; }
.pill.ref-s { background: #DBEAFE; color: #1E40AF; border-color: #BFDBFE; }
.pill.ref-e { background: #EDE9FE; color: #5B21B6; border-color: #DDD6FE; }
.pill.ref-r { background: #CCFBF1; color: #115E59; border-color: #99F6E4; }
.pill.ref-a { background: #FCE7F3; color: #9D174D; border-color: #FBCFE8; }
.dot.strong { color: #10B981; } .dot.watch { color: #F59E0B; } .dot.red { color: #EF4444; } .dot.unknown { color: #94A3B8; }
.dashboard { margin: 6px 0 4px; }
.fig-note { font-size: 8.5pt; color: #475569; margin: 2px 0 8px; }
.fig-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.fig-card { grid-column: span 2; margin: 0; padding: 10px 12px 8px; background: #FFFFFF; border: 1px solid #E2E8F0;
  border-radius: 10px; break-inside: avoid; page-break-inside: avoid; }
.fig-card.half { grid-column: span 1; }
.fig-card figcaption { font-size: 9.6pt; font-weight: 700; color: #0F172A; margin-bottom: 6px; }
.fig-no { display: inline-block; background: #0F172A; color: #FFFFFF; font-size: 7.8pt; border-radius: 4px;
  padding: 0 6px; margin-right: 8px; letter-spacing: .04em; }
.fig-card svg { display: block; width: 100%; height: auto; }
.footer { margin-top: 18px; padding-top: 8px; border-top: 1px solid #E2E8F0; font-size: 8pt; color: #64748B; }
"""


def _cover(preface: list[str], company: str | None) -> tuple[str, str, str]:
    """Return (kicker, company name, remaining preface markdown) for the cover banner."""
    h1 = next((ln for ln in preface if ln.startswith("# ")), "")
    title = h1[2:].strip()
    kicker, _, name = title.partition(":")
    if not name.strip():
        kicker, name = "Company Due Diligence Report", title
    name = (company or name).strip()
    rest = [ln for ln in preface if ln is not h1]
    return kicker.strip(), name, "\n".join(rest)


def build_html(md: str, source_name: str = "report") -> str:
    metrics, body_md = extract_metrics(md)
    sections = split_sections(body_md)

    preface = sections[0][1]
    kicker, name, meta_md = _cover(preface, (metrics or {}).get("company"))
    as_of = (metrics or {}).get("as_of")
    if not as_of:
        m = re.search(r"\*\*작성일\*\*\s*:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", meta_md)
        as_of = m.group(1) if m else ""
    cover = (f'<header class="cover"><div class="kicker">{escape(kicker)}</div><h1>{escape(name)}</h1>'
             f'<div class="sub">{("기준일 " + escape(str(as_of)) + " · ") if as_of else ""}'
             "의사결정 보조 자료 (투자·법률·노무 자문 아님)</div></header>")

    dashboard = build_dashboard(metrics or {}, fallback_axis_scores(body_md))

    idx = next((k for k, (h, _) in enumerate(sections) if k > 0 and re.match(r"^2[.\s]", h)), None)
    if idx is None:
        idx = 2 if len(sections) > 2 else len(sections)

    parts = [f'<div class="meta">{render_blocks(meta_md.splitlines())}</div>' if meta_md.strip() else ""]
    for k, (_, lines) in enumerate(sections[1:], 1):
        if k == idx and dashboard:
            parts.append(dashboard)
        parts.append(render_blocks(lines))
    if idx >= len(sections) and dashboard:
        parts.append(dashboard)

    return ("<!DOCTYPE html>\n<html lang=\"ko\"><head><meta charset=\"utf-8\">"
            f"<title>{escape(name)} — {escape(kicker)}</title><style>{CSS}</style></head>"
            f"<body>{cover}{''.join(parts)}</body></html>\n")


# --------------------------------------------------------------------------- #
# PDF engine + CLI
# --------------------------------------------------------------------------- #
def find_browser() -> str | None:
    env = os.environ.get("CHROME_BIN")
    candidates = ([env] if env else []) + CHROME_CANDIDATES
    for c in candidates:
        if os.path.isabs(c):
            if os.path.isfile(c) and os.access(c, os.X_OK):
                return c
        else:
            found = shutil.which(c)
            if found:
                return found
    return None


def print_pdf(browser: str, html_path: Path, pdf_path: Path, timeout: int = 180) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="dd-pdf-profile-") as profile:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
               f"--user-data-dir={profile}", f"--print-to-pdf={pdf_path}", html_path.as_uri()]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, str(exc)
    ok = pdf_path.is_file() and pdf_path.stat().st_size > 0
    return ok, "" if ok else (proc.stderr or proc.stdout or f"browser exited with {proc.returncode}")[-600:]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Convert a due-diligence Markdown report to a PDF with figures.")
    ap.add_argument("report", type=Path, help="Markdown report path")
    ap.add_argument("-o", "--output", type=Path, help="output path (default: <report>.pdf / .html)")
    ap.add_argument("--html-only", action="store_true", help="write styled HTML only (no PDF)")
    args = ap.parse_args(argv)

    if not args.report.is_file():
        print(f"error: report not found: {args.report}", file=sys.stderr)
        return 1
    html = build_html(args.report.read_text(encoding="utf-8"), args.report.name)

    default = args.report.with_suffix(".html" if args.html_only else ".pdf")
    out = args.output or default
    out.parent.mkdir(parents=True, exist_ok=True)

    if args.html_only:
        out.write_text(html, encoding="utf-8")
        print(f"HTML written: {out}")
        return 0

    html_path = out.with_suffix(".html")
    browser = find_browser()
    if browser is None:
        html_path.write_text(html, encoding="utf-8")
        print("error: Chrome/Chromium not found (tried Google Chrome.app, google-chrome, chromium, "
              "chromium-browser).\n"
              f"  HTML saved: {html_path}\n"
              "  Open it in a browser and use Print -> Save as PDF (A4, enable 'Background graphics'),\n"
              "  or install Chrome/Chromium (or set CHROME_BIN) and re-run.", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory(prefix="dd-pdf-") as tmp:
        tmp_html = Path(tmp) / "report.html"
        tmp_html.write_text(html, encoding="utf-8")
        ok, err = print_pdf(browser, tmp_html, out.resolve())
    if not ok:
        html_path.write_text(html, encoding="utf-8")
        print(f"error: PDF conversion failed ({browser}):\n{err}\n  HTML saved: {html_path}", file=sys.stderr)
        return 3
    print(f"PDF written: {out} ({out.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
