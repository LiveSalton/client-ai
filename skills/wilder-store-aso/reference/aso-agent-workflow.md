# Google Play 多渠道关键词研究与 Listing 校验工具（`aso_agent.py`）

由原 `aso-agent` 合入 `wilder-store-aso`，只保存研究方法、渠道契约与纯标准库校验工具，不保存任何单项目品牌、词表或历史数据。详细数据契约见 [aso-agent-evidence-contract.md](aso-agent-evidence-contract.md)，渠道卡片见 [aso-agent-providers.md](aso-agent-providers.md)。

## 1. 渠道覆盖与证据隔离原则

- 覆盖渠道：AppBrain、AppTweak、ASOMobile、aso.best、Google Trends、Google Play Console Organic Search、Google Play 公开搜索、Appure（Google Play Developer API 仅用于发布，不作关键词研究）。
- 先查免费渠道，付费 API 调用必须显式获授权并带 `--allow-metered --estimated-cost <成本> --max-cost <剩余预算>`。
- 严格区分状态：仅查文档标 `DOCUMENTATION_CHECKED`；真正拿到词与指标才标 `QUERY_SUCCEEDED`；模型从功能事实拆出的种子词标 `PRODUCT_SEED`；网页被拦如实记录阻碍，绝不绕过验证码/登录或用模型猜测冒充查询结果。
- 每个最终候选必须核对 Google Play 实际搜索 Top 10 包名、明确排名与产品意图；未知排名保持 `null`（不填 `0`）。

## 2. 标准 CLI 命令（全部输出新路径，拒绝覆盖旧文件）

```bash
SKILL_DIR="$HOME/.agents/skills/wilder-store-aso"
python3 "$SKILL_DIR/scripts/aso_agent.py" doctor
python3 "$SKILL_DIR/scripts/aso_agent.py" plan --package <package> --country <country> --language <locale> --keyword <seed> --output <new-plan.json>
python3 "$SKILL_DIR/scripts/aso_agent.py" seeds --context <run-context.json> --output <new-seeds.json>
python3 "$SKILL_DIR/scripts/aso_agent.py" collect-appbrain --context <run-context.json> --keyword <keyword> --output <new-raw.json>
python3 "$SKILL_DIR/scripts/aso_agent.py" collect-api --provider <provider> --operation <operation> --context <run-context.json> --keyword <keyword> --output <new-raw.json>
python3 "$SKILL_DIR/scripts/aso_agent.py" audit-channels --input <executed-channels.json> --output <new-coverage.json>
python3 "$SKILL_DIR/scripts/aso_agent.py" evaluate --context <run-context.json> --input <network-evidence.json> --as-of <date> --output-dir <new-evaluation-dir>
python3 "$SKILL_DIR/scripts/aso_agent.py" check-copy --context <run-context.json> --input <listing.json> --locale <locale> --output <new-check.json>
python3 "$SKILL_DIR/scripts/aso_agent.py" compare --before <before.json> --after <after.json> --output <new-comparison.json>
```

## 3. 评分与文案校验（`check-copy`）

- 依据 `aso-agent-evidence-contract.md` 计算 R/D/C/K/T/V；任一分项、日期、市场、语言或趋势缺失时总分保持 `null`，LOW 置信度不产出 P0 强修改建议。
- `check-copy` 强制校验 Google Play `30 / 80 / 4000` 字符上限、已配置品牌前缀、重复段落词墙、竞品品牌误入与违规排名/促销承诺词（如 `#1`、`best`、`free`、`no ads`）。
