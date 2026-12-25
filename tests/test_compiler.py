import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SUB = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(SUB))
FWEAVE = os.path.join(ROOT, "fweave")
FWEAVEC = os.path.join(SUB, "fweavec")
SOURCE = os.path.join(SUB, "src", "compiler.fweave")
EXAMPLES = os.path.join(ROOT, "examples")


def run_cmd(*args, cwd=None, timeout=300):
    return subprocess.run(list(args), capture_output=True, text=True, cwd=cwd or ROOT, timeout=timeout)


class TestCompiler(unittest.TestCase):
    def test_version(self):
        p = run_cmd(FWEAVEC, "--version")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("fweavec", p.stdout)

    def test_compile_examples_matches_reference_ir(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("hello", "fizzbuzz", "wordcount", "receipt"):
                src = os.path.join(EXAMPLES, name + ".fweave")
                out = os.path.join(d, name + ".kwbc")
                p = run_cmd(FWEAVEC, "compile", src, "-o", out)
                self.assertEqual(p.returncode, 0, p.stderr)
                ref = run_cmd(FWEAVE, "ir", src)
                self.assertEqual(ref.returncode, 0, ref.stderr)
                self.assertEqual(open(out, encoding="utf-8").read(), ref.stdout)

    def test_default_output_name_and_check(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "p.fweave")
            with open(src, "w") as f:
                f.write('fn main(args) = print("hi")\n')
            p = run_cmd(FWEAVEC, "compile", src)
            self.assertEqual(p.returncode, 0, p.stderr)
            out = os.path.join(d, "p.kwbc")
            self.assertTrue(os.path.exists(out))
            p = run_cmd(FWEAVEC, "check", src)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("ok:", p.stdout)
            p = run_cmd(FWEAVE, "run", out)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(p.stdout, "hi\n")

    def test_compiled_wordcount_runs(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "wc.kwbc")
            p = run_cmd(FWEAVEC, "compile", os.path.join(EXAMPLES, "wordcount.fweave"), "-o", out)
            self.assertEqual(p.returncode, 0, p.stderr)
            p = run_cmd(FWEAVE, "run", out, os.path.join(EXAMPLES, "data", "words.txt"))
            self.assertEqual(p.returncode, 0, p.stderr)
            with open(os.path.join(EXAMPLES, "expected", "wordcount.txt")) as f:
                self.assertEqual(p.stdout, f.read())

    def test_forbidden_word_has_position_and_hint(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "bad.fweave")
            with open(src, "w") as f:
                f.write("fn main(args) =\n  if true then 1 else 2\n")
            p = run_cmd(FWEAVEC, "check", src)
            self.assertEqual(p.returncode, 1)
            self.assertIn("bad.fweave:2:3: syntax error:", p.stderr)
            self.assertIn("branching is forbidden", p.stderr)
            self.assertIn("select(", p.stderr)

    def test_loop_word_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "loop.fweave")
            with open(src, "w") as f:
                f.write("fn main(args) = while true\n")
            p = run_cmd(FWEAVEC, "compile", src)
            self.assertEqual(p.returncode, 1)
            self.assertIn("loops are forbidden", p.stderr)
            self.assertFalse(os.path.exists(os.path.join(d, "loop.kwbc")))

    def test_lex_error_position(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "lex.fweave")
            with open(src, "w") as f:
                f.write('fn main(args) = print("oops)\n')
            p = run_cmd(FWEAVEC, "check", src)
            self.assertEqual(p.returncode, 1)
            self.assertIn("lex error", p.stderr)
            self.assertIn(":1:", p.stderr)

    def test_syntax_error_position(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "syn.fweave")
            with open(src, "w") as f:
                f.write("fn main(args) = [1, 2\n")
            p = run_cmd(FWEAVEC, "check", src)
            self.assertEqual(p.returncode, 1)
            self.assertIn("syntax error", p.stderr)
            self.assertIn(":2:", p.stderr)

    def test_compiled_ir_is_statically_checked_at_load(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "rec.fweave")
            out = os.path.join(d, "rec.kwbc")
            with open(src, "w") as f:
                f.write("fn f(x) = f(x)\nfn main(args) = f(1)\n")
            p = run_cmd(FWEAVEC, "compile", src, "-o", out)
            self.assertEqual(p.returncode, 0, p.stderr)
            p = run_cmd(FWEAVE, "run", out)
            self.assertEqual(p.returncode, 1)
            self.assertIn("recursive reference", p.stderr)

    def test_bad_usage(self):
        p = run_cmd(FWEAVEC)
        self.assertEqual(p.returncode, 2)
        self.assertIn("usage:", p.stderr)
        p = run_cmd(FWEAVEC, "check", "/no/such/file.fweave")
        self.assertEqual(p.returncode, 1)
        self.assertIn("error:", p.stderr)

    def test_self_hosting_fixed_point(self):
        if os.environ.get("FWEAVE_SKIP_SLOW"):
            self.skipTest("FWEAVE_SKIP_SLOW set")
        with tempfile.TemporaryDirectory() as d:
            c1 = os.path.join(d, "compiler1.kwbc")
            c2 = os.path.join(d, "compiler2.kwbc")
            p = run_cmd(FWEAVEC, "compile", SOURCE, "-o", c1, timeout=240)
            self.assertEqual(p.returncode, 0, p.stderr)
            p = run_cmd(FWEAVE, "run", "--max-steps", "2000000000", c1, "compile", SOURCE, "-o", c2, timeout=240)
            self.assertEqual(p.returncode, 0, p.stderr)
            with open(c1, "rb") as f1, open(c2, "rb") as f2:
                b1, b2 = f1.read(), f2.read()
            self.assertEqual(b1, b2)
            p = run_cmd(FWEAVE, "run", c2, "--version")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("fweavec", p.stdout)


if __name__ == "__main__":
    unittest.main()
