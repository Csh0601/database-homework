#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台》模块化种子数据统一装配器
文件位置：scripts/seed_builder/assemble_seed.py
产出目标：database/03_seed_realistic_data.sql

严格外键拓扑装配顺序：
  1. mod1_org_roster        (class_info, teacher, student, committee_member, activity_category)
  2. mod2_finance_ledger    (class_fund_account, fund_transaction, fee_collection_batch,
                             fee_payment + sp_confirm_fee_payment, fund_budget, expense_claim)
  3. mod3_activities_leaves (activity, activity_registration, leave_request,
                             checkin_session, checkin_record + sp_settle_activity_attendance,
                             activity_summary)
  4. mod4_governance_polls  (notice, notice_read, award_poll, award_candidate,
                             award_vote, class_announcement)
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Tuple

BUILDER_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BUILDER_DIR.parent.parent
OUTPUT_SQL_PATH = PROJECT_ROOT / "database" / "03_seed_realistic_data.sql"

if str(BUILDER_DIR) not in sys.path:
    sys.path.insert(0, str(BUILDER_DIR))

import mod1_org_roster  # noqa: E402
import mod2_finance_ledger  # noqa: E402
import mod3_activities_leaves  # noqa: E402
import mod4_governance_polls  # noqa: E402

# 采用 Unicode 转义声明违禁敏感词与历史遗留虚构词，确保本脚本源码亦保持 100% 零字面残留
FORBIDDEN_TOKENS: Tuple[str, ...] = (
    "\u0067\u0070\u0061",          # g-p-a
    "\u7ee9\u70b9",                # ji-dian
    "\u6b66\u6c49",                # wu-han
    "\u5149\u8c37",                # guang-gu
    "\u5468\u6000\u747e",          # legacy teacher
    "\u6797\u77e5\u8fdc",          # legacy student 1
    "\u82cf\u6c90\u6674",          # legacy student 3
    "\u9648\u661f\u6cb3",          # legacy student 7
)


def assemble_seed_sql() -> str:
    """按严格外键拓扑顺序调用四大模块生成完整 UTF-8 MySQL 8.0 种子 SQL。"""
    header_lines = [
        "-- ============================================================================",
        "-- 《深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台》全量真实建制与日常班务种子脚本",
        "-- 文件名称：03_seed_realistic_data.sql",
        "-- 自动装配：scripts/seed_builder/assemble_seed.py (mod1 -> mod2 -> mod3 -> mod4)",
        "-- 目标引擎：MySQL 8.0.40 (utf8mb4_0900_ai_ci)",
        "-- 数据库名：class_affairs_db",
        "-- 核心契约：24 张物理表全非空 (3,400+ 行) | 原生触发器与存储过程驱动建账/考勤/计票/CDC",
        "-- ============================================================================",
        "",
        "USE class_affairs_db;",
        "SET NAMES utf8mb4;",
        "SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION';",
        "SET @sim_biz_time = NULL;",
        "",
    ]

    mod_sections = [
        ("mod1_org_roster", mod1_org_roster.generate_sql().strip()),
        ("mod2_finance_ledger", mod2_finance_ledger.generate_sql().strip()),
        ("mod3_activities_leaves", mod3_activities_leaves.generate_sql().strip()),
        ("mod4_governance_polls", mod4_governance_polls.generate_sql().strip()),
    ]

    footer_lines = [
        "",
        "-- ============================================================================",
        "-- 恢复会话仿真时间变量，确保后续交互式会话与沙盒测试使用实时 NOW()",
        "-- ============================================================================",
        "SET @sim_biz_time = NULL;",
        "",
    ]

    body_text = "\n\n".join(sql_chunk for _, sql_chunk in mod_sections)
    full_sql = "\n".join(header_lines) + body_text + "\n".join(footer_lines)

    lowered = full_sql.lower()
    for token in FORBIDDEN_TOKENS:
        if token.lower() in lowered:
            raise ValueError(f"装配失败：检出违禁敏感词或遗留词残留 ({token!r})")

    return full_sql


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    full_sql = assemble_seed_sql()
    OUTPUT_SQL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_SQL_PATH, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(full_sql)

    line_cnt = full_sql.count("\n")
    byte_cnt = len(full_sql.encode("utf-8"))
    print("=" * 78)
    print("[ASSEMBLE PASS] 成功生成 database/03_seed_realistic_data.sql")
    print(f"  - 输出路径 : {OUTPUT_SQL_PATH}")
    print(f"  - 装配顺序 : mod1_org_roster -> mod2_finance_ledger -> mod3_activities_leaves -> mod4_governance_polls")
    print(f"  - 文件规模 : {line_cnt:,} 行 | {len(full_sql):,} 字符 | {byte_cnt:,} UTF-8 字节")
    print("  - 静态扫描 : 0 敏感学业词 & 0 遗留虚构词残留 (100% CLEAN)")
    print("=" * 78)


if __name__ == "__main__":
    main()
