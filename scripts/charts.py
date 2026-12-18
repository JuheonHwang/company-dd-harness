#!/usr/bin/env python3
"""Zero-dependency inline vector SVG generators for due-diligence figures.

Every ``render_*`` function returns a self-contained ``<svg>`` string, or an
empty string when its input is missing/empty so callers can skip the figure.
All text is escaped with ``xml.sax.saxutils.escape``; the output parses as XML.
"""

from __future__ import annotations

import math
from typing import Any
from xml.sax.saxutils import escape

FONT_STACK = "'Apple SD Gothic Neo', 'Pretendard', 'Noto Sans KR', 'Malgun Gothic', sans-serif"

NAVY = "#0F172A"
SLATE = "#475569"
MUTED = "#94A3B8"
BORDER = "#E2E8F0"
WHITE = "#FFFFFF"
PANEL = "#F8FAFC"
BLUE = "#2563EB"
EMERALD = "#10B981"
CORAL = "#EF4444"

STATUS_COLORS = {"strong": "#10B981", "watch": "#F59E0B", "red": "#EF4444", "unknown": "#94A3B8"}
STATUS_LABELS = {"strong": "양호", "watch": "주의", "red": "위험", "unknown": "미확인"}
STATUS_TINTS = {"strong": "#ECFDF5", "watch": "#FFFBEB", "red": "#FEF2F2", "unknown": "#F1F5F9"}


# --------------------------------------------------------------------------- #
# Low-level helpers
# --------------------------------------------------------------------------- #
def _e(value: Any) -> str:
    return escape(str(value), {'"': "&quot;"})


def _n(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".") if x == x else "0"


