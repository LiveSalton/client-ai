# 门禁、证据与角色集成

## 命令与记录

Python3.9+，仅标准库。所有artifact路径相对于root，不得逃出或经symlink指向root外。check只读；init/snapshot只写回执，不写业务代码。成功退出0，门禁不满足1，输入/IO错误2。

init创建回执与同目录`<receipt-stem>.contract.json`，任一已存在就拒绝覆盖。沿用项目当前change/任务目录，回执不替代权威需求/规格。

## 从现有代码与提案提炼规则

先在当前任务记录核对 `要求出处/明确覆盖关系 → 当前入口与调用链 → 实现状态 → 实际验证边界`。历史章节、未勾选任务、已移除入口和旧截图不作为当前默认。若声明“已接入”，至少跟到真实调用和结果回流；若声明“已验收”，要定位对应版本及场景证据。代码与文档矛盾先指出，不能自行把实现偏差当产品新要求。

保留项目特例的适用条件，提炼通用机制：例如提取固定区/滚动区契约，而非移植固定权益数量；提取启动与后台恢复的区分，而非让所有产品启动购买页。共享 Skill 包只含中性规则和可执行说明，项目专属证据留在原任务或交付报告。只修改共享 Skill 时不回写产品行为；如同时改变产品规范/代码，再同步其对应提案。

布局与生命周期规则沿现有 `acceptance_ids`、`design.checks`、`implementation.checks/runtime_checks` 和 `parity` 记录可观察结果，无需另起检查系统。检查器仅检查现有结构与摘要，不会自动执行新参考文档的场景，也不能验证坐标稳定、时序正确或产物内容；这些需对应浏览器/设备证据。

## 从另一个项目开始

1. **确定工程根和交付端。** `--root` 用包含本功能源码、Web 版本及回执的项目根，脚本路径指向 Skill 安装目录。`--manifest` 以及回执内的文件均相对项目根。例如回执放在 `docs/features/feature-flow.json`，Web 入口仍填 `web/index.html`。使用现有回执时先读它。仅 Flutter 的工程如果已有明确的交付范围，把 Flutter 标为 `required:true`，原生 Android/iOS 各填 `required:false`、原因及用户明确范围或用户认可的项目规范出处。按项目支持系统分别记录 Flutter 的运行证据。没有授权的其他端仍待对齐范围。
2. **准备可预览的设计和契约。** 按[预览服务交付](web-preview-delivery.md)实际启动或复用服务，保持运行，在真实浏览器检查后保存记录。 `design.checks` 至少覆盖 `preview_server`、`interactions`、`states`、`responsive`。新模板包含待完成的 `preview_server`；沿用旧回执时补此检查和服务记录，不追溯伪造历史证据。列入实际影响画面的 HTML、CSS、脚本、数据、字体或图像。契约列出实际组件、token、图标和适配矩阵。Web 绑定文件须已存在，客户端的组件与 token 可以先填计划落点；若设计用到图标，先准备已登记的各目标图标文件或资产目录，以便冻结。无图标时用 `icons: []`。
3. **使用同一版本的批准。** 首次送审或受批准约束的内容变化时，先通过 `check --stage web`，再运行 `snapshot`。把返回的 `design_digest` 与实际预览对应，确认后在 `design.approval` 记录 `by`、`quote`、`evidence`、`design_digest`。之后通过 `check --stage design` 再实施。接手已有回执先检查 design；只变更预览地址或验证附件时沿用通过校验的快照和批准。
4. **把实现和运行分别落证。** 逐目标列入真正影响功能的源码和资源，记录实际源码检查和 6 项一致性结果；例如功能无持久化时，记明该交互为何无保存与恢复行为。新版本先重跑受影响的检查，再记录源码摘要。实际运行覆盖全部验收 ID 后，记录当前运行产物对应的源码摘要。缺工具、权限或环境就在现有回执或任务记录缺口，保持当前通过的阶段。

| 检查结果 | 补救动作 |
| --- | --- |
| G1 未通过 | 按路径或字段定位，补本项目真实依赖和浏览器证据。在另一个工作目录运行时核对 `--root`。 |
| 快照或批准过期 | 查改动的设计输入或发现漏纳入快照的依赖。冻结实际版本，并找到与该版本对应的用户批准；缺批准再确认。 |
| 实现摘要过期 | 对照实现文件及其绑定，完成受影响的源码与运行复查，分别登记摘要。 |
| 仅运行验收缺失 | 报告源码阶段，补缺少的目标、验收 ID、设备条件或权限。 |

例如用户已明确只交付 Flutter 时，回执的 `scope` 可按下面的形状填写。把示例路径、验收 ID 和范围依据换成项目真实值，保留模板里的其他字段。

```json
{
  "requirements_file": "docs/features/requirements.md",
  "acceptance_ids": ["AC1", "AC2"],
  "platforms": {
    "android": {"required": false, "reason": "本次无 Android 原生交付", "user_evidence": "本次会话中的 Flutter 范围确认"},
    "ios": {"required": false, "reason": "本次无 iOS 原生交付", "user_evidence": "本次会话中的 Flutter 范围确认"},
    "flutter": {"required": true}
  }
}
```

契约的 `bindings` 和图标只需覆盖 Web 与 required 端。实际验收保留窗口、系统、字号、状态、结果和证据文件。可在 `implementation.flutter.runtime_evidence` 分别列出多个系统的证据路径，并在每个 `runtime_checks` 项中指向覆盖该验收 ID 的记录。

同一功能只维护当前回执，状态查询从当前任务派生。实现说明链接既有契约和验收记录，禁止将历次反馈追加为平行台账。清理或重排文件后核对链接、快照摘要和读取路径；等价内容整理不得伪造新批准或跳过原有校验。

