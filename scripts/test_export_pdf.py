#!/usr/bin/env python3
"""Unit tests for scripts/charts.py and scripts/export_pdf.py."""

from __future__ import annotations

import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import charts
import export_pdf

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_REPORT = REPO_ROOT / "examples" / "sample-report-upstage.md"

METRICS = {
    "company": "업스테이지 (Upstage) <&>",
    "as_of": "2026-12-17",
    "axis_scores": [
        {"label": "재무·런웨이", "status": "watch", "score": 3.0, "note": "보수 12~18M / 기본 24~36M"},
        {"label": "섹터 자금 흐름 & BM", "status": "strong", "score": 4.5, "note": "순풍 <강세>"},
        {"label": "기술력", "status": "red", "score": 1.2, "note": "매우 긴 노트 " * 12},
        {"label": "역할 적합성", "status": "unknown", "score": None, "note": ""},
    ],
    "runway": {
        "safety_min_months": 24, "safety_target_months": 36, "monthly_burn_krw_100m": 25.3,
        "scenarios": [
            {"name": "보수 시나리오 (추가 조달 미반영)", "min_months": 12, "max_months": 18, "status": "watch"},
            {"name": "기본 시나리오 (2026 조달 반영)", "min_months": 24, "max_months": 36, "status": "strong"},
        ],
    },
    "financials": {"unit": "억 원", "years": ["2023", "2024", "2025"],
                   "revenue": [46, 139, 248], "operating_income": [None, -401, -304]},
    "funding_rounds": [
        {"date": "2021", "round": "Series A", "amount_krw_100m": 316},
        {"date": "2024-04", "round": "Series B", "amount_krw_100m": 1000},
        {"date": "2025-08", "round": "Series B Bridge", "amount_krw_100m": 620},
    ],
    "sector_flow": {
        "temperature": "strong", "label": "초강세 순풍 (Strong Tailwind)",
        "metrics": [
            {"label": "한국 VC 내 AI 비중", "before": "21% (2025)", "after": "60% (2026)",
             "before_val": 21, "after_val": 60, "unit": "%"},
            {"label": "국가 AI 예산", "before": "3.3조 (2025)", "after": "10.1조 (2026)",
             "before_val": 3.3, "after_val": 10.1, "unit": "조 원"},
        ],
    },
}


def _sample_without_metrics() -> str:
    sample = SAMPLE_REPORT.read_text(encoding="utf-8")
    sample = export_pdf.METRICS_RE.sub("", sample)
    return "\n".join(line for line in sample.split("\n") if "dd-metrics" not in line)


def _report_with_metrics(metrics: dict | None = None) -> str:
    base = _sample_without_metrics()
    block = json.dumps(METRICS if metrics is None else metrics, ensure_ascii=False, indent=2)
    return base + f"\n\n```dd-metrics\n{block}\n```\n"


