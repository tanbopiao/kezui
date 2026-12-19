#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""课最 kezui — 验收循环算子（纯标准库单文件）。

轻量化复刻自 multiplex-ai/muggle-ai-works（Apache-2.0）的验收循环支柱：
需求 → 验收标准（AC）→ 用例 → 逐项判定 → 报告 → 信任回执。
上游的浏览器 runner、云账号、PR 集成与 183 工具等引擎依赖不做。

志书文件 kezui.yaml（受限 YAML 子集）：
    goal: 给头部加退出按钮
    ac:
      - id: AC1
        text: 按钮可见
    cases:
      - id: T1
        ac: AC1
        expect: 头部出现退出按钮
    verdicts:
      T1: pass

判定档位（自校准口径，不引上游数值）：
    GREEN  全部用例已判定且全部通过
    YELLOW 存在未判定用例
    RED    存在判 fail 的用例

CLI：kezui init|record|run|report|trust [--mcp]
MCP stdio 五工具：kezui_init / kezui_parse / kezui_record / kezui_report / kezui_trust
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

SPEC = "kezui.yaml"
TOOL = "kezui"
VERSION = "0.1.0"


class KezuiError(Exception):
    """业务级错误，MCP 层转 isError。"""


# ---------- 受限 YAML 子集 ----------

def _strip_comment(line: str) -> str:
    out, quote = [], None
    for ch in line:
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            out.append(ch)
        elif ch == "#":
            break
        else:
            out.append(ch)
    return "".join(out).rstrip()


def _scalar(text: str):
    t = text.strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'":
        return t[1:-1]
    if t in ("true", "True"):
        return True
    if t in ("false", "False"):
        return False
    try:
        return int(t)
    except ValueError:
        pass
    try:
        return float(t)
    except ValueError:
        pass
    return t


def parse(text: str) -> dict:
    """解析受限 YAML 子集：顶层映射；值为标量、行内列表或块列表。

    块列表项可以是标量（- xxx）或单层映射（- key: value，续行两格缩进）。
    """
    data: dict = {}
    cur_key = None
    cur_cont = None  # None | list（块列表）| dict（缩进映射）
    cur_item = None
    for raw in text.splitlines():
        if not _strip_comment(raw).strip():
            continue
        line = _strip_comment(raw)
        stripped = line.strip()
        indent = len(line) - len(line.lstrip(" "))
        if stripped.startswith("- "):
            if cur_key is None:
                raise KezuiError("列表项必须在顶层键之下: %r" % stripped)
            if not isinstance(cur_cont, list):
                if cur_cont:
                    raise KezuiError("同一键下映射与列表混用: %s" % cur_key)
                cur_cont = []
                data[cur_key] = cur_cont
            body = stripped[2:].strip()
            if ":" in body and _valid_key(body.split(":", 1)[0]):
                k, v = body.split(":", 1)
                cur_item = {k.strip(): _scalar(v)}
                cur_cont.append(cur_item)
            else:
                cur_item = None
                cur_cont.append(_scalar(body))
            continue
        if indent >= 2:
            if cur_key is None or ":" not in stripped:
                raise KezuiError("不支持的缩进行: %r" % stripped)
            k, v = stripped.split(":", 1)
            if not _valid_key(k):
                raise KezuiError("非法键: %r" % k)
            if isinstance(cur_cont, list):
                if cur_item is None:
                    raise KezuiError("不支持的缩进行: %r" % stripped)
                cur_item[k.strip()] = _scalar(v)
            else:
                if cur_cont is None:
                    cur_cont = {}
                    data[cur_key] = cur_cont
                cur_cont[k.strip()] = _scalar(v)
            continue
        if ":" not in stripped:
            raise KezuiError("非法行（缺少冒号）: %r" % stripped)
        k, v = stripped.split(":", 1)
        if not _valid_key(k):
            raise KezuiError("非法键: %r" % k)
        key = k.strip()
        v = v.strip()
        if v == "":
            cur_key = key
            cur_cont = None
            data[key] = None
            cur_item = None
        elif v.startswith("[") and v.endswith("]"):
            inner = v[1:-1].strip()
            data[key] = [_scalar(x) for x in inner.split(",")] if inner else []
            cur_key, cur_cont, cur_item = None, None, None
        else:
            data[key] = _scalar(v)
            cur_key, cur_cont, cur_item = None, None, None
    return data


