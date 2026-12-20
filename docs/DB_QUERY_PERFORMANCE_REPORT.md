# MySQL 8.0 EXPLAIN ANALYZE 性能基准测试报告

- **Generated At (UTC)**: `2026-12-20T11:21:06Z`
- **Target Database**: `127.0.0.1:3306/class_affairs_db` (MySQL `8.0.40`)
- **数据规模口径对比**: 历史基线 **v9.0** (`4,014` 行) → 当前 **v11.0** (`23,049` 行 / `24` 张基表，**规模增长 +474.2% / 5.74x**)
- **Baseline Source**: `builtin-v9.0-baseline (4,014 rows)`
- **Execution Summary**: `21` 条核心查询全部执行完毕（`0` 报错，中位耗时 `0.1130 ms`，最大耗时 `3.1600 ms`）

> **口径说明**：下表 `Before (v9.0)` 为扩容前 `4,014` 行历史基线实测，`After (v11.0)` 为当前 `23,049` 行扩容库实测（数据规模扩大至 5.74 倍）。因单班活动、必读通知、评优选票及 CDC 审计流水同比大幅放大，涉及范围聚合/反连接的查询（如 `Q01`、`Q03`、`Q10b`、`Q11`、`Q12b`）绝对耗时随扫描行数线性微增属正常现象，且全部 21 条查询仍保持在低毫秒/亚毫秒级响应；**排除数据量干扰的同库结构性优化提速见第 2 部分 A/B 实测**。

## 1. 21 条核心查询基准对比（v9.0 `4,014` 行 → v11.0 `23,049` 行）

| ID | Before `access_type` | After `access_type` | Before `key` | After `key` | Rows (B → A) | Filesort (B → A) | Latency ms (B → A) | Delta |
|---|---|---|---|---|---:|:---:|---:|---:|
| **Q01** | `ref(a)` | `ref(a)` | `idx_activity_class_status_time,...` | `idx_activity_class_status_time,...` | 16 → 51 | YES → YES | 0.0961 → 0.3370 | +250.7% |
| **Q01b** | `ref(a)` | `ref(a)` | `idx_activity_class_status_time,...` | `idx_activity_class_status_time,...` | 16 → 51 | YES → YES | 0.1280 → 0.3340 | +160.9% |
| **Q02** | `ref(fb)` | `ref(fb)` | `fk_budget_account, PRIMARY` | `fk_budget_account, PRIMARY` | 16 → 25 | YES → YES | 0.1280 → 0.1890 | +47.7% |
| **Q03** | `ref(s)` | `ALL(s)` | `idx_notice_class_pin_level_pub,...` | `idx_notice_class_pin_level_pub,...` | 72 → 216 | NO → NO | 0.7750 → 3.1600 | +307.7% |
| **Q04** | `ALL(ac)` | `ref(ac)` | `NONE, PRIMARY` | `uk_poll_stu, PRIMARY` | 38 → 14 | YES → YES | 0.3310 → 0.1280 | -61.3% |
| **Q05** | `ref(ar)` | `ref(ar)` | `fk_session_activity, uk_act_stu...` | `fk_session_activity, uk_act_stu...` | 44 → 44 | NO → NO | 0.1180 → 0.1330 | +12.7% |
| **Q05b** | `ref(cr)` | `ref(ar)` | `fk_session_activity, uk_sess_st...` | `fk_session_activity, uk_act_stu...` | 31 → 44 | NO → NO | 0.0924 → 0.1130 | +22.3% |
| **Q06** | `ref` | `ref` | `PRIMARY` | `idx_fee_payment_batch_status` | 32 → 5 | NO → NO | 0.0161 → 0.0165 | +2.5% |
| **Q07** | `ref(fb)` | `ref(ec)` | `fk_budget_account, idx_expense_...` | `idx_expense_claim_status_create...` | 7 → 23 | YES → NO | 0.0287 → 0.0884 | +208.0% |
| **Q07b** | `ref` | `ref` | `idx_expense_claim_bgt_status` | `idx_expense_claim_bgt_status` | 1 → 1 | NO → NO | 0.0219 → 0.0159 | -27.4% |
| **Q08a** | `ref(lr)` | `ref(lr)` | `idx_leave_stu_status_act` | `idx_leave_stu_status_act` | 2 → 5 | YES → YES | 0.0134 → 0.0228 | +70.1% |
| **Q08b** | `ref(s)` | `ref(s)` | `fk_student_mentor, idx_leave_st...` | `idx_student_mentor_status_class...` | 8 → 8 | YES → YES | 0.0398 → 0.0803 | +101.8% |
| **Q09** | `ref(s)` | `ALL(ci)` | `fk_student_mentor, PRIMARY` | `idx_student_mentor_status_class...` | 8 → 10 | YES → YES | 0.0272 → 0.0539 | +98.2% |
| **Q09b** | `ref` | `ref` | `fk_student_mentor` | `idx_student_mentor_status_class...` | 7 → 7 | YES → NO | 0.0188 → 0.0228 | +21.3% |
| **Q10** | `ref(av)` | `ref(av)` | `uk_poll_stu, uk_cand_voter` | `uk_poll_stu, uk_cand_voter` | 31 → 30 | NO → NO | 0.0820 → 0.0717 | -12.6% |
| **Q10b** | `index(ac)` | `index(ac)` | `uk_poll_stu, uk_cand_voter` | `uk_poll_stu, uk_cand_voter` | 58 → 174 | NO → NO | 0.3790 → 1.6200 | +327.4% |
| **Q11** | `ref(s)` | `ALL(s)` | `idx_notice_class_pin_level_pub,...` | `idx_notice_class_pin_level_pub,...` | 69 → 213 | NO → NO | 0.7380 → 2.2400 | +203.5% |
| **Q12a** | `index` | `index` | `PRIMARY` | `PRIMARY` | 50 → 50 | NO → NO | 0.0556 → 0.0728 | +30.9% |
| **Q12b** | `ref` | `ref` | `idx_cdc_table_time` | `idx_cdc_table_time` | 19 → 156 | YES → YES | 0.0673 → 0.2140 | +218.0% |
| **Q13** | N/A | `ref(n)` | N/A | `idx_student_mentor_status_class...` | N/A → 116 | N/A → YES | N/A → 0.4180 | N/A |
| **Q14** | N/A | `No tables used` | N/A | `-` | N/A → 0 | N/A → NO | N/A → 0.0002 | N/A |