class TestCharts(unittest.TestCase):
    def assertValidSvg(self, svg: str) -> ET.Element:
        self.assertTrue(svg.startswith("<svg"), svg[:60])
        root = ET.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertIn("viewBox", root.attrib)
        return root

    def test_all_four_figures_are_valid_xml(self) -> None:
        figs = [
            charts.render_scorecard_svg(METRICS["axis_scores"]),
            charts.render_runway_svg(METRICS["runway"]),
            charts.render_financials_svg(METRICS["financials"]),
            charts.render_funding_sector_svg(METRICS["funding_rounds"], METRICS["sector_flow"]),
        ]
        for svg in figs:
            self.assertValidSvg(svg)
        self.assertIn("재무·런웨이", figs[0])
        self.assertIn("#10B981", figs[0])
        self.assertIn("12~18M", figs[1])
        self.assertIn("24M 안전선", figs[1])
        self.assertIn("-401", figs[2])
        self.assertIn("1,000억", figs[3])
        self.assertIn("+39%p", figs[3])

    def test_empty_inputs_return_empty_string(self) -> None:
        self.assertEqual(charts.render_scorecard_svg([]), "")
        self.assertEqual(charts.render_scorecard_svg(None), "")  # type: ignore[arg-type]
        self.assertEqual(charts.render_runway_svg({}), "")
        self.assertEqual(charts.render_runway_svg({"scenarios": []}), "")
        self.assertEqual(charts.render_financials_svg({}), "")
        self.assertEqual(charts.render_financials_svg({"years": ["2024"], "revenue": [None], "operating_income": [None]}), "")
        self.assertEqual(charts.render_funding_sector_svg([], {}), "")

    def test_null_and_garbage_values_do_not_crash(self) -> None:
        fin = {"unit": "억 원", "years": ["2023", "2024"], "revenue": [None, 100], "operating_income": [None, None]}
        self.assertValidSvg(charts.render_financials_svg(fin))
        short = {"years": ["2023", "2024", "2025"], "revenue": [10], "operating_income": []}
        self.assertValidSvg(charts.render_financials_svg(short))
        scores = [{"label": "x", "status": "bogus", "score": "abc"}, {"label": "y", "score": 99}, "junk"]
        self.assertValidSvg(charts.render_scorecard_svg(scores))  # type: ignore[arg-type]
        rw = {"scenarios": [{"name": "far", "min_months": 40, "max_months": 80}, {"name": "x"}, 7]}
        self.assertValidSvg(charts.render_runway_svg(rw))
        self.assertValidSvg(charts.render_funding_sector_svg([{"round": "Seed", "amount_krw_100m": None}], {}))
        self.assertValidSvg(charts.render_funding_sector_svg([], {"label": "역풍", "temperature": "red", "metrics": []}))

    def test_all_negative_financials(self) -> None:
        fin = {"years": ["2024"], "revenue": [0], "operating_income": [-50]}
        self.assertValidSvg(charts.render_financials_svg(fin))

    def test_text_is_escaped(self) -> None:
        svg = charts.render_scorecard_svg([{"label": "A & <B>", "status": "strong", "score": 4, "note": '"q" <i>'}])
        self.assertNotIn("<B>", svg)
        self.assertIn("A &amp; &lt;B&gt;", svg)
        self.assertValidSvg(svg)


class TestMarkdown(unittest.TestCase):
    def render(self, md: str) -> str:
        return export_pdf.render_blocks(md.splitlines())

    def test_headings_blockquote_lists_tables_checkboxes(self) -> None:
        html = self.render(
            "# T\n## H2\n### H3\n#### H4\n\n> quote **bold**\n\n"
            "1. one\n   - nested `code`\n2. two\n\n- a\n- b [link](https://x.y/z)\n\n"
            "- [x] done\n- [ ] todo\n\n| A | B |\n|---|:-:|\n| 1 | `[사실]` |\n")
        for needle in ("<h1>", "<h2>", "<h3>", "<h4>", "<blockquote>", "<strong>bold</strong>", "<ol>",
                       "<ul>", "<code>code</code>", '<a href="https://x.y/z">link</a>', 'class="chk on"',
                       'class="chk"', "<table>", "text-align:center"):
            self.assertIn(needle, html)
        self.assertIn('<span class="pill fact">[사실]</span>', html)

    def test_tag_pills(self) -> None:
        html = export_pdf.render_inline("`[추정]` x `[미확인-면접확인필요]` [S3][E1] `[R2]` `[A1]` `S4`")
        for cls in ("est", "unk", "ref-s", "ref-e", "ref-r", "ref-a"):
            self.assertIn(f'pill {cls}"', html)

    def test_multi_tag_code_span_splits_into_pills(self) -> None:
        html = export_pdf.render_inline("`[S9][S11][S12]`")
        self.assertEqual(html.count('class="pill ref-s"'), 3)
        self.assertNotIn("<code>", html)

    def test_inline_escapes_html(self) -> None:
        html = export_pdf.render_inline("a <script>alert(1)</script> & `<b>`")
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)


class TestExtraction(unittest.TestCase):
    def test_extract_metrics_removes_block(self) -> None:
        metrics, body = export_pdf.extract_metrics(_report_with_metrics())
        self.assertEqual(metrics["company"], METRICS["company"])
        self.assertNotIn("dd-metrics", body)

    def test_invalid_json_falls_back(self) -> None:
        metrics, body = export_pdf.extract_metrics("# T\n\n```dd-metrics\n{not json\n```\n")
        self.assertIsNone(metrics)
        self.assertNotIn("dd-metrics", body)

    def test_fallback_axis_scores_from_sample(self) -> None:
        scores = export_pdf.fallback_axis_scores(SAMPLE_REPORT.read_text(encoding="utf-8"))
        self.assertEqual(len(scores), 5)
        self.assertEqual([s["status"] for s in scores], ["watch", "strong", "strong", "watch", "strong"])
        self.assertTrue(all(s["label"] and s["note"] for s in scores))
        self.assertNotIn("[", scores[0]["note"])

    def test_fallback_without_table_is_empty(self) -> None:
        self.assertEqual(export_pdf.fallback_axis_scores("# only title\n\ntext"), [])


