# AGENTS.md — 给智能体的仓库说明

**kezui**：课最 kezui 轻量化复刻 multiplex-ai/muggle-ai-works（Apache-2.0）的验收循环支柱；判定由人或外部工具给出，kezui 负责记账、聚合与回执。

## 仓库结构

- `kezui.py（单文件主体：志书＋记账＋报告＋回执）`
- `test_kezui.py（红蓝自攻）`
- `pyproject.toml`

## 常用命令

```bash
pip install kezui          # 或直接 python kezui.py
kezui init "给头部加退出按钮"     # 建验收志书 kezui.yaml（模板含 2 AC + 2 用例）
kezui record T1 pass             # 逐条记判定：pass 或 fail:原因
kezui report                     # 出报告：档位 + 按 AC 聚合
```

## 自检

```bash
python test_kezui.py
```

## 约定

- 修改代码后先跑自检再提交；自检命令见上。
- 只注入缺失项，已有内容只增不改不删。
- 公开仓不含凭据、内部标识与数据目录；push 前核对 `git status`。

## 归属与上游

轻量化复刻 multiplex-ai/muggle-ai-works（Apache-2.0）的验收循环支柱；不含上游代码。

## 给智能体的提示

- 本仓定位与用法以 README 为准；接入步骤见 `docs/agent-setup.md`；声称与对账见 `docs/EVIDENCE.md`。
