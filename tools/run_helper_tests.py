"""Run the independent local helper fixtures in two processes, without changing CI.

Run python -B tools/run_helper_tests.py from the package root. Use the normal
unittest discovery command for serial timing, debugging and release checks.
"""
from concurrent.futures import ProcessPoolExecutor
from io import StringIO
from pathlib import Path
import sys
import unittest


def cases(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from cases(test)
        else:
            yield test


def run_half(directory, offset):
    loader = unittest.TestLoader()
    tests = list(cases(loader.discover(str(directory), pattern="test_*.py")))
    if loader.errors:
        raise RuntimeError("\n".join(loader.errors))
    names = [test.id() for test in tests]
    selected = tests[offset::2]
    output = StringIO()
    result = unittest.TextTestRunner(stream=output, verbosity=2).run(
        unittest.TestSuite(selected)
    )
    return names, result.testsRun, len(result.skipped), result.wasSuccessful(), output.getvalue()


def run(directory):
    with ProcessPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run_half, [directory, directory], [0, 1]))
    for *_, output in results:
        sys.stderr.write(output)
    names = results[0][0]
    if not names or names != results[1][0] or len(names) != len(set(names)):
        sys.stderr.write("Empty, duplicate or inconsistent helper test discovery.\n")
        return 1
    for offset, (_, count, _, success, _) in enumerate(results):
        if not success or count != len(names[offset::2]):
            sys.stderr.write("Failed or incomplete helper test run.\n")
            return 1
    skipped = sum(result[2] for result in results)
    print(f"Helper tests: {len(names) - skipped} passed, {skipped} skipped.")
    return 0


if __name__ == "__main__":
    scripts = Path(__file__).resolve().parents[1] / "skills" / "orchestrate-execution" / "scripts"
    raise SystemExit(run(scripts))
