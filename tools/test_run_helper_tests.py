"""Exercise the local test runner against disposable, independent fixtures."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class RunnerTests(unittest.TestCase):
    def run_fixture(self, methods):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            scripts = root / "skills/orchestrate-execution/scripts"
            scripts.mkdir(parents=True)
            helper = Path(__file__).with_name("run_helper_tests.py")
            (root / "tools").mkdir()
            (root / "tools" / helper.name).write_bytes(helper.read_bytes())
            (scripts / "test_sample.py").write_text(
                "import unittest\nclass Sample(unittest.TestCase):\n    pass\n" + methods,
                encoding="utf-8",
            )
            return subprocess.run(
                [sys.executable, "-B", "tools/" + helper.name], cwd=root,
                text=True, capture_output=True, timeout=30,
            )

    def test_partial_runs_never_turn_green(self):
        for methods, expected in (
            ("", "Empty"),
            ("    def test_one(self): pass\n"
             "def load_tests(loader, tests, pattern):\n"
             "    return unittest.TestSuite([tests, tests])\n", "duplicate"),
            ("    bad syntax\n", "SyntaxError"),
            ("    def test_a(self): self.fail('first')\n    def test_b(self): pass\n", "first"),
            ("    def test_a(self): pass\n    def test_b(self): self.fail('second')\n", "second"),
        ):
            with self.subTest(expected=expected):
                result = self.run_fixture(methods)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected, result.stderr)
                self.assertNotIn("Helper tests:", result.stdout)

    def test_no_test_lost_or_repeated_across_halves(self):
        result = self.run_fixture(
            "    def test_a(self): pass\n    def test_b(self): self.skipTest('fixture')\n"
            "    def test_c(self): pass\n"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("2 passed, 1 skipped", result.stdout)
        for name in ("test_a", "test_b", "test_c"):
            self.assertEqual(result.stderr.count(name + " ("), 1)
