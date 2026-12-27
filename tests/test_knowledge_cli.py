"""Unit tests for pixelai knowledge CLI."""

import ast
from pathlib import Path
import re
import unittest

from pixelai import knowledge_cli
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

    def test_no_topic_hides_another(self) -> None:
        tree = ast.parse(Path(knowledge_cli.__file__).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                keys = [key.value for key in node.keys if isinstance(key, ast.Constant)]
                self.assertEqual(len(keys), len(set(keys)), "two entries with one name: the first can never be read")

    def test_guides_come_from_docs(self) -> None:
        for name in ("materials", "color-and-light", "criterion", "terrain"):
            self.assertNotIn("missing from this installation", get_topic(name)["body"])
        self.assertIn("Decide in this order", get_topic("color-and-light")["body"])
        self.assertIn("prism", get_topic("materials")["body"])
        self.assertEqual(get_topic("sunset")["topic"], "color-and-light")

    def test_commands_named_in_help_exist(self) -> None:
        source = Path(knowledge_cli.__file__).with_name("cli.py").read_text(encoding="utf-8")
        self.assertLessEqual(set(re.findall(r"pixelai knowledge ([a-z]+)", source)), {"list", "get", "search"})


if __name__ == "__main__":
    unittest.main()
