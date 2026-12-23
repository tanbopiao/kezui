---
name: kezui
description: 验收循环算子：目标→验收标准→用例→逐项判定→报告→信任回执，纯标准库单文件。需要把验收过程记账、聚合并出档位报告时使用。
---

# kezui

课最 kezui 轻量化复刻 multiplex-ai/muggle-ai-works（Apache-2.0）的验收循环支柱；判定由人或外部工具给出，kezui 负责记账、聚合与回执。

## 何时使用

- 需要把目标拆成验收标准与用例并逐条记录判定
- 需要按 AC 聚合出档位报告与信任回执
- 需要零依赖的验收档案层（不含浏览器 runner 与云服务）

## 最小用法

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
