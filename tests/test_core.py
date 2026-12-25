import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from note_search.core import search, tokenize

class SearchTests(unittest.TestCase):
    def test_unicode_and_case(self):
        self.assertEqual(tokenize("CAFÉ python_3"), ["café", "python", "3"])

    def test_ranking_and_title(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.md").write_text("# Python\nPython", encoding="utf-8")
            (root / "b.md").write_text("# Other\nPython and many other words", encoding="utf-8")
            rows = search(root, "PYTHON", 1)
            self.assertEqual(rows[0]["path"], "a.md")
            self.assertEqual(rows[0]["title"], "Python")

    def test_empty_and_unmatched_queries(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(search(Path(tmp), "!!!"), [])
            self.assertEqual(search(Path(tmp), "missing"), [])

    def test_excerpts_show_the_first_matching_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            padding = "word " * 60
            for text, expected, left, right in [
                ("PYTHON " + padding, "PYTHON", False, True),
                ("pythonic " + padding + "foo_Café " + padding + "Python", "foo_Café", True, True),
                (padding + "Straße", "Straße", True, False),
            ]:
                with self.subTest(expected=expected):
                    (root / "note.md").write_text(text, encoding="utf-8")
                    excerpt = search(root, "python STRASSE café")[0]["excerpt"]
                    self.assertIn(expected, excerpt)
                    self.assertLessEqual(len(excerpt), 160)
                    self.assertEqual(excerpt.startswith("…"), left)
                    self.assertEqual(excerpt.endswith("…"), right)

    def test_casefold_expansion_does_not_shift_excerpt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            text = "ß " * 200 + "İstanbul " + "after " * 50
            (root / "note.md").write_text(text, encoding="utf-8")
            self.assertIn("İstanbul", search(root, "stanbul")[0]["excerpt"])

    def test_excerpt_collapses_whitespace_and_keeps_long_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "note.md"
            path.write_text("# Header\n" + " \t\n" * 200 + "Hello", encoding="utf-8")
            self.assertEqual(search(root, "hello")[0], {
                "path": "note.md", "title": "Header", "score": 0.5, "excerpt": "# Header Hello",
            })
            token = "X" * 150
            path.write_text("before " * 40 + token + " after" * 40, encoding="utf-8")
            excerpt = search(root, token)[0]["excerpt"]
            self.assertIn(token, excerpt)
            self.assertLessEqual(len(excerpt), 160)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            search(Path("missing-directory"), "query")
        with self.assertRaises(ValueError):
            search(Path("."), "query", 0)

    def test_symlink_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.md").write_text("python", encoding="utf-8")
            (root / "alias.md").symlink_to(root / "a.md")
            self.assertEqual(len(search(root, "python")), 1)

    def test_cli(self):
        result = subprocess.run([sys.executable, "-m", "note_search", "examples/notes", "python"],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout))
