# EVIDENCE · 声称即对账

## 声称即对账表

| 产品声称 | 证据类型 | 如何复现 | 预期结果 |
| --- | --- | --- | --- |
| 验收志书 kezui.yaml（模板含 2 AC + 2 用例） | 功能实测 | kezui init "测试目标" | 志书文件生成，模板结构完整 |
| 逐条判定记账（pass / fail:原因）与按 AC 聚合的档位报告 | 功能实测 | kezui record T1 pass 后 kezui report | 报告含档位与聚合结果 |
| 纯标准库单文件，零第三方依赖 | 环境实测 | 干净环境直接 python kezui.py --help | 正常运行，无依赖安装 |

> 性能与规模数字以本机重跑为准；本表不承诺跨机一致的具体数值。

## 一键复现

```bash
pip install kezui          # 或直接 python kezui.py
python test_kezui.py
```

## 回链

维护者站点与成果总册：[huodouai.com](https://huodouai.com)