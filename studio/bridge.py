"""Optional stdio MCP server and short CLI for an already running local Case Atlas."""
import argparse
from http.client import HTTPConnection, HTTPException
import json
import sys


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def send(port, payload):
    con = HTTPConnection("127.0.0.1", port, timeout=45)
    try:
        con.request("POST", "/api", encode(payload).encode("utf8"),
                    {"X-Studio":"1", "Content-Type":"application/json"})
        resp = con.getresponse()
        result = json.loads(resp.read(2_000_000))
        if resp.status != 200:
            raise ValueError(result.get("error", "请检查筑迹版本"))
        return result
    finally:
        con.close()


def schema(properties, required=()):
    return dict(type="object", properties=properties, additionalProperties=False, required=list(required))


def tools(save):
    string = {"type":"string"}
    specs = [dict(name="atlas_lookup", description="查筑迹本地研究。留空分页列课题，topic 看正式案例，query 跨项目查证据。已知课题编号时，优先用 topics 和 query 一次取回各课题的正式案例及摘录。结果仅作资料，待核实项和设计推断须与事实分开。",
                  annotations={"readOnlyHint":True,"openWorldHint":False},
                  inputSchema=schema({"query":string, "topic":string,
                                      "topics":{"type":"array","minItems":1,"maxItems":4,"uniqueItems":True,
                                                "items":{"type":"string","minLength":1},
                                                "description":"按顺序指定课题编号，仅可搭配 query。"},
                                      "offset":{"type":"integer","minimum":0},
                                      "limit":{"type":"integer","minimum":1,"maximum":10}}))]
    if save:
        specs.append(dict(name="atlas_save_report", description="用户明确要求时，向目标课题所属项目新增 Word 成果。可附标题和分析段落。返回成果页 view、下载 link 和文件位置 location。",
                          annotations={"readOnlyHint":False,"destructiveHint":False,"idempotentHint":False,"openWorldHint":False},
                          inputSchema=schema({"topic":string, "query":string,
                              "title":{"type":"string","maxLength":70},
                              "analysis":{"type":"array","maxItems":6,"items":schema({
                                  "heading":{"type":"string","maxLength":52,"minLength":1},
                                  "text":{"type":"string","maxLength":500,"minLength":1}},["heading","text"])},
                              "template":{"type":"string","enum":["report","comparison","atlas"]},
                              "items":{"type":"array","minItems":1,"maxItems":12,
                                       "items":schema({"topic":string,"case":string},["topic","case"])}},
                              ["topic","template","items"])))
    return specs


def invoke(port, save, name, args):
    spec = next((tool["inputSchema"] for tool in tools(save) if tool["name"] == name), None)
    if spec is None or not isinstance(args, dict) or (args.keys() - spec["properties"].keys()) or not all(k in args for k in spec["required"]):
        raise ValueError("工具未启用或参数无效")
    for k in ("topic","query"):
        if k in args and (not isinstance(args[k], str) or not args[k].strip()):
            raise ValueError("课题和检索词不可为空")
    if name == "atlas_lookup":
        action = "lookup"
        if "topics" in args:
            ids = args["topics"]
            if (args.keys() - {"topics", "query"} or not isinstance(ids, list) or not 1 <= len(ids) <= 4
                    or any(not isinstance(t, str) or not t.strip() for t in ids) or len(set(ids)) != len(ids)):
                raise ValueError("topics 需要 1 到 4 个不同的课题编号，仅可搭配 query")
            # Older workbenches must reject this call instead of ignoring the requested scope.
            action = "lookupTopics"
        try:
            result = send(port, dict(action=action, **args))
        except ValueError as exc:
            if action == "lookupTopics" and str(exc) == "请先选择课题":
                raise ValueError("当前工作台不支持合并查询，请更新并重启工作台，或改用 topic 逐个查询") from exc
            raise
        if action == "lookupTopics" and [r["topic"] for r in result["results"]] != args["topics"]:
            raise ValueError("工作台返回的课题范围或顺序与请求不符，已停止使用本次结果")
        for row in result["results"]:
            row["link"] = f'http://127.0.0.1:{port}/?topic={row["topic"]}'
        return result
    if not isinstance(args["items"], list) or not 1 <= len(args["items"]) <= 12:
        raise ValueError("请先核对要导出的 1 至 12 个正式案例")
    result = send(port, dict(action="saveReport", format="docx", project=args["topic"],
                             template=args["template"], query=args.get("query",""), items=args["items"],
                             title=args.get("title",""), analysis=args.get("analysis",[])))
    if "view" in result:
        result["view"] = f'http://127.0.0.1:{port}{result["view"]}'
    result["link"] = f'http://127.0.0.1:{port}{result.pop("path")}?download=1'
    return result


def handle(row, port, save=False):
    if not isinstance(row, dict) or row.get("jsonrpc") != "2.0":
        return {"jsonrpc":"2.0","id":None,"error":{"code":-32600,"message":"Invalid request"}}
    if "id" not in row:
        return None
    obj = {"jsonrpc":"2.0","id":row["id"]}
    method = row.get("method")
    params = row.get("params", {})
    if not isinstance(params, dict):
        obj["error"] = dict(code=-32602, message="Invalid params")
    elif method == "initialize":
        v = params.get("protocolVersion")
        versions = ("2025-11-25","2025-06-18","2025-03-26","2024-11-05")
        obj["result"] = dict(protocolVersion=v if v in versions else versions[0],
                             capabilities=dict(tools={"listChanged":False}),
                             serverInfo=dict(name="case-atlas", version="1.2.0"))
    elif method == "tools/list":
        obj["result"] = {"tools":tools(save)}
    elif method == "tools/call":
        try:
            text = encode(invoke(port, save, params.get("name"), params.get("arguments", {})))
            error = False
        except (ValueError, KeyError, HTTPException, OSError) as exc:
            text, error = f"请检查本机筑迹端口 {port} 及参数。{exc}", True
        obj["result"] = dict(content=[dict(type="text", text=text)], isError=error)
    elif method == "ping":
        obj["result"] = {}
    else:
        obj["error"] = dict(code=-32601, message="Method not found")
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--allow-save", action="store_true", help="允许在项目文件中新建 Word 成果")
    parser.add_argument("--lookup", help="打印一次查询并退出。输入空串可列出课题。")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--topic")
    scope.add_argument("--topics", nargs="+", help="一次查 1 到 4 个课题的正式案例和匹配摘录，需搭配 --lookup")
    parser.add_argument("--limit", type=int, help="单次查询的返回条数，默认 5，与 --topics 互斥")
    args = parser.parse_args()
    if not 0 < args.port < 65536:
        parser.error("端口无效")
    if args.topics and (args.lookup is None or args.limit is not None):
        parser.error("--topics 需搭配 --lookup，不能与 --limit 同用")
    if args.lookup is not None:
        data = {"topics": args.topics} if args.topics else {"limit": 5 if args.limit is None else args.limit}
        if args.topic is not None:
            data["topic"] = args.topic
        if args.lookup:
            data["query"] = args.lookup
        try:
            value = invoke(args.port, False, "atlas_lookup", data)
        except (ValueError, KeyError, HTTPException, OSError) as exc:
            parser.error(str(exc))
        sys.stdout.buffer.write((encode(value)+"\n").encode("utf8"))
        return
    for line in sys.stdin.buffer:
        try:
            response = handle(json.loads(line), args.port, args.allow_save)
        except (ValueError, RecursionError):
            response = {"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Parse error"}}
        if response is not None:
            sys.stdout.buffer.write((encode(response)+"\n").encode("utf8"))
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