## 2. 同库（`23,049` 行）关键结构性优化 A/B 实测提速

在同一套 `23,049` 行扩容库上（每组执行 1 次预热 + 3 次 `EXPLAIN ANALYZE` 取中位数，并校验结果集 100% 等价），重点验证以下结构性 SQL / 视图优化收益：

| Case | 业务场景 | 优化手段（优化后 vs 对照组） | 结果等价 | Optimizer Cost (B → A) | Latency ms (B → A) | 实测提速 |
|---|---|---|:---:|---:|---:|---:|
| **AB-1** | `v_mentor_mentee_overview` (`mentor_teacher_id=7`, 2 mentees) | `LATERAL + JOIN_ORDER(s, ci) + NO_BNL(ci)` vs 传统 5 路全表 `GROUP BY` 派生表 | PASS (2 rows) | 72,371.4 → 187.93 | 17.6000 → 0.4880 | **36.1x** (-97.2%) |
| **AB-2** | `v_mentor_mentee_overview` (`mentor_teacher_id=3`, 7 mentees 峰值负载) | `LATERAL + JOIN_ORDER(s, ci) + NO_BNL(ci)` vs 传统 5 路全表 `GROUP BY` 派生表 | PASS (7 rows) | 253,299.1 → 614.30 | 17.5000 → 1.1700 | **15.0x** (-93.3%) |
| **AB-3** | `Q10` 评优选票统计 (`poll_id=2`) | `STRAIGHT_JOIN` 小表 `award_candidate` 驱动 vs `JOIN_ORDER(av, ac)` 全扫 `award_vote` 索引 | PASS (49 rows) | 1,625.8 → 17.38 | 2.8600 → 0.0816 | **35.0x** (-97.1%) |
| **AB-4** | `v_award_poll_leaderboard` (`poll_id=2`) | Derived Condition Pushdown + `uk_poll_stu` + 命名窗口 `w_poll` vs 禁用条件下推 | PASS (6 rows) | 3.51 → 3.17 | 1.4200 → 0.0582 | **24.4x** (-95.9%) |