def _num(value: Any) -> float | None:
    """Coerce to a finite float, otherwise ``None`` (bool/NaN/garbage -> None)."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _status(value: Any) -> str:
    return value if isinstance(value, str) and value in STATUS_COLORS else "unknown"


def _char_w(ch: str, size: float) -> float:
    o = ord(ch)
    if o >= 0x1100 and (o <= 0x11FF or 0x2E80 <= o <= 0xD7AF or 0xF900 <= o <= 0xFAFF or 0xFF00 <= o <= 0xFFEF):
        return size * 1.0
    if ch in "ilIj.,:;'|!() ":
        return size * 0.36
    if ch in "mwMW@%":
        return size * 0.88
    if ch.isupper() or ch.isdigit():
        return size * 0.62
    return size * 0.56


def _tw(text: str, size: float, weight: str = "normal") -> float:
    w = sum(_char_w(c, size) for c in text)
    return w * 1.07 if weight in ("bold", "600", "700") else w


def _fit(text: str, size: float, max_w: float, weight: str = "normal") -> str:
    if _tw(text, size, weight) <= max_w:
        return text
    out = ""
    for ch in text:
        if _tw(out + ch + "…", size, weight) > max_w:
            break
        out += ch
    return out.rstrip() + "…"


def _wrap(text: str, size: float, max_w: float, max_lines: int = 2) -> list[str]:
    lines: list[str] = []
    cur = ""
    for ch in text:
        if _tw(cur + ch, size) > max_w and cur:
            lines.append(cur.rstrip())
            cur = ch.lstrip() if ch == " " else ch
        else:
            cur += ch
    if cur.strip():
        lines.append(cur.rstrip())
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = _fit(lines[-1] + "…" * 2, size, max_w)
    return lines


def _text(x: float, y: float, s: str, size: float = 12, fill: str = NAVY, weight: str = "normal",
          anchor: str = "start", extra: str = "") -> str:
    return (f'<text x="{_n(x)}" y="{_n(y)}" font-size="{_n(size)}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{anchor}"{(" " + extra) if extra else ""}>{_e(s)}</text>')


def _rect(x: float, y: float, w: float, h: float, fill: str, rx: float = 0, stroke: str = "",
          stroke_w: float = 1, extra: str = "") -> str:
    st = f' stroke="{stroke}" stroke-width="{_n(stroke_w)}"' if stroke else ""
    return (f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(max(w, 0))}" height="{_n(max(h, 0))}" '
            f'rx="{_n(rx)}" fill="{fill}"{st}{(" " + extra) if extra else ""}/>')


def _line(x1: float, y1: float, x2: float, y2: float, stroke: str = BORDER, width: float = 1,
          dash: str = "") -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{_n(x1)}" y1="{_n(y1)}" x2="{_n(x2)}" y2="{_n(y2)}" '
            f'stroke="{stroke}" stroke-width="{_n(width)}"{d}/>')


def _pill(x: float, y: float, w: float, h: float, label: str, bg: str, fg: str = WHITE,
          size: float = 11, anchor_x: str = "left") -> str:
    """Rounded badge. ``y`` is the top; ``anchor_x='right'`` right-aligns at x."""
    left = x - w if anchor_x == "right" else x
    return (_rect(left, y, w, h, bg, rx=h / 2)
            + _text(left + w / 2, y + h / 2 + size * 0.36, label, size, fg, "bold", "middle"))


def _svg(width: float, height: float, body: str, label: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_n(width)} {_n(height)}" '
            f'width="100%" role="img" aria-label="{_e(label)}" font-family="{_e(FONT_STACK)}" '
            f'preserveAspectRatio="xMidYMid meet">'
            f'{_rect(0, 0, width, height, WHITE)}{body}</svg>')


def _fmt_num(v: float, decimals: int | None = None) -> str:
    if decimals is not None:
        return f"{v:,.{decimals}f}"
    return f"{v:,.0f}" if abs(v - round(v)) < 1e-9 else f"{v:,.1f}"


def _nice_step(span: float, target: int = 5) -> float:
    raw = span / target if span > 0 else 1.0
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


# --------------------------------------------------------------------------- #
# a) Scorecard
# --------------------------------------------------------------------------- #
def render_scorecard_svg(axis_scores: list[dict]) -> str:
    rows = [r for r in (axis_scores or []) if isinstance(r, dict)]
    if not rows:
        return ""
    W, pad = 760, 24
    bar_x, bar_w = 330, 230
    row_h, top = 62, 44
    H = top + row_h * len(rows) + 14
    out = [
        _text(pad, 26, "평가 축", 11, SLATE, "bold"),
        _text(bar_x, 26, "점수 (0 – 5)", 11, SLATE, "bold"),
        _text(W - pad, 26, "상태", 11, SLATE, "bold", "end"),
    ]
    for t in range(6):
        tx = bar_x + bar_w * t / 5
        out.append(_text(tx, 40, str(t), 9.5, MUTED, "normal", "middle"))
    out.append(_line(pad, top - 2, W - pad, top - 2, BORDER))

    for i, r in enumerate(rows):
        y0 = top + i * row_h
        status = _status(r.get("status"))
        color = STATUS_COLORS[status]
        score = _num(r.get("score"))
        label = str(r.get("label", "") or "")
        note = str(r.get("note", "") or "")
        out.append(_text(pad, y0 + 24, _fit(label, 14, bar_x - pad - 24, "bold"), 14, NAVY, "bold"))
        for k, line in enumerate(_wrap(note, 11, bar_x - pad - 24, 2)):
            out.append(_text(pad, y0 + 41 + k * 13, line, 11, SLATE))
        by = y0 + 17
        out.append(_rect(bar_x, by, bar_w, 14, BORDER, rx=7))
        if score is not None:
            s = min(max(score, 0.0), 5.0)
            if s > 0:
                out.append(_rect(bar_x, by, max(bar_w * s / 5, 14), 14, color, rx=7))
            for t in range(1, 5):
                tx = bar_x + bar_w * t / 5
                out.append(_line(tx, by + 2, tx, by + 12, WHITE, 1))
            out.append(_text(bar_x + bar_w + 12, by + 13, f"{s:.1f}", 14, NAVY, "bold"))
            out.append(_text(bar_x + bar_w + 12 + _tw(f"{s:.1f}", 14, "bold") + 3, by + 13, "/ 5", 10, MUTED))
        else:
            out.append(_text(bar_x + bar_w + 12, by + 12, "N/A", 12, MUTED, "bold"))
        out.append(_pill(W - pad, by - 3, 64, 20, STATUS_LABELS[status], color, WHITE, 11, "right"))
        if i < len(rows) - 1:
            out.append(_line(pad, y0 + row_h - 2, W - pad, y0 + row_h - 2, "#F1F5F9"))
    return _svg(W, H, "".join(out), "5대 평가 축 스코어카드")


# --------------------------------------------------------------------------- #
# b) Runway
# --------------------------------------------------------------------------- #
def render_runway_svg(runway: dict) -> str:
    if not isinstance(runway, dict):
        return ""
    scen = []
    for s in runway.get("scenarios") or []:
        if not isinstance(s, dict):
            continue
        lo, hi = _num(s.get("min_months")), _num(s.get("max_months"))
        if lo is None and hi is None:
            continue
        lo = hi if lo is None else lo
        hi = lo if hi is None else hi
        if lo > hi:
            lo, hi = hi, lo
        scen.append((str(s.get("name", "") or ""), max(lo, 0.0), max(hi, 0.0), _status(s.get("status"))))
    if not scen:
        return ""

    safe_min = _num(runway.get("safety_min_months")) or 24.0
    safe_tgt = _num(runway.get("safety_target_months")) or 36.0
    burn = _num(runway.get("monthly_burn_krw_100m"))
    XMAX = 48.0
    W, x0, x1 = 760, 40, 720
    px = (x1 - x0) / XMAX
    mx = lambda m: x0 + min(max(m, 0.0), XMAX) * px  # noqa: E731

    plot_top = 66
    row_h = 62
    first_row = plot_top + 34
    plot_bot = first_row + row_h * len(scen)
    H = plot_bot + 52
    out: list[str] = []

    red_end = min(12.0, safe_min)
    zones = [(0.0, red_end, "#FEE2E2", "#B91C1C", "위험 구간"),
             (red_end, safe_min, "#FEF9C3", "#A16207", "주의 구간"),
             (safe_min, XMAX, "#DCFCE7", "#15803D", "안전 구간")]
    for a, b, bg, fg, name in zones:
        if b - a <= 0:
            continue
        out.append(_rect(mx(a), plot_top, mx(b) - mx(a), plot_bot - plot_top, bg))
        out.append(_text(mx(a) + 10, plot_top + 18, name, 11, fg, "bold"))
    out.append(_rect(x0, plot_top, x1 - x0, plot_bot - plot_top, "none", stroke=BORDER))

    if burn is not None:
        out.append(_pill(x0, 14, 18 + _tw(f"월간 Burn 약 {_fmt_num(burn)}억 원", 11.5, "bold"), 24,
                         f"월간 Burn 약 {_fmt_num(burn)}억 원", NAVY, WHITE, 11.5))
    out.append(_text(x1, 31, "런웨이 (개월)", 11, SLATE, "bold", "end"))

    for m, name, color in ((safe_min, f"{_fmt_num(safe_min)}M 안전선 하한", "#B45309"),
                           (safe_tgt, f"{_fmt_num(safe_tgt)}M 안전 목표", "#15803D")):
        if 0 < m <= XMAX:
            out.append(_line(mx(m), plot_top - 6, mx(m), plot_bot, color, 1.5, "5 4"))
            out.append(_text(mx(m), plot_top - 12, name, 11, color, "bold", "middle"))

    for i, (name, lo, hi, status) in enumerate(scen):
        y = first_row + i * row_h
        color = STATUS_COLORS[status]
        title = _fit(name, 12.5, x1 - x0 - 16, "bold")
        tw = _tw(title, 12.5, "bold")
        out.append(_rect(x0 + 6, y - 2, tw + 18, 20, WHITE, rx=4, extra='fill-opacity="0.85"'))
        out.append(_text(x0 + 12, y + 13, title, 12.5, NAVY, "bold"))
        bx0, bx1 = mx(lo), mx(hi)
        bw = max(bx1 - bx0, 6)
        out.append(_rect(bx0, y + 24, bw, 20, color, rx=5, stroke=WHITE, stroke_w=1))
        overflow = hi > XMAX
        label = f"{_fmt_num(lo)}~{_fmt_num(hi)}M" if abs(hi - lo) > 1e-9 else f"{_fmt_num(lo)}M"
        lw = _tw(label, 12, "bold")
        if bx0 + bw + 8 + lw <= x1 - 4:
            out.append(_text(bx0 + bw + 8, y + 39, label, 12, NAVY, "bold"))
        elif bx0 - 8 - lw >= x0 + 4:
            out.append(_text(bx0 - 8, y + 39, label, 12, NAVY, "bold", "end"))
        else:
            out.append(_text(bx0 + bw / 2, y + 39, label, 12, WHITE, "bold", "middle"))
        if overflow:
            out.append(_text(x1 - 4, y + 39, "▶", 10, WHITE, "bold", "end"))

    for t in range(0, int(XMAX) + 1, 6):
        out.append(_line(mx(t), plot_bot, mx(t), plot_bot + 5, SLATE))
        out.append(_text(mx(t), plot_bot + 20, f"{t}M", 10.5, SLATE, "normal", "middle"))
    out.append(_text((x0 + x1) / 2, plot_bot + 40,
                     f"안전선 기준: {_fmt_num(safe_min)}~{_fmt_num(safe_tgt)}개월 (미만 시 리스크 경고)", 10.5, MUTED,
                     "normal", "middle"))
    return _svg(W, H, "".join(out), "런웨이 시나리오 범위 차트")


# --------------------------------------------------------------------------- #
# c) Financials
# --------------------------------------------------------------------------- #
def render_financials_svg(financials: dict) -> str:
    if not isinstance(financials, dict):
        return ""
    years = [str(y) for y in (financials.get("years") or [])]
    rev_raw = financials.get("revenue") or []
    op_raw = financials.get("operating_income") or []
    if not years:
        return ""
    rev = [_num(rev_raw[i]) if i < len(rev_raw) else None for i in range(len(years))]
    op = [_num(op_raw[i]) if i < len(op_raw) else None for i in range(len(years))]
    vals = [v for v in rev + op if v is not None]
    if not vals:
        return ""
    unit = str(financials.get("unit", "") or "")

    W, H = 760, 400
    left, right, top, bottom = 84, 736, 70, 336
    vmin, vmax = min(0.0, min(vals)), max(0.0, max(vals))
    step = _nice_step((vmax - vmin) or 1.0)
    tmin, tmax = math.floor(vmin / step + 1e-9) * step, math.ceil(vmax / step - 1e-9) * step
    if tmax == tmin:
        tmax = tmin + step
    pad_v = step * 0.35
    dmin, dmax = (tmin - pad_v if tmin < 0 else tmin), tmax + pad_v
    ypx = lambda v: top + (dmax - v) / (dmax - dmin) * (bottom - top)  # noqa: E731
    out: list[str] = []

    # legend + unit
    lx = left
    for color, name in ((BLUE, "매출"), (EMERALD, "영업이익 (흑자)"), (CORAL, "영업손실 (적자)")):
        out.append(_rect(lx, 22, 12, 12, color, rx=3))
        out.append(_text(lx + 18, 32.5, name, 11.5, SLATE))
        lx += 18 + _tw(name, 11.5) + 22
    if unit:
        out.append(_text(right, 32.5, f"단위: {unit}", 11.5, SLATE, "bold", "end"))

    t = tmin
    while t <= tmax + step * 1e-6:
        y = ypx(t)
        zero = abs(t) < step * 1e-6
        if not zero:
            out.append(_line(left, y, right, y, BORDER, 1, "3 3"))
        out.append(_text(left - 10, y + 4, _fmt_num(t), 10.5, SLATE, "normal", "end"))
        t += step

    n = len(years)
    gw = (right - left) / n
    bw = min(58.0, gw * 0.28)
    gap = 8.0
    y0 = ypx(0)
    for i, year in enumerate(years):
        cx = left + gw * (i + 0.5)
        for j, (v, kind) in enumerate(((rev[i], "rev"), (op[i], "op"))):
            bx = cx - gap / 2 - bw if j == 0 else cx + gap / 2
            if v is None:
                out.append(_text(bx + bw / 2, y0 - 6, "n/a", 11, MUTED, "bold", "middle"))
                continue
            color = BLUE if kind == "rev" else (EMERALD if v >= 0 else CORAL)
            yv = ypx(v)
            ytop, h = (yv, y0 - yv) if v >= 0 else (y0, yv - y0)
            if abs(h) < 1:
                h = 1
            out.append(_rect(bx, ytop, bw, h, color, rx=3))
            label = _fmt_num(v)
            if v >= 0:
                out.append(_text(bx + bw / 2, ytop - 6, label, 12, NAVY, "bold", "middle"))
            else:
                out.append(_text(bx + bw / 2, ytop + h + 15, label, 12, "#B91C1C", "bold", "middle"))
        out.append(_text(cx, bottom + 28, year, 13, NAVY, "bold", "middle"))
    out.append(_line(left, y0, right, y0, NAVY, 1.4))
    out.append(_line(left, top, left, bottom, BORDER, 1))
    return _svg(W, H, "".join(out), "연도별 매출 및 영업손익 그룹 막대 차트")


# --------------------------------------------------------------------------- #
# d) Funding rounds + sector flow
# --------------------------------------------------------------------------- #
def _delta_label(before: float | None, after: float | None, unit: str) -> tuple[str, str]:
    if before is None or after is None:
        return "", SLATE
    diff = after - before
    color = EMERALD if diff > 0 else (CORAL if diff < 0 else SLATE)
    if "%" in unit:
        return f"{diff:+.0f}%p", color
    if before > 0:
        return f"×{after / before:.1f}", color
    return "", SLATE


def render_funding_sector_svg(funding_rounds: list[dict], sector_flow: dict) -> str:
    rounds = []
    for r in funding_rounds or []:
        if not isinstance(r, dict):
            continue
        amt = _num(r.get("amount_krw_100m"))
        if amt is None and not r.get("round") and not r.get("date"):
            continue
        rounds.append((str(r.get("date", "") or ""), str(r.get("round", "") or ""), amt))
    sf = sector_flow if isinstance(sector_flow, dict) else {}
    metrics = [m for m in (sf.get("metrics") or []) if isinstance(m, dict)]
    temp = _status(sf.get("temperature"))
    temp_label = str(sf.get("label", "") or "")
    has_sector = bool(metrics or temp_label)
    if not rounds and not has_sector:
        return ""

    W = 760
    lx0, lx1 = 20, 372
    rx0, rx1 = 400, 740
    head = 58
    row_h, card_h, card_gap = 50, 74, 10
    sector_h = head + (36 if temp_label else 0) + len(metrics) * (card_h + card_gap)
    H = max(head + max(len(rounds), 1) * row_h + 16, sector_h + 12, 190)
    out: list[str] = []

    # --- left: funding timeline ------------------------------------------- #
    out.append(_text(lx0, 28, "투자 라운드 타임라인", 14, NAVY, "bold"))
    out.append(_text(lx1, 28, "규모: 억 원", 10.5, SLATE, "normal", "end"))
    out.append(_line(lx0, 38, lx1, 38, NAVY, 1.5))
    out.append(_line((lx1 + rx0) / 2, 14, (lx1 + rx0) / 2, H - 14, BORDER))
    if rounds:
        amounts = [a for _, _, a in rounds if a is not None and a > 0]
        amax = max(amounts) if amounts else 1.0
        bar_x, bar_max = lx0 + 90, 180.0
        line_x = lx0 + 76
        out.append(_line(line_x, head + 6, line_x, head + row_h * len(rounds) - 14, BORDER, 2))
        for i, (date, name, amt) in enumerate(rounds):
            y = head + i * row_h
            out.append(_text(lx0, y + 17, _fit(date, 12, 68, "bold"), 12, SLATE, "bold"))
            out.append(f'<circle cx="{_n(line_x)}" cy="{_n(y + 13)}" r="5" fill="{BLUE}" stroke="{WHITE}" stroke-width="2"/>')
            out.append(_text(bar_x, y + 17, _fit(name, 12.5, lx1 - bar_x, "bold"), 12.5, NAVY, "bold"))
            if amt is None:
                out.append(_text(bar_x, y + 36, "규모 미공개", 11, MUTED))
                continue
            bw = max(bar_max * amt / amax, 4.0) if amt > 0 else 4.0
            out.append(_rect(bar_x, y + 24, bw, 14, BLUE, rx=4))
            out.append(_text(bar_x + bw + 8, y + 36, f"{_fmt_num(amt)}억", 12, NAVY, "bold"))
    else:
        out.append(_text((lx0 + lx1) / 2, head + 40, "공개된 투자 라운드 정보 없음", 12, MUTED, "normal", "middle"))

    # --- right: sector flow ------------------------------------------------ #
    out.append(_text(rx0, 28, "산업 섹터 자금 흐름 (Before → After)", 14, NAVY, "bold"))
    out.append(_line(rx0, 38, rx1, 38, NAVY, 1.5))
    y = head
    if temp_label:
        color = STATUS_COLORS[temp]
        label = _fit(temp_label, 12, rx1 - rx0 - 52, "bold")
        w = min(_tw(label, 12, "bold") + 40, rx1 - rx0)
        out.append(_rect(rx0, y - 4, w, 26, STATUS_TINTS[temp], rx=13, stroke=color))
        out.append(f'<circle cx="{_n(rx0 + 15)}" cy="{_n(y + 9)}" r="5" fill="{color}"/>')
        out.append(_text(rx0 + 28, y + 14, label, 12, NAVY, "bold"))
        y += 36
    if not metrics:
        out.append(_text((rx0 + rx1) / 2, y + 30, "섹터 지표 없음", 12, MUTED, "normal", "middle"))
    box_w, cw = 128.0, rx1 - rx0
    for m in metrics:
        bv, av = _num(m.get("before_val")), _num(m.get("after_val"))
        unit = str(m.get("unit", "") or "")
        before = str(m.get("before") or (f"{_fmt_num(bv)}{unit}" if bv is not None else "-"))
        after = str(m.get("after") or (f"{_fmt_num(av)}{unit}" if av is not None else "-"))
        out.append(_rect(rx0, y, cw, card_h, WHITE, rx=8, stroke=BORDER))
        delta, dcolor = _delta_label(bv, av, unit)
        right_w = 0.0
        if delta:
            dw = _tw(delta, 11.5, "bold") + 18
            out.append(_pill(rx1 - 10, y + 8, dw, 20, delta, dcolor, WHITE, 11.5, "right"))
            right_w = dw + 8
        out.append(_text(rx0 + 12, y + 23, _fit(str(m.get("label", "") or ""), 12, cw - 24 - right_w, "bold"),
                         12, NAVY, "bold"))
        by = y + 36
        out.append(_rect(rx0 + 12, by, box_w, 30, "#F1F5F9", rx=6, stroke=BORDER))
        out.append(_text(rx0 + 12 + box_w / 2, by + 20, _fit(before, 12.5, box_w - 12, "bold"), 12.5, SLATE,
                         "bold", "middle"))
        ax0, ax1 = rx0 + 12 + box_w + 8, rx1 - 12 - box_w - 8
        ay = by + 15
        out.append(_line(ax0, ay, ax1 - 5, ay, SLATE, 2))
        out.append(f'<polygon points="{_n(ax1)},{_n(ay)} {_n(ax1 - 8)},{_n(ay - 5)} {_n(ax1 - 8)},{_n(ay + 5)}" fill="{SLATE}"/>')
        tcolor = STATUS_COLORS[temp]
        out.append(_rect(rx1 - 12 - box_w, by, box_w, 30, STATUS_TINTS[temp], rx=6, stroke=tcolor, stroke_w=1.5))
        out.append(_text(rx1 - 12 - box_w / 2, by + 20, _fit(after, 12.5, box_w - 12, "bold"), 12.5, NAVY, "bold",
                         "middle"))
        y += card_h + card_gap
    return _svg(W, H, "".join(out), "투자 라운드 타임라인 및 섹터 자금 흐름")