def _valid_key(k: str) -> bool:
    k = k.strip()
    return bool(k) and all(ch.isalnum() or ch in "_- ." for ch in k)


def _fmt(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        if v == "" or any(c in v for c in ":#[]") or v != v.strip():
            return "'" + v.replace("'", "''") + "'"
        return v
    return str(v)


def dump(data: dict) -> str:
    lines = []
    for k, v in data.items():
        if isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
            lines.append("%s:" % k)
            for item in v:
                sub = list(item.items())
                if not sub:
                    continue
                fk, fv = sub[0]
                lines.append("  - %s: %s" % (fk, _fmt(fv)))
                for sk, sv in sub[1:]:
                    lines.append("    %s: %s" % (sk, _fmt(sv)))
        elif isinstance(v, list):
            lines.append("%s: [%s]" % (k, ", ".join(_fmt(x) for x in v)))
        elif isinstance(v, dict):
            lines.append("%s:" % k)
            for sk, sv in v.items():
                lines.append("  %s: %s" % (sk, _fmt(sv)))
        else:
            lines.append("%s: %s" % (k, _fmt(v)))
    return "\n".join(lines) + "\n"


# ---------- 志书校验 ----------

def _load_spec(path: str) -> dict:
    if not os.path.exists(path):
        raise KezuiError("志书不存在: %s（先 kezui init）" % path)
    with open(path, encoding="utf-8") as f:
        data = parse(f.read())
    for key in ("goal", "ac", "cases"):
        if key not in data:
            raise KezuiError("志书缺少 %s 段" % key)
    for ac in data["ac"]:
        if not isinstance(ac, dict) or "id" not in ac or "text" not in ac:
            raise KezuiError("ac 项须含 id 与 text")
    ids = [ac["id"] for ac in data["ac"]]
    if len(set(ids)) != len(ids):
        raise KezuiError("ac id 重复")
    ac_ids = set(ids)
    case_ids = set()
    for case in data["cases"]:
        if not isinstance(case, dict) or "id" not in case or "ac" not in case:
            raise KezuiError("case 项须含 id 与 ac")
        if case["ac"] not in ac_ids:
            raise KezuiError("用例 %s 引用未知 AC: %s" % (case["id"], case["ac"]))
        if case["id"] in case_ids:
            raise KezuiError("用例 id 重复: %s" % case["id"])
        case_ids.add(case["id"])
    verdicts = data.get("verdicts") or {}
    if not isinstance(verdicts, dict):
        raise KezuiError("verdicts 段须为映射")
    for vid, val in verdicts.items():
        if vid not in case_ids:
            raise KezuiError("判定引用未知用例: %s" % vid)
        if not isinstance(val, str) or val.split(":", 1)[0] not in ("pass", "fail"):
            raise KezuiError("判定值须为 pass 或 fail[:原因]: %s" % vid)
    data["_case_ids"] = case_ids
    return data


def _grade(data: dict) -> str:
    verdicts = data.get("verdicts") or {}
    fails = [v for v in verdicts.values() if v.split(":", 1)[0] == "fail"]
    if fails:
        return "RED"
    if len(verdicts) < len(data["_case_ids"]):
        return "YELLOW"
    return "GREEN"


# ---------- 核心动作 ----------

def _template(goal: str) -> dict:
    return {
        "goal": goal,
        "ac": [
            {"id": "AC1", "text": "（验收标准一）"},
            {"id": "AC2", "text": "（验收标准二）"},
        ],
        "cases": [
            {"id": "T1", "ac": "AC1", "expect": "（预期结果）"},
            {"id": "T2", "ac": "AC2", "expect": "（预期结果）"},
        ],
    }


def cmd_init(path: str, goal: str, force: bool = False) -> str:
    if os.path.exists(path) and not force:
        raise KezuiError("志书已存在: %s（--force 覆盖，原文件留 .bak）" % path)
    if os.path.exists(path) and force:
        os.replace(path, path + ".bak")
    with open(path, "w", encoding="utf-8") as f:
        f.write(dump(_template(goal)))
    return "init: %s（goal=%s）" % (path, goal)


def cmd_record(path: str, case_id: str, verdict: str, note: str = "") -> str:
    data = _load_spec(path)
    if case_id not in data["_case_ids"]:
        raise KezuiError("未知用例: %s" % case_id)
    if verdict.split(":", 1)[0] not in ("pass", "fail"):
        raise KezuiError("判定须为 pass 或 fail[:原因]")
    if note:
        if ":" in verdict:
            verdict = verdict + "；" + note
        else:
            verdict = verdict + ":" + note
    if not isinstance(data.get("verdicts"), dict):
        data["verdicts"] = {}
    data["verdicts"][case_id] = verdict
    _save(path, data)
    return "record: %s=%s（档位 %s）" % (case_id, verdict, _grade(data))


def cmd_run(path: str, results_path: str) -> str:
    data = _load_spec(path)
    with open(results_path, encoding="utf-8") as f:
        results = json.load(f)
    if not isinstance(results, dict):
        raise KezuiError("结果文件须为 JSON 对象: {case_id: pass|fail[:原因]}")
    if not isinstance(data.get("verdicts"), dict):
        data["verdicts"] = {}
    verdicts = data["verdicts"]
    applied = 0
    for cid, val in results.items():
        if cid not in data["_case_ids"]:
            raise KezuiError("结果引用未知用例: %s" % cid)
        if not isinstance(val, str) or val.split(":", 1)[0] not in ("pass", "fail"):
            raise KezuiError("结果值非法: %s=%r" % (cid, val))
        verdicts[cid] = val
        applied += 1
    _save(path, data)
    return "run: 应用 %d 条判定（档位 %s）" % (applied, _grade(data))


def cmd_report(path: str) -> dict:
    data = _load_spec(path)
    verdicts = data.get("verdicts") or {}
    by_ac = {}
    for ac in data["ac"]:
        by_ac[ac["id"]] = {"text": ac["text"], "pass": 0, "fail": 0, "pending": 0}
    for case in data["cases"]:
        v = verdicts.get(case["id"])
        slot = by_ac[case["ac"]]
        if v is None:
            slot["pending"] += 1
        elif v.split(":", 1)[0] == "pass":
            slot["pass"] += 1
        else:
            slot["fail"] += 1
    total = len(data["_case_ids"])
    passed = sum(1 for v in verdicts.values() if v.split(":", 1)[0] == "pass")
    failed = sum(1 for v in verdicts.values() if v.split(":", 1)[0] == "fail")
    pending = total - passed - failed
    return {
        "goal": data["goal"],
        "grade": _grade(data),
        "cases": {"total": total, "pass": passed, "fail": failed, "pending": pending},
        "by_ac": by_ac,
        "open_fails": {k: v for k, v in verdicts.items() if v.split(":", 1)[0] == "fail"},
    }


def _canonical(data: dict) -> dict:
    clean = {k: v for k, v in data.items() if not k.startswith("_")}
    return clean


def _save(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(dump(_canonical(data)))


def cmd_trust(path: str) -> dict:
    data = _load_spec(path)
    blob = dump(_canonical(data)).encode("utf-8")
    digest = hashlib.sha256(blob).hexdigest()
    report = cmd_report(path)
    return {
        "tool": TOOL,
        "version": VERSION,
        "spec_sha256": digest,
        "grade": report["grade"],
        "cases": report["cases"],
        "algo": "kezui-parity/v1",
    }


# ---------- MCP stdio ----------

def _mcp_ok(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]}}


