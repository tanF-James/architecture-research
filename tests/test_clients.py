"""Validate client configs and both permission modes without an account or a live library."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from studio import bridge, connect


ROOT = Path(__file__).resolve().parents[1]


class ClientConfigs(unittest.TestCase):
    def test_checked_in_claude_project_is_portable_and_read_only(self):
        config = json.loads((ROOT / ".mcp.json").read_text("utf8"))
        spec = config["mcpServers"]["case-atlas"]
        self.assertEqual(spec["type"], "stdio")
        self.assertEqual(spec["command"], "python")
        self.assertEqual(spec["args"], ["-X", "utf8", "-B", "studio/bridge.py", "--port", "8786"])
        self.assertTrue((ROOT / spec["args"][3]).is_file())
        skill = ROOT / ".claude/skills/atlas-research/SKILL.md"
        self.assertIn("../../../.agents/skills/atlas-research/SKILL.md", skill.read_text("utf8"))
        self.assertTrue((ROOT / ".agents/skills/atlas-research/SKILL.md").is_file())

    def test_configs_with_spaces_and_unicode_share_one_command(self):
        spec = dict(command=r"C:\建筑 研究\python.exe", args=[r"D:\资料 库\bridge.py", "--port", "8788"])
        files = connect.configs(spec)
        entry = json.loads(files["claude.json"])["mcpServers"]["case-atlas"]
        self.assertEqual(entry, dict(type="stdio", **spec))
        lines = files["deepseek.patch.yml"].splitlines()
        self.assertEqual(lines[:3], ["- insert:", "    - id: mcp-case-atlas",
                                    "      name: '@deepseek-ai/dsh-mcp-client'"])
        fields = (line.strip().split(": ", 1) for line in lines[4:])
        self.assertEqual({k: json.loads(v) for k, v in fields},
                         dict(transport="stdio", serverName="case-atlas", **spec))

    def test_deepseek_account_is_an_explicit_separate_headless_patch(self):
        for save in (False, True):
            spec = connect.server(8786, save)
            normal = connect.configs(spec)
            self.assertNotIn("deepseek-account.patch.yml", normal)
            account = connect.configs(spec, deepseek_account=True)
            self.assertEqual(set(account), {"deepseek.patch.yml", "deepseek-account.patch.yml"})
            self.assertEqual(normal["deepseek.patch.yml"], account["deepseek.patch.yml"])
            self.assertEqual("--allow-save" in account["deepseek.patch.yml"], save)
            self.assertEqual(account["deepseek-account.patch.yml"].splitlines(), [
                "- id: credentials", "  disabled: false", "- id: authorization", "  disabled: false",
                "- id: deepseek-account", "  disabled: false", "- id: agent-default-model",
                "  config:", "    provider: deepseek-account", "    model: deepseek-v4-pro",
            ])

    def test_multi_topic_lookup_rejects_unscoped_or_old_replies(self):
        args = {"topics": ["a", "b"], "query": "前庭"}
        with patch.object(bridge, "send", side_effect=ValueError("请先选择课题")) as send:
            with self.assertRaisesRegex(ValueError, "逐个"):
                bridge.invoke(8786, False, "atlas_lookup", args)
            self.assertEqual(send.call_count, 1)
        for ids in ([], ["a"], ["b", "a"], ["a", "b", "c"]):
            reply = {"results": [{"topic": key} for key in ids]}
            with patch.object(bridge, "send", return_value=reply) as send:
                with self.assertRaisesRegex(ValueError, "范围"):
                    bridge.invoke(8786, False, "atlas_lookup", args)
                self.assertEqual(send.call_count, 1)

    def test_batch_cli_uses_exact_scope_and_keeps_old_limit(self):
        for opts, payload in [
            (["--topics", "a", "b"], {"action": "lookupTopics", "topics": ["a", "b"], "query": "前庭"}),
            (["--topic", "a"], {"action": "lookup", "topic": "a", "limit": 5, "query": "前庭"}),
        ]:
            reply = {"results": [{"topic": key} for key in payload.get("topics", ["a"])]}
            with patch("sys.argv", ["studio.bridge", "--port", "8786", "--lookup", "前庭", *opts]), \
                    patch.object(bridge, "send", return_value=reply) as send, patch("sys.stdout"):
                bridge.main()
                send.assert_called_once_with(8786, payload)

    def test_stdio_enumeration_from_an_unrelated_directory(self):
        messages = [dict(id=1, method="initialize", params={"protocolVersion": "2025-06-18"}),
                    dict(method="notifications/initialized"), dict(id=2, method="tools/list")]
        data = "".join(json.dumps(dict(jsonrpc="2.0", **r)) + "\n" for r in messages)
        with tempfile.TemporaryDirectory() as cwd:
            for save in (False, True):
                spec = connect.server(8786, save)
                proc = subprocess.run([spec["command"], *spec["args"]], cwd=cwd, input=data,
                                      encoding="utf8", capture_output=True, timeout=15, check=True)
                init, tools = map(json.loads, proc.stdout.splitlines())
                self.assertEqual(init["result"]["protocolVersion"], "2025-06-18")
                expected = ["atlas_lookup", "atlas_save_report"] if save else ["atlas_lookup"]
                self.assertEqual([t["name"] for t in tools["result"]["tools"]], expected)
            self.assertFalse(list(Path(cwd).iterdir()))

    def test_check_only_reads_even_with_report_permission(self):
        def exchange(command, *, input, **opts):
            rows = map(json.loads, input.splitlines())
            responses = [bridge.handle(r, 8786, True) for r in rows]
            return subprocess.CompletedProcess(command, 0, "\n".join(json.dumps(r) for r in responses if r))
        with patch("studio.connect.subprocess.run", side_effect=exchange):
            with patch.object(bridge, "send", return_value={"results": []}) as send:
                self.assertEqual(connect.check(connect.server(8786, True)), ["atlas_lookup", "atlas_save_report"])
                send.assert_called_once_with(8786, {"action": "lookup", "limit": 1})
            with patch.object(bridge, "send", side_effect=ConnectionRefusedError):
                with self.assertRaisesRegex(ValueError, "无法查询工作台"):
                    connect.check(connect.server(8786, True))
        for port in (0, 65536, "8786", True):
            with self.assertRaises(ValueError):
                connect.server(port)
