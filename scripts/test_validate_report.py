#!/usr/bin/env python3
"""Unit tests for scripts/validate_report.py."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from validate_report import validate_report

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_REPORT = REPO_ROOT / "examples" / "sample-report-upstage.md"


class TestValidateReport(unittest.TestCase):
    def test_sample_report_passes(self) -> None:
        errors = validate_report(SAMPLE_REPORT)
        self.assertEqual(errors, [], f"Sample report failed validation: {errors}")

    def test_uncited_fact_fails(self) -> None:
        text = SAMPLE_REPORT.read_text(encoding="utf-8")
        broken = text.replace(
            "`[사실]` 2024년 4월 약 1,000억 원 규모 시리즈 B 투자를 유치했고 `[S2]`",
            "`[사실]` 출처가 빠진 매출 500억 원 주장",
            1,
        )
        # Also remove [S1] on that same line so the entire line has no citation
        lines = []
        replaced = False
        for line in broken.splitlines():
            if "출처가 빠진 매출 500억 원 주장" in line and not replaced:
                lines.append("- `[사실]` 출처가 빠진 매출 500억 원 주장.")
                replaced = True
            else:
                lines.append(line)

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "broken.md"
            p.write_text("\n".join(lines), encoding="utf-8")
            errors = validate_report(p)
            self.assertTrue(
                any("lacks source citation" in e for e in errors),
                f"Expected uncited fact error, got: {errors}",
            )

    def test_undefined_source_id_fails(self) -> None:
        text = SAMPLE_REPORT.read_text(encoding="utf-8") + "\n- `[사실]` 테스트 `[S99]`\n"
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "undef.md"
            p.write_text(text, encoding="utf-8")
            errors = validate_report(p)
            self.assertTrue(
                any("S99" in e for e in errors),
                f"Expected undefined S99 error, got: {errors}",
            )


if __name__ == "__main__":
    unittest.main()
