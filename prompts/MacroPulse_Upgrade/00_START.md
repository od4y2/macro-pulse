# MacroPulse 升级执行手册

2026-12-15 · S19 后续独立升级包，保留原项目 S20 安排。以下为待执行任务。

将整个目录放入项目 prompts/ 下，保留相对路径。每次只发送下面一条指令，下一轮替换编号。

> Read prompts/MacroPulse_Upgrade/00_START.md and execute only U01 using its matching prompt and linked SKILL.md files. Run all checks, push and verify both Git refs, report the rollback SHA and stop.

每步先读 checkpoint，再按表读取专项技能，最后执行 smoke 和 checkpoint。技能是随包提供的本地操作说明，可直接读取。首次选择已授权的 Git 远端、独立非部署分支和唯一 RUN 标识，全程保持不变。

| 顺序 | Prompt | 专项技能 |
|---|---|---|
| U01 | [Baseline and Recovery](U01_Baseline_and_Recovery.md) | interface data |
| U02 | [Chart and Table Reliability](U02_Chart_and_Table_Reliability.md) | interface |
| U03 | [Coverage and Date Defaults](U03_Coverage_and_Date_Defaults.md) | interface data |
| U04 | [Overview and Navigation](U04_Overview_and_Navigation.md) | interface data |
| U04.1 | [Chart Display Modes](U04_1_Chart_Display_Modes.md) | interface data |
| U05 | [Comparison Controls and Charts](U05_Comparison_Controls_and_Charts.md) | interface data |
| U06 | [Indexed Comparison](U06_Indexed_Comparison.md) | statistics data interface |
| U07 | [Research Lab and Alignment](U07_Research_Lab_and_Alignment.md) | statistics data interface |
| U08 | [Regression and Period Comparison](U08_Regression_and_Period_Comparison.md) | statistics data interface |
| U09 | [Revision Explorer](U09_Revision_Explorer.md) | data statistics interface |
| U10 | [Historical Replay and Releases](U10_Historical_Replay_and_Releases.md) | data interface |
| U11 | [Evidence Linked AI Briefing](U11_Evidence_Linked_AI_Briefing.md) | briefing data interface |
| U12 | [Integration and Rollback Rehearsal](U12_Integration_and_Rollback_Rehearsal.md) | interface data statistics briefing |

## 交接与回退

每步返回单元编号、实际修改、测试结果、证据路径、分支、远端 SHA、已核验标签、上一稳定 SHA、限制和下一步。推送失败保留当前提交，核对后仅补推缺失引用。

只查看旧版可用 git worktree add --detach ../mp-review <已验证的旧SHA>。恢复共享分支需另行授权，建立恢复分支，按从新到旧顺序 revert 目标之后的提交，重新测试并推送审核。代码回退不会恢复外部数据库。
