# 课最 kezui

验收循环算子——把「目标 → 验收标准 → 用例 → 逐项判定 → 报告 → 信任回执」做成纯标准库单文件。轻量化复刻自 [multiplex-ai/muggle-ai-works](https://github.com/multiplex-ai/muggle-ai-works)（Apache-2.0）的验收循环支柱；上游的浏览器 runner、云账号、PR 集成与 183 工具等引擎依赖不做。

## 出处

- 上游：muggle-ai-works（Muggle AI 的验收测试 agent harness）。本仓库不包含上游代码，仅按其「需求→AC→用例→判定→回执」思想独立实现。
- 上游取舍：浏览器测试、本地模型、PR watcher、云服务、183 个 MCP 工具均不做；只保留验收档案层，判定由人或外部工具给出，kezui 负责记账、聚合与回执。

## 安装

```bash
pip install kezui          # PyPI 上架归错峰班排队
# 或直接运行单文件
python kezui.py --help
```

## Agent 一键接入

```bash
pip install kezui          # 或直接 python kezui.py
```

- 自装手册：[docs/agent-setup.md](docs/agent-setup.md)
- 技能卡：[SKILL.md](SKILL.md)

## 三步上手

```bash
kezui init "给头部加退出按钮"     # 1. 建验收志书 kezui.yaml（模板含 2 AC + 2 用例）
kezui record T1 pass             # 2. 逐条记判定：pass 或 fail:原因
kezui report                     # 3. 出报告：档位 + 按 AC 聚合；kezui trust 出 sha256 回执
```

批量判定：`kezui run results.json`，格式 `{"T1": "pass", "T2": "fail:按钮未出现"}`。

## 志书格式（受限 YAML 子集）

```yaml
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
```

判定档位（自校准口径，不引上游数值）：GREEN 全判全过；YELLOW 有未判；RED 有 fail。

## MCP

`python kezui.py --mcp` 启动 stdio 服务，五工具：`kezui_init` / `kezui_parse` / `kezui_record` / `kezui_report` / `kezui_trust`。

信任回执（`kezui-parity/v1`）：对规范化志书做 sha256，附档位与用例计数，确定性可复算。

## 卡点指引

- `error: 志书不存在` → 先在当前目录 `kezui init`，或给 MCP 工具传 `path`。
- `verdicts 段须为映射` → 判定段须写 `T1: pass` 形式的映射，不是列表。
- PyPI 安装 404 → 包尚未上架（错峰班排队），先用单文件运行。

## License

MIT。致谢 [Muggle AI](https://www.muggle-ai.com) 的验收循环设计。

mcp-name: io.github.tanbopiao/kezui
