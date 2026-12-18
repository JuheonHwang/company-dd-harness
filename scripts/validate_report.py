#!/usr/bin/env python3
"""Validate Company Due Diligence Markdown reports (v0.2) against harness guardrails.

Zero external dependencies (Python 3 standard library only).
Checks:
1. Required v0.2 sections exist (Executive Summary, Bullet Summary, Interview Questions,
   Evidence & Sources, Self-Audit).
2. Runway estimation (24-36M safety benchmark) and Sector Capital Flow sections are present.
3. Every [사실] line includes at least one citation ([S#], [E#], [R#]) or URL, and all
   cited [S#] / [E#] IDs exist in Section 4.
4. Minimum 3 risks/unknowns listed in Executive Summary.
5. Between 5 and 7 interview verification questions exist in Section 3, each with Green/Red signals.
6. Optional dd-metrics blocks contain JSON with valid runway ranges and aligned financial years/revenue.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REQUIRED_HEADINGS = [
    "## 1. Executive Summary",
    "## 2. 축별 핵심 요약",
    "## 3. 면접 역질문 리스트",
    "## 4. 상세 근거 및 출처",
    "## 5. Self-Audit 체크리스트",
]

FACT_TAG_RE = re.compile(r"\[사실\]")
SOURCE_REF_RE = re.compile(r"\[S(\d+)\]")
EVIDENCE_REF_RE = re.compile(r"\[E(\d+)\]")
REVIEW_REF_RE = re.compile(r"\[R(\d+)\]")
ALUMNI_REF_RE = re.compile(r"\[A(\d+)\]")
URL_RE = re.compile(r"https?://\S+")
SOURCE_ROW_RE = re.compile(r"^\|\s*`?S(\d+)`?\s*\|.*?(https?://\S+)")
EVIDENCE_DEF_RE = re.compile(r"^-\s+\*\*`?E(\d+)`?")
METRICS_BLOCK_RE = re.compile(
    r"^ {0,3}```dd-metrics[ \t]*$(?:\n|\Z)(.*?)(^ {0,3}```[ \t]*$|\Z)",
    re.MULTILINE | re.DOTALL,
)


def reject_json_constant(token: str) -> None:
    raise ValueError(f"{token} is not a JSON value")


def validate_metrics(metrics: object) -> list[str]:
    if not isinstance(metrics, dict):
        return ["Expected a JSON object."]

    errors: list[str] = []
    if not isinstance(metrics.get("axis_scores"), list):
        errors.append("axis_scores must be an array.")

    runway = metrics.get("runway")
    scenarios = runway.get("scenarios") if isinstance(runway, dict) else None
    if not isinstance(scenarios, list):
        errors.append("runway must be an object with a scenarios array.")
    else:
        for index, scenario in enumerate(scenarios, start=1):
            label = f"runway.scenarios item {index}"
            if not isinstance(scenario, dict):
                errors.append(f"{label} must be an object.")
                continue
            minimum, maximum = scenario.get("min_months"), scenario.get("max_months")
            if type(minimum) not in (int, float) or type(maximum) not in (int, float):
                errors.append(f"{label} must have numeric min_months and max_months.")
            elif minimum > maximum:
                errors.append(f"{label} must satisfy min_months <= max_months.")

    if "financials" in metrics:
        financials = metrics["financials"]
        if not isinstance(financials, dict):
            errors.append("financials must be an object.")
        else:
            years, revenue = financials.get("years"), financials.get("revenue")
            if not isinstance(years, list) or not isinstance(revenue, list):
                errors.append("financials.years and financials.revenue must be arrays.")
            elif len(years) != len(revenue):
                errors.append("financials.years and financials.revenue must have the same length.")

    return errors


def extract_section(text: str, start_prefix: str, next_prefix: str | None) -> str:
    start_idx = text.find(start_prefix)
    if start_idx == -1:
        return ""
    if next_prefix is None:
        return text[start_idx:]
    end_idx = text.find(next_prefix, start_idx + len(start_prefix))
    return text[start_idx:] if end_idx == -1 else text[start_idx:end_idx]


def validate_report(path: Path) -> list[str]:
    errors: list[str] = []
    if not path.exists():
        return [f"File not found: {path}"]

    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    # 1. Required headings
    for heading in REQUIRED_HEADINGS:
        if heading not in text:
            errors.append(f"Missing required section heading: '{heading}'")

    # 2. Parse Section 4 Evidence IDs (E#) and Sources table (S#)
    sec4 = extract_section(text, "## 4. 상세 근거 및 출처", "## 5. Self-Audit 체크리스트")
    defined_sources: set[str] = set()
    defined_evidence: set[str] = set()
    for line in sec4.splitlines():
        stripped = line.strip()
        ms = SOURCE_ROW_RE.match(stripped)
        if ms:
            defined_sources.add(ms.group(1))
        me = EVIDENCE_DEF_RE.match(stripped)
        if me:
            defined_evidence.add(me.group(1))

    if not defined_sources:
        errors.append("Section 4 Sources table has no valid entries with ID (`S1`, ...) and http(s) URL.")
    if not defined_evidence:
        errors.append('Section 4.1 must define structured evidence items (`- **`E1`** ...`).')

    # 3. Runway and Sector Capital Flow presence checks inside Section 2
    sec2 = extract_section(text, "## 2. 축별 핵심 요약", "## 3. 면접 역질문 리스트")
    if "예상 런웨이" not in sec2 and "런웨이" not in sec2:
        errors.append("Section 2 must include an explicit Runway estimation item ('예상 런웨이').")
    if "섹터 자금" not in sec2 and "자금 흐름" not in sec2:
        errors.append("Section 2 must include an explicit Sector Capital Flow item ('섹터 자금').")
    if "평판" not in sec2:
        errors.append("Section 2 must include an explicit External Reputation item ('세간/대외 평판').")
    if "이직 경로" not in sec2 and "Alumni" not in sec2:
        errors.append("Section 2 must include an explicit Alumni Exit Paths item ('출신 이직 경로' / 'Alumni').")
    if "kr-specialist" in text and ("지정업체 여부" not in sec2 and "병역특례" not in sec2):
        errors.append(
            "Preset 'kr-specialist' is enabled, so Section 2.6 must include the military designation status table."
        )

    # 4. Check [사실] lines have citations and all cited [S#]/[E#] IDs are defined
    fact_count = 0
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("- ["):
            continue
        if FACT_TAG_RE.search(line):
            fact_count += 1
            has_ref = bool(
                SOURCE_REF_RE.search(line)
                or EVIDENCE_REF_RE.search(line)
                or REVIEW_REF_RE.search(line)
                or ALUMNI_REF_RE.search(line)
                or URL_RE.search(line)
            )
            if not has_ref:
                errors.append(
                    f"Line {idx}: [사실] claim lacks source/evidence citation ([S#]/[E#]/[R#]) or URL: {stripped[:80]}"
                )
        for ref_id in SOURCE_REF_RE.findall(line):
            if ref_id not in defined_sources:
                errors.append(f"Line {idx}: Cited source [S{ref_id}] is missing from Section 4 Sources table.")
        for ev_id in EVIDENCE_REF_RE.findall(line):
            if ev_id not in defined_evidence:
                errors.append(f"Line {idx}: Cited evidence [E{ev_id}] is missing from Section 4.1 Evidence list.")

    if fact_count == 0:
        errors.append("No [사실] tagged claims found in report.")

    # 5. Check at least 3 risks in Executive Summary
    exec_section = extract_section(text, "## 1. Executive Summary", "## 2. 축별 핵심 요약")
    risk_block = extract_section(exec_section, "### 핵심 리스크", None)
    risk_items = re.findall(r"^\d+\.\s+.+", risk_block, flags=re.MULTILINE)
    if len(risk_items) < 3:
        errors.append(f"Executive Summary must list at least 3 risks/unknowns (found {len(risk_items)}).")

    # 6. Check 5~7 interview questions in Section 3 with Green/Red signals
    q_section = extract_section(text, "## 3. 면접 역질문 리스트", "## 4. 상세 근거 및 출처")
    questions = re.findall(r"^\d+\.\s+\*\*.+", q_section, flags=re.MULTILINE)
    if not (5 <= len(questions) <= 7):
        errors.append(f"Section 3 must contain 5 to 7 numbered interview questions (found {len(questions)}).")

    green_count = len(re.findall(r"긍정 시그널\s*\(Green\)", q_section))
    red_count = len(re.findall(r"경고 시그널\s*\(Red\)", q_section))
    if green_count < len(questions) or red_count < len(questions):
        errors.append(
            f"Each interview question must include both Green and Red signals "
            f"(questions={len(questions)}, green={green_count}, red={red_count})."
        )

    # 7. Validate visualization data when present
    for block in METRICS_BLOCK_RE.finditer(text):
        line = text.count("\n", 0, block.start()) + 1
        label = f"Line {line}: dd-metrics"
        if not block.group(2):
            errors.append(f"{label}: missing closing fence.")
            continue
        try:
            metrics = json.loads(block.group(1), parse_constant=reject_json_constant)
        except (ValueError, RecursionError) as exc:
            errors.append(f"{label}: invalid JSON ({exc}).")
            continue
        errors.extend(f"{label}: {error}" for error in validate_metrics(metrics))

    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Usage: python3 scripts/validate_report.py <path-to-report.md>", file=sys.stderr)
        return 2

    target = Path(argv[1])
    errors = validate_report(target)
    if errors:
        print(f"FAIL: {target} ({len(errors)} issue(s))")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"PASS: {target} passed all due diligence harness checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
