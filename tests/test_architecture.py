"""Run the architecture CLI against disposable copies, never the original history."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.architecture import __main__ as cli
from monitor import Monitor


class ArchitectureTests(unittest.TestCase):
    def setUp(self):
        self.workspace = Path(self.enterContext(TemporaryDirectory()))
        sample = Path(__file__).resolve().parents[1] / "examples/architecture/sample"
        self.first, self.second = self.workspace / "方案一", self.workspace / "方案二"
        for project in (self.first, self.second):
            project.mkdir()
            shutil.copyfile(sample / "watch.json", project / "watch.json")
            shutil.copytree(sample / "inbox", project / "inbox")

    def run_once(self, project):
        out = io.StringIO()
        with patch.object(sys, "argv", ["architecture", str(project)]), redirect_stdout(out):
            code = cli.main()
        return code, out.getvalue()

    def test_baselines_changes_and_isolated_history(self):
        for project in (self.first, self.second):
            code, output = self.run_once(project)
            self.assertEqual(code, 0)
            for text in ["出入动线", "空间布局", "立面与遮阳", "庭院馆", "河岸馆"]:
                self.assertIn(text, output)
            self.assertEqual(Monitor(project).state()["events"], [])
        source = self.first / "inbox/courtyard.md"
        source.write_text(source.read_text("utf-8").replace("1.2 米", "1.8 米"), encoding="utf-8")
        for _ in range(2):
            code, output = self.run_once(self.first)
            self.assertEqual(code, 0)
            self.assertIn("1.8 米", output)
            event, = Monitor(self.first).state()["events"]
            self.assertEqual(event["dimension"], "立面与遮阳")
            self.assertIn("1.2 米", event["removed"])
        self.assertEqual(Monitor(self.second).state()["events"], [])

    def test_missing_source_keeps_last_success(self):
        self.run_once(self.first)
        (self.first / "inbox/courtyard.md").write_text("", encoding="utf-8")
        code, output = self.run_once(self.first)
        self.assertEqual(code, 1)
        self.assertIn("读取失败", output)
        self.assertIn("1.2 米", output)
        self.assertEqual(Monitor(self.first).state()["events"], [])
