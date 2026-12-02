import os
import unittest
from datetime import datetime, timedelta, timezone

from tech_digest.analyze import parse_analysis
from tech_digest.dingtalk import load_target
from tech_digest.pdf_report import find_font, render
from tech_digest.rank import Item, select, topic_match
from tech_digest.sources import parse_anthropic


def item(title, source, hours_ago, heat, url=None):
    return Item(
        title=title,
        url=url or f"https://example.com/{source}/{title}",
        source=source,
        published=datetime(2026, 12, 2, 0, 30, tzinfo=timezone.utc) - timedelta(hours=hours_ago),
        heat=heat,
        heat_label=str(heat),
    )


class RankTests(unittest.TestCase):
    def test_topic_filter_keeps_models_and_chips(self):
        self.assertFalse(topic_match("Warren Buffett has died"))
        self.assertTrue(topic_match("NVIDIA releases an open model for coding agents"))
        self.assertTrue(topic_match("黄仁勋缺席 GTC，英伟达更新开源模型"))

    def test_fresh_items_fill_the_three_slots(self):
        now = datetime(2026, 12, 2, 0, 30, tzinfo=timezone.utc)
        chosen = select(
            [
                item("fresh low", "hn", 2, 10),
                item("fresh mid", "hn", 3, 40),
                item("fresh high", "hn", 4, 80),
                item("old giant", "hn", 50, 900),
            ],
            now,
        )
        self.assertEqual([entry.title for entry in chosen], ["fresh high", "fresh mid", "fresh low"])

    def test_older_item_fills_an_empty_slot(self):
        now = datetime(2026, 12, 2, 0, 30, tzinfo=timezone.utc)
        chosen = select(
            [item("fresh", "hn", 2, 20), item("yesterday", "hf", 50, 300)],
            now,
            limit=3,
        )
        self.assertEqual([entry.title for entry in chosen], ["fresh", "yesterday"])

    def test_duplicate_url_keeps_the_hotter_copy(self):
        now = datetime(2026, 12, 2, 0, 30, tzinfo=timezone.utc)
        chosen = select(
            [
                item("same", "rss", 2, 70, url="https://example.com/post?utm_source=rss"),
                item("same", "hn", 2, 180, url="https://example.com/post"),
            ],
            now,
        )
        self.assertEqual(len(chosen), 1)
        self.assertEqual(chosen[0].heat, 180)


class ParseTests(unittest.TestCase):
    def test_anthropic_escaped_json(self):
        page = (
            r'{\"title\":\"Claude prices a new plan\",\"slug\":{\"current\":\"new-plan\"},'
            r'\"articleType\":\"news\",\"publishedOn\":\"2026-12-01\"}'
        )
        now = datetime(2026, 12, 2, 0, 30, tzinfo=timezone.utc)
        found = parse_anthropic(page, now)
        self.assertEqual(found[0].title, "Claude prices a new plan")
        self.assertEqual(found[0].url, "https://www.anthropic.com/news/new-plan")

    def test_analysis_json_inside_a_fence(self):
        parsed = parse_analysis('```json\n{"what":"发布了","why":"便宜","use":"看文档","gap":""}\n```')
        self.assertEqual(parsed["what"], "发布了")
        self.assertEqual(parsed["gap"], "")


class DeliveryTests(unittest.TestCase):
    def test_dingtalk_config_names_the_missing_fields(self):
        old = {key: os.environ.get(key) for key in ("DINGTALK_APP_KEY", "DINGTALK_APP_SECRET", "DINGTALK_ROBOT_CODE", "DINGTALK_USER_IDS")}
        try:
            os.environ["DINGTALK_APP_KEY"] = "key"
            os.environ["DINGTALK_APP_SECRET"] = ""
            os.environ["DINGTALK_ROBOT_CODE"] = ""
            os.environ["DINGTALK_USER_IDS"] = ""
            with self.assertRaises(RuntimeError) as caught:
                load_target()
            self.assertIn("DINGTALK_APP_SECRET", str(caught.exception))
        finally:
            for key, value in old.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_pdf_renders_chinese(self):
        if find_font() is None:
            self.skipTest("CJK font is not installed")
        path = "output/digest/test-brief.pdf"
        os.makedirs("output/digest", exist_ok=True)
        sample = item("千问更新开源模型", "量子位", 2, 70, url="https://www.qbitai.com/2026/12/1.html")
        sample.analysis = {"what": "发布了编程模型。", "why": "开源权重大了。", "use": "看模型卡。", "gap": ""}
        now = datetime(2026, 12, 2, 8, 30, tzinfo=timezone.utc)
        render(path, [sample], ["量子位：1 条"], now)
        from pypdf import PdfReader

        text = PdfReader(path).pages[0].extract_text()
        self.assertIn("科技与人工智能日报", text)
        self.assertIn("发布了编程模型。", text)


if __name__ == "__main__":
    unittest.main()