def _mcp_err(req_id, code, msg):
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": msg}}


def _tools_list():
    schema = {
        "type": "object",
        "properties": {"path": {"type": "string"}, "goal": {"type": "string"}, "force": {"type": "boolean"}},
    }
    return {"tools": [
        {"name": "kezui_init", "description": "建验收志书模板", "inputSchema": schema},
        {"name": "kezui_parse", "description": "解析志书并校验结构", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
        {"name": "kezui_record", "description": "记录单条用例判定", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "case_id": {"type": "string"}, "verdict": {"type": "string"}, "note": {"type": "string"}}, "required": ["path", "case_id", "verdict"]}},
        {"name": "kezui_report", "description": "出验收报告（档位与按 AC 聚合）", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
        {"name": "kezui_trust", "description": "出 sha256 信任回执（kezui-parity/v1）", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    ]}


def _dispatch(name: str, args: dict):
    path = args.get("path", SPEC)
    if name == "kezui_init":
        return {"done": cmd_init(path, args.get("goal", "（目标）"), bool(args.get("force")))}
    if name == "kezui_parse":
        data = _load_spec(path)
        return {"goal": data["goal"], "grade": _grade(data), "ac": len(data["ac"]), "cases": len(data["_case_ids"])}
    if name == "kezui_record":
        return {"done": cmd_record(path, args["case_id"], args["verdict"], args.get("note", ""))}
    if name == "kezui_report":
        return cmd_report(path)
    if name == "kezui_trust":
        return cmd_trust(path)
    raise ValueError("unknown tool: %s" % name)


def serve_mcp() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            print(json.dumps(_mcp_err(None, -32700, "parse error: %s" % exc)), flush=True)
            continue
        req_id = req.get("id")
        method = req.get("method", "")
        if method == "initialize":
            print(json.dumps({"jsonrpc": "2.0", "id": req_id, "result": {"protocolVersion": req.get("params", {}).get("protocolVersion", "2024-11-05"), "capabilities": {}, "serverInfo": {"name": TOOL, "version": VERSION}}}), flush=True)
        elif method == "tools/list":
            print(json.dumps({"jsonrpc": "2.0", "id": req_id, "result": _tools_list()}), flush=True)
        elif method == "tools/call":
            params = req.get("params") or {}
            try:
                print(json.dumps(_mcp_ok(req_id, _dispatch(params.get("name", ""), params.get("arguments") or {}))), flush=True)
            except KezuiError as exc:
                payload = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
                print(json.dumps({"jsonrpc": "2.0", "id": req_id, "result": payload}), flush=True)
            except Exception as exc:  # noqa: BLE001
                print(json.dumps(_mcp_err(req_id, -32603, "internal error: %s" % exc)), flush=True)
        elif method.startswith("notifications/"):
            continue
        else:
            print(json.dumps(_mcp_err(req_id, -32601, "method not found: %s" % method)), flush=True)
    return 0


# ---------- CLI ----------

def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--mcp" in argv:
        argv.remove("--mcp")
        return serve_mcp()
    usage = __doc__.strip().splitlines()[-1]
    if not argv or argv[0] in ("-h", "--help"):
        print(usage)
        return 0 if argv else 2
    cmd, rest = argv[0], argv[1:]
    try:
        if cmd == "init":
            goal = "（目标）"
            force = False
            args = []
            for a in rest:
                if a == "--force":
                    force = True
                else:
                    args.append(a)
            if args:
                goal = args[0]
            print(cmd_init(SPEC, goal, force))
            return 0
        if cmd == "record":
            if len(rest) < 2:
                print("用法: kezui record <case_id> <pass|fail[:原因]> [备注]", file=sys.stderr)
                return 2
            print(cmd_record(SPEC, rest[0], rest[1], rest[2] if len(rest) > 2 else ""))
            return 0
        if cmd == "run":
            if not rest:
                print("用法: kezui run <results.json>", file=sys.stderr)
                return 2
            print(cmd_run(SPEC, rest[0]))
            return 0
        if cmd == "report":
            print(json.dumps(cmd_report(SPEC), ensure_ascii=False, indent=2))
            return 0
        if cmd == "trust":
            print(json.dumps(cmd_trust(SPEC), ensure_ascii=False, indent=2))
            return 0
        print("未知子命令: %s\n%s" % (cmd, usage), file=sys.stderr)
        return 2
    except KezuiError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
