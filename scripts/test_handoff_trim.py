import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import handoff_trim as ht


def make(sections):
    return "# Title\n\nintro line\n" + "".join(f"## {h}\n{body}\n" for h, body in sections)


class SplitTest(unittest.TestCase):
    def test_keeps_tail_within_budget(self):
        text = make([(f"s{i}", "x" * 100) for i in range(10)])
        head, old, keep = ht.split(text, budget=350, marker_re=ht.MARKER_RE)
        self.assertTrue(head.startswith("# Title"))
        self.assertIn("## s9", keep)
        self.assertNotIn("## s9", old)
        self.assertIn("## s0", old)
        self.assertEqual(head + old + keep, text)

    def test_always_keeps_last_summary_even_over_budget(self):
        text = make([("a", "x" * 100), ("НОЧНОЙ СБРОС 01→02.12", "y" * 1000), ("b", "z" * 50)])
        head, old, keep = ht.split(text, budget=100, marker_re=ht.MARKER_RE)
        self.assertIn("НОЧНОЙ СБРОС", keep)
        self.assertIn("## a", old)

    def test_small_file_untouched(self):
        text = make([("a", "x")])
        head, old, keep = ht.split(text, budget=10_000, marker_re=ht.MARKER_RE)
        self.assertEqual(old, "")


class TrimFileTest(unittest.TestCase):
    def test_archives_and_rewrites(self):
        with tempfile.TemporaryDirectory() as d:
            core = os.path.join(d, "core")
            os.makedirs(core)
            p = os.path.join(core, "handoff.md")
            text = make([(f"s{i}", "x" * 100) for i in range(10)])
            open(p, "w").write(text)
            moved = ht.trim_file(p, budget=350, month="2026-12")
            self.assertGreater(moved, 0)
            arch = os.path.join(core, "archive", "handoff_2026-12.md")
            new = open(p).read()
            archived = open(arch).read()
            self.assertIn("## s0", archived)
            self.assertNotIn("## s0", new)
            self.assertIn("## s9", new)
            self.assertIn("core/archive/", new)
            # second run: nothing more to move, pointer not duplicated
            ht.trim_file(p, budget=10_000, month="2026-12")
            self.assertEqual(open(p).read().count(ht.POINTER_TAG), 1)

    def test_appends_to_existing_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "handoff.md")
            os.makedirs(os.path.join(d, "archive"))
            arch = os.path.join(d, "archive", "handoff_2026-12.md")
            open(arch, "w").write("OLD\n")
            open(p, "w").write(make([(f"s{i}", "x" * 100) for i in range(10)]))
            ht.trim_file(p, budget=350, month="2026-12")
            self.assertTrue(open(arch).read().startswith("OLD\n"))


if __name__ == "__main__":
    unittest.main()