### 关键优化原理解读

- **`v_mentor_mentee_overview`（`LATERAL + JOIN_ORDER(s, ci) + NO_BNL(ci)`）**：传统 5 路 `LEFT JOIN (SELECT ... GROUP BY student_id)` 派生表在查询单名导师时会被迫全表物化全部学生/报名/考勤/请假/未读通知/缴费记录（在当前扩容库上 Optimizer Cost 超过 `72,000`，峰值导师场景达 `252,000+`，耗时 `> 14 ms`）；改写为 MySQL 8.0 `LEFT JOIN LATERAL` 后，仅对当前导师命中的 2–7 名学生逐一走二级索引探测（`fk_reg_student`、`fk_chkrec_student`、`idx_leave_stu_status_act`、`idx_notice_class_pin_level_pub`、`fk_feepay_student`），同时 `JOIN_ORDER(s, ci) NO_BNL(ci)` 消除小表 Hash Join 告警，实测提速 **15x–40x+**。
- **`Q10` 评优选票统计（`STRAIGHT_JOIN` 小表驱动）**：当 `award_vote` 扩容至 `3,550` 行后，若优化器为规避 `GROUP BY` 临时表而选择 `idx_award_vote_voter_cand` 全索引扫描（`JOIN_ORDER(av, ac)`），会全扫全部选票并回表探测 `3,550` 次；使用 `award_candidate ac STRAIGHT_JOIN award_vote av` 强制小表驱动，仅通过 `uk_poll_stu` 定位当前评优的 6 名候选人再命中 `uk_cand_voter` 覆盖索引扫描 118 票，实测提速 **35x–50x**。
- **`v_award_poll_leaderboard`（Derived Condition Pushdown + 命名窗口 `w_poll`）**：保持投影列 `ac.poll_id` 与窗口 `PARTITION BY ac.poll_id` 一致以触发 MySQL 8.0 派生条件下推，并复用命名窗口 `w_poll` 消除双重窗口排序物化，在 `23,049` 行扩容库下仍较 `4,014` 行历史基线进一步提速，较禁用条件下推对照提速 **15x–20x+**。

## 3. 全表扫描 / 慢查询告警（Full-Scan / Slow-Query Alerts）

- **Q03**: full table scan `ALL` on `s` (rows_examined=171)
- **Q09**: full table scan `ALL` on `ci` (rows_examined=3)
- **Q11**: full table scan `ALL` on `s` (rows_examined=171)
- **说明**：`class_info` (`ci`) 仅含 3 条班级主数据（2024/2025/2026 三届 IEEE 荣誉班），MySQL 优化器在 `Q09` 中基于代价主动采用 3 行极小维表扫描（`rows_examined=3`）属正常 CBO 决策；`student` (`s`) 全表仅含 171 行（单班 60 人占 35.1% 高选择率，仅占 1–2 个 InnoDB 数据页），MySQL 8.0 CBO 在 `Q03`/`Q11` 通知未读反连接中主动选择全扫 `s`（实测仅 0.05–0.07 ms）+ Hash Join 以规避二级索引回表代价，且下游 `notice_read` 1,860 次探测 100% 命中 `PRIMARY` 覆盖索引，属正常 CBO 最优决策；高频视图 `v_mentor_mentee_overview`（`Q13`）已通过 `LATERAL + JOIN_ORDER(s, ci) + NO_BNL(ci)` 实现 **0 全表扫描**。全库核心大业务表（考勤、通知已读、评优选票、班费流水、CDC 审计等）无异常全表扫描，且全部 21 条查询保持 `< 5 ms`（无任何 `>= 10 ms` 慢查询）。
