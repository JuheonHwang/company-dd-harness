#!/usr/bin/env python3
"""Unit tests for scripts/validate_report.py (v0.2)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from validate_report import validate_report

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_REPORT = REPO_ROOT / "examples" / "sample-report-upstage.md"


class TestValidateReport(unittest.TestCase):
    def validate_with_metrics(self, block: str) -> list[str]:
        report = SAMPLE_REPORT.read_text(encoding="utf-8")
        before, _, remainder = report.partition("```dd-metrics\n")
        _, _, after = remainder.partition("```")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.md"
            path.write_text(before + block + after, encoding="utf-8")
            return validate_report(path)

    def test_sample_report_passes(self) -> None:
        errors = validate_report(SAMPLE_REPORT)
        self.assertEqual(errors, [], f"Sample report failed validation: {errors}")

    def test_report_without_metrics_passes(self) -> None:
        self.assertEqual(self.validate_with_metrics(""), [])

    def test_valid_metrics_with_equal_runway_bounds_passes(self) -> None:
        errors = self.validate_with_metrics(
            '```dd-metrics\n'
            '{"axis_scores": [], "runway": {"scenarios": [{"min_months": 24, "max_months": 24}]}}\n'
            '```'
        )
        self.assertEqual(errors, [])

    def test_invalid_metrics_json_fails(self) -> None:
        for data in ("{broken}", '{"axis_scores": [], "runway": {"scenarios": []}, "as_of": NaN}'):
            with self.subTest(data=data):
                errors = self.validate_with_metrics(f"```dd-metrics\n{data}\n```")
                self.assertTrue(any("dd-metrics: invalid JSON" in error for error in errors), errors)

    def test_unclosed_metrics_fence_fails(self) -> None:
        errors = self.validate_with_metrics('```dd-metrics\n{"axis_scores": [], "runway": {"scenarios": []}}')
        self.assertTrue(any("dd-metrics: missing closing fence" in error for error in errors), errors)

    def test_reversed_runway_range_fails(self) -> None:
        errors = self.validate_with_metrics(
            '```dd-metrics\n'
            '{"axis_scores": [], "runway": {"scenarios": [{"min_months": 36, "max_months": 24}]}}\n'
            '```'
        )
        self.assertTrue(any("min_months <= max_months" in error for error in errors), errors)

    def test_invalid_metrics_schema_fails(self) -> None:
        for data, expected in (
            ("[]", "Expected a JSON object"),
            ('{"runway": {"scenarios": []}}', "axis_scores"),
            ('{"axis_scores": []}', "runway"),
            ('{"axis_scores": [], "runway": {"scenarios": [null]}}', "must be an object"),
            (
                '{"axis_scores": [], "runway": {"scenarios": [{"min_months": true, "max_months": 24}]}}',
                "numeric min_months and max_months",
            ),
            (
                '{"axis_scores": [], "runway": {"scenarios": []}, "financials": {"years": ["2025"], "revenue": []}}',
                "must have the same length",
            ),
        ):
            with self.subTest(data=data):
                errors = self.validate_with_metrics(f"```dd-metrics\n{data}\n```")
                self.assertTrue(any("dd-metrics" in error and expected in error for error in errors), errors)

    def test_uncited_fact_fails(self) -> None:
        text = SAMPLE_REPORT.read_text(encoding="utf-8") + "\n- `[사실]` 출처 없는 임의 주장\n"
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "broken.md"
            p.write_text(text, encoding="utf-8")
            errors = validate_report(p)
            self.assertTrue(
                any("lacks source/evidence citation" in e for e in errors),
                f"Expected uncited fact error, got: {errors}",
            )

    def test_undefined_source_id_fails(self) -> None:
        text = SAMPLE_REPORT.read_text(encoding="utf-8") + "\n- `[사실]` 테스트 `[S99]`\n"
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "undef_s.md"
            p.write_text(text, encoding="utf-8")
            errors = validate_report(p)
            self.assertTrue(
                any("S99" in e for e in errors),
                f"Expected undefined S99 error, got: {errors}",
            )

    def test_undefined_evidence_id_fails(self) -> None:
        text = SAMPLE_REPORT.read_text(encoding="utf-8") + "\n- `[추정]` 테스트 `[E99]`\n"
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "undef_e.md"
            p.write_text(text, encoding="utf-8")
            errors = validate_report(p)
            self.assertTrue(
                any("E99" in e for e in errors),
                f"Expected undefined E99 error, got: {errors}",
            )

    def test_missing_reputation_fails(self) -> None:
        text = SAMPLE_REPORT.read_text(encoding="utf-8").replace("평판", "항목")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "no_rep.md"
            p.write_text(text, encoding="utf-8")
            errors = validate_report(p)
            self.assertTrue(
                any("External Reputation" in e for e in errors),
                f"Expected missing reputation error, got: {errors}",
            )

    def test_missing_alumni_fails(self) -> None:
        text = SAMPLE_REPORT.read_text(encoding="utf-8").replace("이직 경로", "경력").replace("Alumni", "Career")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "no_alumni.md"
            p.write_text(text, encoding="utf-8")
            errors = validate_report(p)
            self.assertTrue(
                any("Alumni Exit Paths" in e for e in errors),
                f"Expected missing alumni error, got: {errors}",
            )

    def test_kr_specialist_requires_designation_table(self) -> None:
        text = SAMPLE_REPORT.read_text(encoding="utf-8").replace(
            "`career-general`, `startup-eval`",
            "`career-general`, `kr-specialist`",
            1,
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "missing_mil.md"
            p.write_text(text, encoding="utf-8")
            errors = validate_report(p)
            self.assertTrue(
                any("military designation status table" in e for e in errors),
                f"Expected missing military designation table error, got: {errors}",
            )


if __name__ == "__main__":
    unittest.main()
