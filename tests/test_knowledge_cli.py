"""Unit tests for pixelai knowledge CLI."""

import unittest

from pixelai.cli import main
from pixelai.knowledge_cli import get_topic, list_topics, search_topics


class TestKnowledgeCLI(unittest.TestCase):
    def test_list_and_filter(self) -> None:
        all_topics = list_topics()
        self.assertGreaterEqual(len(all_topics), 8)
        qa_topics = list_topics(category="qa")
        self.assertTrue(any(t["topic"] == "generated-tells" for t in qa_topics))

    def test_get_by_name_and_tag(self) -> None:
        t = get_topic("proportions")
        self.assertEqual(t["topic"], "proportions")
        self.assertIn("16x16", t["body"])

        by_tag = get_topic("mixels")
        self.assertEqual(by_tag["topic"], "generated-tells")

    def test_search_and_cli(self) -> None:
        matches = search_topics("dither")
        self.assertTrue(any(m["topic"] == "shading" for m in matches))
        self.assertEqual(main(["knowledge", "list", "--json"]), 0)
        self.assertEqual(main(["knowledge", "get", "core"]), 0)
        self.assertEqual(main(["knowledge", "search", "walk", "--json"]), 0)


if __name__ == "__main__":
    unittest.main()