- scope.requirements_file：权威需求或忠实摘录；acceptance_ids非空唯一。platforms明确android/ios/flutter的required；排除者需reason和user_evidence，不能把未完成当不适用。
- design.entry为本地HTML入口，preview_url为实际预览地址；files列相关样式、脚本、数据和素材依赖，不自动遗漏引用文件；contract指设计契约。
- preview_evidence为真实截图/录屏/检查记录路径；checks为`{id,status,evidence}`，pass才算完成。回执不得包含密钥/订单/隐私。
- snapshot由命令生成，含需求/Web/契约/图标的内容哈希与当前范围digest。Web 组件与 token 的绑定文件自动纳入快照，间接依赖仍需在 `design.files` 显式列入。已有回执若已登记这些绑定文件则摘要兼容；漏记文件会触发现有过期检查。远端设计须有可追溯导出，不拿URL当内容快照。
- approval记录by=user、quote真实原话、evidence可追溯会话定位或审批文件、design_digest。agent不能自行批准；检查器不能验证人的身份或原话真实性。已有同版本批准不重复询问。
- implementation每目标需files、design_digest、checks、parity。parity核对components/tokens/icons/interactions/navigation/persistence，均填`{status,evidence}`；不相关项记录兼容理由，不留空伪报。
- G3至少有一项验收ID的静态/源码检查；G4需runtime_evidence及runtime_checks覆盖所有acceptance_ids，另外检查所有parity项。没有运行授权时停在真实G3状态。

完成实际源码/静态检查后，用下列只读命令得到当前代码摘要，记录为该端source_digest；实际运行检查通过后再把同一摘要记录为runtime_source_digest。源码文件变更会让旧记录失效，不能仅复制新摘要冒充重新执行过检查。

```bash
python3 <skill>/scripts/feature_flow.py implementation-digest --root <project> --manifest <receipt> --platform android
```

组件、token绑定格式统一为`相对文件路径::符号`；G1检查Web绑定文件存在，G3再检查required客户端绑定文件。可在批准前填写尚未实现的客户端文件位置，不提前写业务代码。

契约条目形状示例（值为示意，不能作为项目默认规范）：

```json
{
  "components": [{"id":"capture.action","reuse":"existing CaptureButton","states":["default","disabled"],"bindings":{"web":"web/home.html::capture","android":"app/Capture.kt::CaptureButton","ios":"App/Capture.swift::CaptureButton","flutter":"lib/capture.dart::CaptureButton"}}],
  "tokens": [{"id":"color.action","kind":"color","canonical":{"light":"#123456FF","dark":"#ABCDEF80"},"bindings":{"web":"web/theme.css::--action","android":"app/Theme.kt::Action","ios":"App/Theme.swift::action","flutter":"lib/theme.dart::action"}}],
  "icons": [{"id":"camera.capture","source":"approved source file and license record","web":{"path":"web/capture.svg","variant":"template"},"android":{"path":"app/res/drawable/ic_capture.xml","variant":"template"},"ios":{"path":"App/Assets.xcassets/ic_capture.imageset","variant":"template"},"flutter":{"path":"assets/capture.png","variant":"template"}}],
  "validation_matrix":{"viewports":[{"width":320,"height":568},{"width":430,"height":932}],"font_scales":[1,1.6],"themes":["light","dark"],"locales":["zh","en"]}
}
```

脚本不执行证据中的命令，也不自动启动服务、浏览器、跑测试、构建或安装。schema 1 检查器不探测 URL 存活，旧回执也不会因缺少 preview_server 自动失败；执行者仍必须履行新的预览交付规则，不得把结构检查 PASS 当服务在线证明。文件存在不是功能正确证明。

构建缓存、环境和可再生导出与源码分开计量，按项目忽略规则输出。清理前保护有效源码、设计、原始素材和对应版本的发布凭据，清理后检查内容哈希及工具读写行为；文本缩短量、工作区回收量和Git对象回收量分别实测。

## 变更与恢复

阶段由实际检查派生，不能填stage字符串直接推进。需求、平台矩阵、Web、契约、图标变更让快照失效；重新snapshot会清除批准。新批准后需实际更新并重查各客户端，不能只换digest冒充已适配。

仅预览端口/地址或检查记录刷新不改变设计digest，避免对同一设计重复索要批准；权威设计截图若是设计源而非验证附件，应列入design.files。

已批设计内的实现修正无需重复批准，只重做受影响源码/运行检查。用户改变流程是上层指令，记偏离和原话，不能谎报标准PASS；本检查器不提供忽略失败或自动批准开关。

## 角色与分发

client-ai以skills目录为唯一来源，link-client-skills按SKILL.md自动发现，无需新增marketplace条目。Codex元数据允许隐式调用，不是系统hook。

```bash
python3 skills/link-client-skills --scope project --skills wilder-app-develop-work-flow --codex-agents all
python3 skills/link-client-skills --scope both --skills wilder-app-develop-work-flow --codex-agents all --dry-run
```

两条命令只分发本技能，默认目标是 Codex 和 Antigravity。全局链接后可重载会话检查技能列表。链接到项目的 Codex 自定义角色使用 client-ai 角色模板。

Product/Designer/Coder/Reviewer模板允许本Skill，但只在已授权委派涉及客户端功能时读相关阶段。只读角色不创建Web/回执/业务代码；Main或有写权限执行者负责产物。Reviewer检查实际证据，不代签用户批准。

若需要宿主级强制写入拦截，应另行授权配置该宿主的hook/CI；不能声称本技能已完成此类系统拦截。检查器不能从任意源文件推导全部依赖，也不能认证截图，真实性由实际执行证据及用户验收保证。
