import contextlib
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import preflight_318_native as gate


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.src = self.root / gate.PREFIX
        self.src.mkdir(parents=True)
        self.channel = self.src / "channel.rs"
        self.writer = self.src / "writer.rs"
        self.wire = self.src / "wire.rs"
        self.channel.write_text("mod pixel3592_empty_sample_tests\nmod pixel3589_epoch_energy_tests\nfn idle_reservation(&self) -> (u32, bool)\n")
        self.writer.write_text("250_000_000i64 / frame_interval\n")
        self.wire.write_text("original\n")
        (self.root / "unrelated").write_text("unchanged\n")
        for args in [("init", "-q"), ("add", "."), ("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "fixture")]:
            subprocess.run(["git", "-C", str(self.root), *args], check=True)
        self.pin = gate.git(self.root, "rev-parse", "HEAD").decode().strip()

    def run_stub(self, mode):
        original = subprocess.run
        def run(args, **kw):
            if str(args[1]).endswith("prepare_short_batch_stack.py"):
                self.channel.write_text(self.channel.read_text() + "changed\n")
                methods = gate.CANDIDATES["3611"][2]["wire.rs"]
                self.wire.write_text(self.wire.read_text() + "mod pixel3611_batch_stack_tests\n" +
                    "".join("fn " + m + "()\n" for m in (methods if mode != "missing_test" else methods[:1])))
                if mode == "extra_file":
                    (self.root / "unrelated").write_text("changed\n")
                if mode == "whitespace":
                    self.wire.write_text(self.wire.read_text() + "trailing space \n")
                return None
            return original(args, **kw)
        return patch.object(gate.subprocess, "run", side_effect=run)

    def test_wrong_pin(self):
        with self.assertRaisesRegex(SystemExit, "wrong native pin"):
            gate.apply(self.root, ["3611"])

    def test_missing_base(self):
        self.channel.write_text("missing\n")
        with patch.object(gate, "PIN", self.pin), self.assertRaisesRegex(SystemExit, "missing 314/315 base"):
            gate.apply(self.root, ["3611"])

    def test_conflict(self):
        self.wire.write_text("validated_datagram_batch\n")
        with patch.object(gate, "PIN", self.pin), self.assertRaisesRegex(SystemExit, "3518 conflicts"):
            gate.apply(self.root, ["3611"])

    def test_scope_and_repeat(self):
        with patch.object(gate, "PIN", self.pin), self.run_stub("ok"), contextlib.redirect_stdout(io.StringIO()):
            gate.apply(self.root, ["3611"])
            with self.assertRaisesRegex(SystemExit, "318 already applied"):
                gate.apply(self.root, ["3611"])

    def test_extra_file(self):
        with patch.object(gate, "PIN", self.pin), self.run_stub("extra_file"), self.assertRaisesRegex(SystemExit, "unexpected file scope"):
            gate.apply(self.root, ["3611"])

    def test_missing_test(self):
        with patch.object(gate, "PIN", self.pin), self.run_stub("missing_test"), self.assertRaisesRegex(SystemExit, "missing/duplicate test"):
            gate.apply(self.root, ["3611"])

    def test_whitespace(self):
        with patch.object(gate, "PIN", self.pin), self.run_stub("whitespace"), self.assertRaises(subprocess.CalledProcessError):
            gate.apply(self.root, ["3611"])


if __name__ == "__main__":
    unittest.main()
