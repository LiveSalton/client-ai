# 多 App 批量盘点、单品深度 ASO 诊断与 A/B 实验复盘流程

由原 `wilder-aso` 合入 `wilder-store-aso`，按「应用 × 版本 × 平台（Google Play / App Store）× 市场」严格隔离定位、关键词、商店转化与首次核心行为。

## 1. 识别与盘点应用（只读）

在目标项目根目录或多项目父目录执行 `scripts/inventory.py`（盘点阶段只读，不触发采集器）：

```bash
python3 ~/.agents/skills/wilder-store-aso/scripts/inventory.py
python3 ~/.agents/skills/wilder-store-aso/scripts/inventory.py --parent ~/codeGit
```

- 每个项目分别读取自身规则，逐项核对应用 ID（Android 包名与 iOS Bundle ID 分开确认）、版本、平台、国家、语言、商店链接、GA4 数据流和核心成功事件，禁止用默认目标替代缺失目标。
- 复用项目的 `docs/aso/store-analytics.json` 或旧版 `.store-analytics.json`；仅当用户明确要求初始化时才运行 `scripts/run.sh --init-config`。
- 多项目批处理使用 `--no-snapshot-update` 与隔离目录 `--output-dir <项目>/temp/aso/<目标>/<平台>/<市场>/<批次>`；某项权限或数据缺失时仅跳过受影响采集并记录缺口。

## 2. 确定核心用户与 7 日基线

- 读取项目 `app-marketing-context.md`（或兼容历史 `.agents/brands/<target>/product-marketing.md` / `.agents/product-marketing.md`，仅在用户要求建档/更新时通过 `app-marketing-context` 写回）；对比同地区同意图直接竞品。
- 评估品类用户量或新包增速时运行 `scripts/category_demand_probe.py`（遵循 `reference/category-demand-sizing.md`）。
- 默认对比最近 7 个完整自然日与前 7 日，明确标注时区、数据滞后与缺测。

## 3. 锁定单一首要瓶颈

- **曝光不足**：按地区筛选核心词、场景词与长尾词；Google Play 多源挖词运行 `scripts/aso_agent.py`（见 `reference/aso-agent-workflow.md`）与 `scripts/asoworld_keyword_intel.py`；iOS 独立核对对应市场搜索与元数据证据，区分实际排名、第三方估算和待验证词。
- **访问多但安装少**：核对搜索意图、标题与前 3 张截图能否传达同一核心价值（协同 `screenshot-optimization`、`app-icon-optimization` 与 `ab-test-store-listing`）。
- **安装多但首次成功少**：检查商店承诺与真实首屏体验是否断层，结合 `onboarding-optimization` 排查首次使用与权限弹窗阻力并注明各环节分母。

## 4. 本地交付、单变量实验与复盘

- 默认停在本地草稿、差异与实验方案交付；线上元数据变更必须按所选应用和地区单独确认，遵循「发布前全语种快照 → 授权提交 → 独立只读回读」。
- 每轮 A/B 实验只改一个变量，记录对照版、实验版、主指标、保护指标（如首次核心成功率）、样本要求、观察期和停止条件；样本不足不宣布胜出，复盘时结合版本、渠道、节假日和买量变化输出保留 / 回退 / 继续观察结论。

| 应用与版本 | 平台与市场 | 核心人群与搜索意图 | 主要瓶颈与证据 | 本轮唯一改动 | 主指标与保护指标 | 复盘条件 |
| --- | --- | --- | --- | --- | --- | --- |
