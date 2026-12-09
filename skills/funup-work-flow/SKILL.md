---
name: funup-work-flow
description: Funup 工作流，支持 Android/iOS 发版信息生成并以纯文本写入 docs/android-release-log.txt 或 docs/ios-release-log.txt，以及 Android APMPlus 日志回捞、下载和解码。用于整理版本改动、补写发布日志、按 UID 回捞日志、下载已有任务结果、解密本地 .vlog 或批量 .zip。
---

# Funup 工作流

按用户目标选择环节，读取对应参考文件并完成所需步骤。

| 用户目标 | 执行环节 |
| --- | --- |
| 整理 Android 或 iOS 发版信息、总结版本改动、更新发布日志 | [发版记录](references/release-notes.md)，其中调用版本汇总规则 |
| 按 UID 回捞 Android 日志、下载已有任务结果、解码本地 `.vlog` 或 `.zip` | [APM 日志](references/apm-log.md) |

发版记录需要目标项目和 Git 历史。APM 日志需要可访问的 APMPlus 控制台，按具体操作取得 UID 或本地文件路径。用户同时请求多个环节时，按其指定顺序处理。

发版记录按纯文本输出。Android 内部版本从目标提交的 `version.properties` 核对。日期用于选取改动，需求和修复条目的格式、字数及测试调试内容筛选见[版本汇总规则](references/summarize-version-changes.md)。

## 示例

- `整理 Android Funup 1.4.1 发版信息，内部版本 11.4.1.2680，分支 funup/release_1.4.1_SP261112。`
- `回捞这个 UID 的 Funup Android 自定义日志，下载结果并解码。`
- `解码我提供的本地 .vlog 文件。`
