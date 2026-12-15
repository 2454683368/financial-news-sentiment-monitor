from html.parser import HTMLParser
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_pipeline_view import label_chart, load_snapshot, market_snapshot, render, sparkline  # noqa: E402
from build_report import build_html  # noqa: E402


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.hrefs, self.scripts, self.image_alts = [], [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "a":
            self.hrefs.append(a["href"])
        if tag == "script":
            self.scripts.append(a)
        if tag == "img":
            self.image_alts.append(a.get("alt"))


class PipelineViewTests(unittest.TestCase):
    def test_archived_snapshot(self):
        s = load_snapshot(ROOT, "2026-12-15")
        self.assertEqual((s["n_raw"], s["n_clean"], s["n_scored"], s["drops"], s["difference"]), (80, 79, 79, 1, 0))
        self.assertEqual(dict(s["sources"]), {"sina_finance": 80})
        self.assertEqual(dict(s["labels"]), {"positive": 44, "neutral": 12, "negative": 23})
        self.assertEqual(s["markets"][0][:2], ("2026-12-14", "2026-12-11"))
        self.assertAlmostEqual(s["markets"][1][2], .10, places=2)
        self.assertEqual(len(s["history"]), 72)

    def test_full_html_structure_and_data(self):
        s = load_snapshot(ROOT, "2026-12-15")
        s["latest_history"] = s["day"]  # Exercise the current-chart layout even after future runs.
        html = render(ROOT, s)
        page = Page()
        page.feed(html)
        for key in ("ingest","clean","score","market","archive","charts","report","publish"):
            self.assertEqual(page.ids.count(key), 1)
            self.assertIn("#" + key, page.hrefs)
        self.assertEqual(page.scripts, [{"defer":None, "src":"./assets/pipeline.js?v=4"}])
        self.assertEqual(len(page.image_alts), 4)
        self.assertTrue(all(page.image_alts))
        self.assertIn("2026-12-14 对比 2026-12-11", html)
        self.assertIn("./daily.html", page.hrefs)

    def test_visuals_use_archived_values(self):
        s = load_snapshot(ROOT, "2026-12-15")
        html = render(ROOT,s)
        for term in ("保留率 98.8%", "55.7%", "15.2%", "29.1%", "最近 14 个有效快照", "+0.0579", "新闻情绪日均分"):
            self.assertIn(term, html)
        self.assertIn("2026-12-14 对比 2026-12-11", html)
        self.assertEqual(html.count('class="market-tile"'), 2)

    def test_example_scores_and_source_deep_links(self):
        s = load_snapshot(ROOT, "2026-12-15")
        html = render(ROOT, s)
        self.assertIn("模型贡献", html)
        self.assertIn("规则贡献", html)
        self.assertIn("核对这条打分", html)
        self.assertIn("核对原标题记录", html)
        self.assertIn("sentiment_2026-12-15.json#L", html)
        self.assertIn("news_2026-12-15.json#L", html)

    def test_visual_gaps_and_missing_data(self):
        history = {
            "2026-12-10":{"sentiment_index":0},
            "2026-12-11":{"sentiment_index": .03},
            "2026-12-14":{"sentiment_index": .04,"backfill_source":"rss"},
            "2026-12-15":{"sentiment_index": .01},
            "2026-12-16":{"sentiment_index": float("nan")},
        }
        svg = sparkline(history)
        self.assertEqual(svg.count("<polyline"), 2)
        self.assertEqual(svg.count("<circle"), 4)
        self.assertIn("回填", svg)
        self.assertNotIn("2026-12-16", svg)
        self.assertIn("暂无", sparkline({}))
        self.assertIn("无有效", label_chart({k:0 for k in ("positive","neutral","negative")}))
        single = sparkline({"2026-12-10":{"sentiment_index": -.12}})
        self.assertEqual(single.count("<circle"), 1)
        self.assertNotIn("<polyline", single)

    def test_market_missing_future_and_unsorted(self):
        r = lambda day, value: {"date": day, "close": value}
        rows = [r("2026-12-14", 110), r("2026-12-16", 99), r("2026-12-12", 100), r("2026-12-13", 0)]
        d, p, change = market_snapshot(rows, "2026-12-15")
        self.assertEqual((d,p), ("2026-12-14","2026-12-12"))
        self.assertAlmostEqual(change, 10)
        self.assertEqual(market_snapshot(rows, "2026-12-12"), ("2026-12-12", None, None))
        self.assertEqual(market_snapshot(rows, "2026-12-10"), (None, None, None))

    def test_escaped_news_and_older_chart_guard(self):
        s = load_snapshot(ROOT, "2026-12-15")
        s["example"]["title"] = "<script>unsafe</script>"
        s["clean"]["dropped_examples"][0]["title"] = "<x&y>"
        self.assertIn("&lt;script&gt;unsafe&lt;/script&gt;", render(ROOT, s))
        self.assertIn("&lt;x&amp;y&gt;", render(ROOT, s))
        self.assertNotIn("<script>", render(ROOT, s))
        older = render(ROOT, load_snapshot(ROOT, "2026-12-14"))
        self.assertNotIn('src="./assets/label_distribution.png"', older)

    def test_bilingual_report_does_not_call_stale_return_same_day(self):
        html = build_html("2026-12-15", .0579, "中性偏平衡", 79, 1, [], [], [], [],
                          "摘要", "Summary", "+0.21% (2026-12-14; prev. 2026-12-11)",
                          "+0.10% (2026-12-14; prev. 2026-12-11)", "中文", "English")
        self.assertIn("2026-12-14; prev. 2026-12-11", html)
        self.assertIn("Pipeline walkthrough", html)
        self.assertIn("html:not(.lang-ready)", html)
        self.assertNotIn("HS300 daily return", html)


if __name__ == "__main__":
    unittest.main()
