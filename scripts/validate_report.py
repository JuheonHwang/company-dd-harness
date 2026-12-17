#!/usr/bin/env python3
"""Validate Company Due Diligence Markdown reports against harness guardrails.

Zero external dependencies (Python 3 standard library only).
Checks:
1. Required sections exist.
2. Evidence tags ([사실], [추정], [미확인-면접확인필요]) are used.
3. Every [사실] line includes at least one source citation ([S#]) or URL, and all cited [S#] IDs exist in the Sources table.
4. Minimum 3 risks/unknowns listed in Executive Summary.
5. Between 5 and 7 interview verification questions exist in Section 3.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REQUIRED_HEADINGS = [
    "## 1. Executive Summary",
    "## 2. 축별 상세 분석",
    "## 3. 면접 역질문 리스트",
    "## 4. 출처 목록",
    "## 5. Self-Audit 체크리스트",
]

FACT_TAG_RE = re.compile(r"\[사실\]")
SOURCE_REF_RE = re.compile(r"\[S(\d+)\]")
URL_RE = re.compile(r"https?://\S+")
SOURCE_ROW_RE = re.compile(r"^\|\s*`?S(\d+)`?\s*\|.*?(https?://\S+)")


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

    # 2. Parse Sources table
    sources_section = extract_section(text, "## 4. 출처 목록", "## 5. Self-Audit 체크리스트")
    defined_sources: set[str] = set()
    for line in sources_section.splitlines():
        m = SOURCE_ROW_RE.match(line.strip())
        if m:
            defined_sources.add(m.group(1))

    if not defined_sources:
        errors.append("Sources table has no valid entries with ID (`S1`, ...) and http(s) URL.")

    # 3. Check [사실] lines have source citations and all cited IDs are defined
    fact_count = 0
    for idx, line in enumerate(lines, start=1):
        # Skip checklist / rubric explanation lines inside Section 5
        if line.strip().startswith("- ["):
            continue
        if FACT_TAG_RE.search(line):
            fact_count += 1
            refs = SOURCE_REF_RE.findall(line)
            has_url = bool(URL_RE.search(line))
            if not refs and not has_url:
                errors.append(
                    f"Line {idx}: [사실] claim lacks source citation ([S#]) or URL: {line.strip()[:80]}"
                )
        for ref_id in SOURCE_REF_RE.findall(line):
            if ref_id not in defined_sources:
                errors.append(f"Line {idx}: Cited source [S{ref_id}] is missing from Section 4 Sources table.")

    if fact_count == 0:
        errors.append("No [사실] tagged claims found in report.")

    # 4. Check at least 3 risks in Executive Summary
    exec_section = extract_section(text, "## 1. Executive Summary", "## 2. 축별 상세 분석")
    risk_block = extract_section(exec_section, "### 핵심 리스크", None)
    risk_items = re.findall(r"^\d+\.\s+.+", risk_block, flags=re.MULTILINE)
    if len(risk_items) < 3:
        errors.append(f"Executive Summary must list at least 3 risks/unknowns (found {len(risk_items)}).")

    # 5. Check 5~7 interview questions in Section 3
    q_section = extract_section(text, "## 3. 면접 역질문 리스트", "## 4. 출처 목록")
    questions = re.findall(r"^\d+\.\s+\*\*.+", q_section, flags=re.MULTILINE)
    if not (5 <= len(questions) <= 7):
        errors.append(f"Section 3 must contain 5 to 7 numbered interview questions (found {len(questions)}).")

    # 6. Check Green/Red signals present in Section 3
    green_count = len(re.findall(r"긍정 시그널\s*\(Green\)", q_section))
    red_count = len(re.findall(r"경고 시그널\s*\(Red\)", q_section))
    if green_count < len(questions) or red_count < len(questions):
        errors.append(
            f"Each interview question must include both Green and Red signals "
            f"(questions={len(questions)}, green={green_count}, red={red_count})."
        )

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
