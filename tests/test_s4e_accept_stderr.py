"""Packet s4e-accept-check, the line's own write: where stderr is closed, absent or a pipe with
no reader, the allocation's line is dropped in silence. `accept` and `accept --preview` give the
exit code, the stdout and the files of a copy of the checkout with no `requirements/` folder,
where no line of the allocation is printed, and `accept --preview` exits 0.

The runs with stderr closed or a pipe with no reader are child processes in a temp home, inside
a git checkout the test makes under its temp folder, with the user's git configuration switched
off; the runs with a made stream whose write raises run in this process, in the same checkout.
"""

import io
import os
import shutil
import subprocess
from unittest import mock

from tests.test_s2_intake import LAUNCHER
from tests.test_s4e_accept_check import REWORD_2, Accepting


class Refusing:
    """A made stderr whose every write of text raises `exc`."""

    def __init__(self, exc):
        self.exc = exc

    def write(self, text):
        if text:
            raise self.exc
        return 0

    def flush(self):
        pass


class TheLinesOwnWrite(Accepting):
    def twin(self):
        """A copy of the checkout with no requirements folder: its path."""
        self.twins += 1
        twin = os.path.join(self.tmp, "twin-%d" % self.twins)
        shutil.copytree(self.repo, twin, symlinks=True, ignore=lambda folder, names: [
            "requirements"] if folder == self.repo else [])
        return twin

    def closed(self, argv, top):
        """`accept argv` in `top`, its descriptor 2 closed before it starts: exit and stdout."""
        p = subprocess.run(["/bin/sh", "-c", 'exec "$0" "$@" 2>&-', LAUNCHER, "accept"] + argv,
                           cwd=top, env=self.env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, timeout=60)
        return p.returncode, p.stdout

    def broken(self, argv, top):
        """`accept argv` in `top`, its stderr a pipe whose read end is closed: exit and stdout."""
        r, w = os.pipe()
        os.close(r)
        try:
            p = subprocess.run([LAUNCHER, "accept"] + argv, cwd=top, env=self.env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=w,
                               timeout=60)
        finally:
            os.close(w)
        return p.returncode, p.stdout

    def made(self, exc):
        """A run in this process with a made stderr whose write raises `exc`."""
        def run(argv, top):
            from spec import store
            out = io.StringIO()
            with mock.patch.dict(os.environ, self.env, clear=True):
                code = store.main("accept", argv + ["--repo", top], out, Refusing(exc),
                                  env=dict(self.env))
            return code, out.getvalue().encode("utf-8")
        return run

    def both(self, run, argv):
        """`run(argv, top)` in the checkout and in a twin with no requirements folder: the two
        results and the files the two leave are equal; the result."""
        twin = self.twin()
        mine = run(argv, self.repo)
        self.assertEqual(mine, run(argv, twin))
        self.assertEqual(self.files(self.repo), self.files(twin))
        return mine

    def preview_then_accept(self, run, number):
        """`accept number --preview`, which exits 0 and writes nothing, then `accept number`:
        its exit code."""
        before = self.files(self.repo)
        code, out = self.both(run, [number, "--preview"])
        self.assertEqual(code, 0, out)
        self.assertTrue(out)
        self.assertEqual(self.files(self.repo), before)
        code, out = self.both(run, [number, "--source", "the product side"])
        self.assertIn(b"Recorded: spec record %s." % number.encode("ascii"), out)
        return code

    def test_stderr_closed_before_the_run_starts(self):
        self.allocated()
        self.preview_then_accept(self.closed, self.record(REWORD_2))

    def test_stderr_a_pipe_whose_read_end_is_closed(self):
        self.allocated()
        self.preview_then_accept(self.broken, self.record(REWORD_2))

    def test_a_made_stream_whose_write_raises(self):
        self.allocated()
        for n, exc in enumerate((BrokenPipeError(32, "Broken pipe"),
                                 ValueError("I/O operation on closed file."),
                                 AttributeError("'NoneType' object has no attribute 'write'")),
                                2):
            with self.subTest(exc=exc.__class__.__name__):
                # a code span, so that no warning is written to the stream before the line
                number = self.record("- %d.1 The desk MUST keep `loan_%d`.\n" % (n, n))
                self.assertEqual(number, str(n))
                self.assertEqual(self.preview_then_accept(self.made(exc), number), 0)

    def test_an_interrupt_or_an_exit_in_the_write_still_passes(self):
        self.allocated()
        two = self.record(REWORD_2)
        for exc in (KeyboardInterrupt(), SystemExit(3)):
            with self.subTest(exc=exc.__class__.__name__):
                with self.assertRaises(exc.__class__):
                    self.made(exc)([two, "--preview"], self.repo)