class TestExport(unittest.TestCase):
    def test_html_has_dashboard_between_section_1_and_2(self) -> None:
        html = export_pdf.build_html(_report_with_metrics(), "r.md")
        self.assertIn("Visual Dashboard (Figures)", html)
        self.assertEqual(html.count("<svg"), 4)
        self.assertNotIn("dd-metrics\n", html)
        i1, ids, i2 = (html.index("1. Executive Summary"), html.index("Visual Dashboard (Figures)</h2>"),
                       html.index("2. 축별 핵심 요약"))
        self.assertLess(i1, ids)
        self.assertLess(ids, i2)
        self.assertIn("break-inside: avoid", html)
        self.assertIn("@page { size: A4; margin: 14mm 14mm 16mm 14mm; }", html)
        self.assertIn("&lt;&amp;&gt;", html)  # company name escaped in cover/title

    def test_markdown_without_metrics_uses_fallback(self) -> None:
        html = export_pdf.build_html(_sample_without_metrics(), "r.md")
        self.assertEqual(html.count("<svg"), 1)  # scorecard from Executive Summary table only
        self.assertIn("Visual Dashboard", html)

    def test_sample_report_generates_four_figures(self) -> None:
        html = export_pdf.build_html(SAMPLE_REPORT.read_text(encoding="utf-8"), "r.md")
        self.assertEqual(html.count("<svg"), 4)

    def test_markdown_with_nothing_to_chart(self) -> None:
        html = export_pdf.build_html("# Title\n\n## 1. A\n\ntext\n\n## 2. B\n\nmore\n", "r.md")
        self.assertNotIn("<svg", html)
        self.assertNotIn("Visual Dashboard", html)
        self.assertIn("<h2>1. A</h2>", html)

    def test_partial_metrics_skip_missing_figures(self) -> None:
        partial = {"financials": METRICS["financials"], "runway": {}, "funding_rounds": []}
        html = export_pdf.build_html(_report_with_metrics(partial), "r.md")
        # no axis_scores -> fallback scorecard from the Executive Summary table, plus financials
        self.assertEqual(html.count("<svg"), 2)
        self.assertIn("상태 기반 환산 점수", html)

    def test_cli_html_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "r.md"
            src.write_text(_report_with_metrics(), encoding="utf-8")
            self.assertEqual(export_pdf.main([str(src), "--html-only"]), 0)
            out = src.with_suffix(".html")
            self.assertTrue(out.is_file())
            text = out.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("<!DOCTYPE html>"))
            self.assertEqual(text.count("<svg"), 4)
            custom = Path(tmp) / "sub" / "x.html"
            self.assertEqual(export_pdf.main([str(src), "--html-only", "-o", str(custom)]), 0)
            self.assertTrue(custom.is_file())

    def test_cli_missing_file(self) -> None:
        self.assertEqual(export_pdf.main(["/nonexistent/report.md"]), 1)

    def test_cli_pdf_generation(self) -> None:
        if export_pdf.find_browser() is None:
            self.skipTest("Chrome/Chromium not available")
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "r.md"
            src.write_text(_report_with_metrics(), encoding="utf-8")
            self.assertEqual(export_pdf.main([str(src)]), 0)
            pdf = src.with_suffix(".pdf")
            self.assertTrue(pdf.is_file())
            self.assertEqual(pdf.read_bytes()[:5], b"%PDF-")
            self.assertGreater(pdf.stat().st_size, 10 * 1024)

    def test_cli_pdf_without_browser_saves_html_and_fails(self) -> None:
        original = export_pdf.find_browser
        export_pdf.find_browser = lambda: None  # type: ignore[assignment]
        try:
            with tempfile.TemporaryDirectory() as tmp:
                src = Path(tmp) / "r.md"
                src.write_text(_report_with_metrics(), encoding="utf-8")
                self.assertNotEqual(export_pdf.main([str(src)]), 0)
                self.assertTrue(src.with_suffix(".html").is_file())
        finally:
            export_pdf.find_browser = original  # type: ignore[assignment]


if __name__ == "__main__":
    unittest.main()
