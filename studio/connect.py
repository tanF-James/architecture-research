"""Build local Claude Code and DeepSeek Harness configs for the shared MCP bridge."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def server(port, allow_save=False):
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("端口必须在 1 到 65535 之间")
    script = Path(__file__).resolve().with_name("bridge.py")
    args = ["-X", "utf8", "-B", str(script), "--port", str(port)]
    if allow_save:
        args.append("--allow-save")
    return {"command": sys.executable, "args": args}


def configs(spec, *, deepseek_account=False):
    """Keep MCP permissions independent of the optional headless login profile."""
    harness = dict(serverName="case-atlas", transport="stdio", **spec)
    # JSON strings and arrays are valid YAML flow values, including Windows paths.
    patch = ["- insert:", "    - id: mcp-case-atlas", "      name: '@deepseek-ai/dsh-mcp-client'", "      config:"]
    for key, value in harness.items():
        patch.append(f"        {key}: {json.dumps(value, ensure_ascii=False)}")
    files = {"deepseek.patch.yml": "\n".join(patch) + "\n"}
    if deepseek_account:
        # Harness headless disables these services by default. Let the client use
        # its own account store without exporting any credential to our files.
        files["deepseek-account.patch.yml"] = (
            "- id: credentials\n  disabled: false\n"
            "- id: authorization\n  disabled: false\n"
            "- id: deepseek-account\n  disabled: false\n"
            "- id: agent-default-model\n  config:\n"
            "    provider: deepseek-account\n    model: deepseek-v4-pro\n"
        )
    else:
        claude = {"mcpServers": {"case-atlas": dict(type="stdio", **spec)}}
        files["claude.json"] = json.dumps(claude, indent=2, ensure_ascii=False) + "\n"
    return files


def check(spec):
    """Probe the configured process over stdio. Never call a write tool or print research data."""
    messages = [
        dict(id=1, method="initialize", params=dict(protocolVersion="2025-11-25", capabilities={},
             clientInfo=dict(name="case-atlas-check", version="1"))),
        dict(method="notifications/initialized"),
        dict(id=2, method="tools/list"),
        dict(id=3, method="tools/call", params=dict(name="atlas_lookup", arguments={"limit": 1})),
    ]
    payload = "".join(json.dumps(dict(jsonrpc="2.0", **row)) + "\n" for row in messages)
    proc = subprocess.run([spec["command"], *spec["args"]], input=payload, capture_output=True,
                          encoding="utf8", timeout=55, check=True)
    replies = {row["id"]: row["result"] for row in map(json.loads, proc.stdout.splitlines())}
    if replies[1]["serverInfo"]["name"] != "case-atlas":
        raise ValueError("未连接到筑迹桥接服务")
    expected = ["atlas_lookup"]
    if "--allow-save" in spec["args"]:
        expected.append("atlas_save_report")
    names = [tool["name"] for tool in replies[2]["tools"]]
    if sorted(names) != sorted(expected):
        raise ValueError("工具权限与配置不一致")
    result = replies[3]
    if result.get("isError") or not isinstance(json.loads(result["content"][0]["text"])["results"], list):
        raise ValueError("桥接服务已启动，无法查询工作台，请确认已打开所选端口的筑迹")
    return names


def main():
    parser = argparse.ArgumentParser(description="生成本机客户端配置，不修改客户端设置。")
    parser.add_argument("--port", type=int, required=True, help="工作台地址中的端口，例如 8786")
    parser.add_argument("--allow-save", action="store_true", help="额外开放新增 Word 报告的工具")
    parser.add_argument("--deepseek-account", action="store_true",
                        help="只生成 DeepSeek Harness 连接配置和单独的账号登录补丁（headless，V4 Pro）")
    parser.add_argument("--check", action="store_true", help="通过标准输入输出试连并只读查询一次")
    args = parser.parse_args()
    try:
        spec = server(args.port, args.allow_save)
        mode = "reports" if args.allow_save else "readonly"
        folder = Path.cwd() / "output" / "connections" / f"{args.port}-{mode}"
        folder.mkdir(parents=True, exist_ok=True)
        for filename, content in configs(spec, deepseek_account=args.deepseek_account).items():
            path = folder / filename
            path.write_text(content, encoding="utf8", newline="\n")
            print(path)
        if args.check:
            print("本机只读查询成功，可用工具为 " + "、".join(check(spec)))
            print("未调用模型或写入报告。客户端登录状态需在对应客户端中确认。")
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError) as exc:
        parser.error(f"连接配置或验证失败。{exc}")


if __name__ == "__main__":
    main()
