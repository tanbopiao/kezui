# -*- coding: utf-8 -*-
"""课最 kezui 红蓝自攻。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kezui

PY = sys.executable
FAILED = []


def check(name, cond):
    if cond:
        print("PASS %s" % name)
    else:
        print("FAIL %s" % name)
        FAILED.append(name)


def expect_error(name, fn):
    try:
        fn()
        check(name, False)
    except kezui.KezuiError:
        check(name, True)


# ---------- YAML 子集 ----------
spec_text = """# 注释
goal: 给头部加退出按钮  # 行内注释
ac:
  - id: AC1
    text: 按钮可见
  - id: AC2
    text: '点击后: 结束会话'
cases:
  - id: T1
    ac: AC1
    expect: 头部出现退出按钮
  - id: T2
    ac: AC2
    expect: 会话结束并跳登录
verdicts:
  T1: pass
"""
d = kezui.parse(spec_text)
check("parse.goal", d["goal"] == "给头部加退出按钮")
check("parse.ac", len(d["ac"]) == 2 and d["ac"][1]["text"] == "点击后: 结束会话")
check("parse.cases", d["cases"][0]["ac"] == "AC1")
check("parse.verdicts", d["verdicts"] == {"T1": "pass"})
rt = kezui.parse(kezui.dump(d))
check("roundtrip", rt == d)
check("inline_list", kezui.parse("tags: [a, b, 3]")["tags"] == ["a", "b", 3])
check("quoted_hash", kezui.parse("x: 'a#b'")["x"] == "a#b")
check("crlf", kezui.parse("goal: g\r\nac:\r\n") ["goal"] == "g")
expect_error("mix_map_list_reject", lambda: kezui.parse("k:\n  a: 1\n  - b\n"))
expect_error("bad_line", lambda: kezui.parse("没有冒号"))
expect_error("bad_key", lambda: kezui.parse("带 空格键!: v"))

# ---------- 生命周期 ----------
td = tempfile.mkdtemp()
os.chdir(td)
spec = os.path.join(td, "kezui.yaml")
msg = kezui.cmd_init(spec, "演示目标")
check("init.created", os.path.exists(spec) and "init" in msg)
expect_error("init.no_overwrite", lambda: kezui.cmd_init(spec, "x"))
kezui.cmd_init(spec, "替换目标", force=True)
check("init.force_bak", os.path.exists(spec + ".bak"))
data = kezui._load_spec(spec)
check("init.template", data["goal"] == "替换目标" and len(data["cases"]) == 2)
check("grade.yellow", kezui._grade(data) == "YELLOW")
kezui.cmd_record(spec, "T1", "pass")
data = kezui._load_spec(spec)
check("record.pass", data["verdicts"]["T1"] == "pass" and kezui._grade(data) == "YELLOW")
kezui.cmd_record(spec, "T2", "fail", note="按钮未出现")
data = kezui._load_spec(spec)
check("record.fail_note", data["verdicts"]["T2"] == "fail:按钮未出现" and kezui._grade(data) == "RED")
expect_error("record.unknown_case", lambda: kezui.cmd_record(spec, "T9", "pass"))
expect_error("record.bad_verdict", lambda: kezui.cmd_record(spec, "T1", "maybe"))

# run 结果文件
results = os.path.join(td, "r.json")
with open(results, "w", encoding="utf-8") as f:
    json.dump({"T1": "pass", "T2": "pass"}, f)
out = kezui.cmd_run(spec, results)
data = kezui._load_spec(spec)
check("run.applied", "应用 2 条" in out and kezui._grade(data) == "GREEN")

# 手工构造未知用例结果
with open(results, "w", encoding="utf-8") as f:
    json.dump({"T9": "pass"}, f)
expect_error("run.unknown_case2", lambda: kezui.cmd_run(spec, results))

# 缺志书 / 坏志书
expect_error("missing_spec", lambda: kezui._load_spec(os.path.join(td, "nope.yaml")))
bad = os.path.join(td, "bad.yaml")
with open(bad, "w", encoding="utf-8") as f:
    f.write("goal: x\n")
expect_error("bad_spec", lambda: kezui._load_spec(bad))

# report / trust
kezui.cmd_record(spec, "T2", "fail", note="回归")
rep = kezui.cmd_report(spec)
check("report.grade", rep["grade"] == "RED" and rep["cases"]["fail"] == 1)
check("report.by_ac", rep["by_ac"]["AC2"]["fail"] == 1 and rep["open_fails"]["T2"] == "fail:回归")
trust = kezui.cmd_trust(spec)
check("trust.algo", trust["algo"] == "kezui-parity/v1" and len(trust["spec_sha256"]) == 64)
trust2 = kezui.cmd_trust(spec)
check("trust.deterministic", trust == trust2)

# ---------- MCP 往返 ----------
def mcp_round(proc_input):
    p = subprocess.run([PY, "-c", "import sys;sys.path.insert(0,%r);import kezui;kezui.serve_mcp()" % os.path.dirname(os.path.abspath(__file__))],
                       input=proc_input, capture_output=True, text=True)
    return [json.loads(x) for x in p.stdout.strip().splitlines() if x.strip()]

os.chdir(td)
spec2 = os.path.join(td, "mcp", "kezui.yaml")
os.makedirs(os.path.dirname(spec2), exist_ok=True)
lines = [
    json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}),
    json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
    json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
    json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "kezui_init", "arguments": {"path": spec2, "goal": "MCP目标"}}}),
    json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "kezui_record", "arguments": {"path": spec2, "case_id": "T1", "verdict": "pass"}}}),
    json.dumps({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "kezui_trust", "arguments": {"path": spec2}}}),
    json.dumps({"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "kezui_nope", "arguments": {}}}),
    json.dumps({"jsonrpc": "2.0", "id": 7, "method": "resources/list"}),
    json.dumps({"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "kezui_parse", "arguments": {"path": os.path.join(td, "nope.yaml")}}}),
    "{bad json",
]
resp = mcp_round("\n".join(lines) + "\n")
by_id = {r.get("id"): r for r in resp if isinstance(r, dict)}
check("mcp.initialize", by_id[1]["result"]["serverInfo"]["name"] == "kezui")
check("mcp.tools_list", len(by_id[2]["result"]["tools"]) == 5)
check("mcp.init_tool", "init" in json.dumps(by_id[3]))
check("mcp.record_tool", "record" in json.dumps(by_id[4]))
check("mcp.trust_tool", by_id[5]["result"]["content"][0]["text"].count("kezui-parity/v1") == 1)
check("mcp.unknown_tool", by_id[6]["error"]["code"] == -32603)
check("mcp.unknown_method", by_id[7]["error"]["code"] == -32601)
check("mcp.tool_error", by_id[8]["result"].get("isError") is True)
check("mcp.parse_error", any(r.get("id") is None and r.get("error", {}).get("code") == -32700 for r in resp))

# ---------- CLI 冒烟 ----------
shutil.copy(spec, os.path.join(td, "kezui.yaml"))
env = dict(os.environ)
p = subprocess.run([PY, os.path.abspath("kezui.py")], capture_output=True, text=True, env=env, cwd=os.path.dirname(os.path.abspath(__file__)))
check("cli.noargs_rc2", p.returncode == 2)
p = subprocess.run([PY, os.path.abspath("kezui.py"), "report"], capture_output=True, text=True, env=env, cwd=td)
check("cli.report_rc0", p.returncode == 0 and '"grade"' in p.stdout)
p = subprocess.run([PY, os.path.abspath("kezui.py"), "record", "T9", "pass"], capture_output=True, text=True, env=env, cwd=td)
check("cli.err_rc1", p.returncode == 1 and "error:" in p.stderr)
p = subprocess.run([PY, os.path.abspath("kezui.py"), "trust"], capture_output=True, text=True, env=env, cwd=td)
check("cli.trust_rc0", p.returncode == 0 and "spec_sha256" in p.stdout)

shutil.rmtree(td, ignore_errors=True)
print("\n%d failed" % len(FAILED))
sys.exit(1 if FAILED else 0)
