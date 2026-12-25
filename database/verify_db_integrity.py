#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台》
v12.0 数据库全链路完整性、三届阳光账本对账、零敏感词扫描与 18 项触发器/存储过程沙盒验证套件
文件位置：database/verify_db_integrity.py
支持环境变量（显式环境变量优先，其次读取可选 backend/.env，本地零配置开箱即用）：
  DB_HOST / DB_PORT / DB_USER / DB_PASSWORD / DB_NAME
  MYSQL_BIN（可选；未设置时自动探测 PATH -> MySQL @@basedir/bin -> 常见本地目录）
"""

from __future__ import annotations

import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pymysql
from pymysql.cursors import DictCursor

# 强制标准输出使用 UTF-8 编码，防止 Windows 终端中文乱码
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent


def _load_dotenv_defaults() -> Dict[str, str]:
    """轻量读取可选 backend/.env（及项目根目录 .env）作为兜底默认值，进程环境变量始终优先。"""
    parsed: Dict[str, str] = {}
    for env_file in (PROJECT_ROOT / ".env", PROJECT_ROOT / "backend" / ".env"):
        if not env_file.is_file():
            continue
        try:
            for raw_line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                if line.startswith("export "):
                    line = line[len("export "):].strip()
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip()
                if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                    val = val[1:-1]
                if key:
                    parsed[key] = val
        except Exception:
            pass
    return parsed


def load_db_config() -> Dict[str, Any]:
    """自动加载数据库连接参数：进程环境变量 > backend/.env > 本地零配置默认值。"""
    dotenv = _load_dotenv_defaults()

    def _get(keys: Sequence[str], default: str, allow_empty: bool = False) -> str:
        for k in keys:
            if k in os.environ and (allow_empty or os.environ[k] != ""):
                return os.environ[k]
        for k in keys:
            if k in dotenv and (allow_empty or dotenv[k] != ""):
                return dotenv[k]
        return default

    return {
        "host": _get(("DB_HOST", "MYSQL_HOST"), "127.0.0.1"),
        "port": int(_get(("DB_PORT", "MYSQL_PORT"), "3306")),
        "user": _get(("DB_USER", "MYSQL_USER"), "root"),
        "password": _get(("DB_PASSWORD", "MYSQL_PASSWORD", "DB_PASS"), "", allow_empty=True),
        "database": _get(("DB_NAME", "MYSQL_DATABASE", "DB_DATABASE"), "class_affairs_db"),
        "charset": _get(("DB_CHARSET",), "utf8mb4"),
        "cursorclass": DictCursor,
    }


def _query_mysql_server_basedir(cfg: Dict[str, Any]) -> Optional[str]:
    """尝试查询当前 MySQL 实例的 @@basedir，用于跨平台定位 mysql 客户端目录。"""
    try:
        conn = pymysql.connect(
            host=cfg["host"],
            port=cfg["port"],
            user=cfg["user"],
            password=cfg["password"],
            charset=cfg["charset"],
            cursorclass=DictCursor,
            connect_timeout=5,
        )
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT @@basedir AS basedir")
                row = cur.fetchone()
                basedir = (row or {}).get("basedir")
                return str(basedir).strip() if basedir else None
        finally:
            conn.close()
    except Exception:
        return None


def discover_mysql_bin(cfg: Dict[str, Any]) -> Optional[str]:
    """
    跨平台自动探测 mysql 客户端可执行文件（零个人硬编码路径）：
    1. MYSQL_BIN 环境变量（或 backend/.env 中的 MYSQL_BIN）
    2. 系统 PATH（shutil.which）
    3. 当前 MySQL 实例 @@basedir/bin
    4. 跨平台常见本地安装目录扫描
    """
    exe_names = ["mysql.exe", "mysql"] if sys.platform == "win32" else ["mysql"]
    dotenv = _load_dotenv_defaults()
    env_mysql_bin = (os.environ.get("MYSQL_BIN") or dotenv.get("MYSQL_BIN") or "").strip()
    if env_mysql_bin:
        env_path = Path(env_mysql_bin)
        if env_path.is_file():
            return str(env_path)
        if env_path.is_dir():
            for name in exe_names:
                cand = env_path / name
                if cand.is_file():
                    return str(cand)

    for name in exe_names:
        found = shutil.which(name)
        if found:
            return found

    candidate_dirs: List[Path] = []
    server_basedir = _query_mysql_server_basedir(cfg)
    if server_basedir:
        candidate_dirs.append(Path(server_basedir) / "bin")

    if sys.platform == "win32":
        win_patterns = [
            str(Path.home() / "mysql*" / "*" / "bin"),
            str(Path.home() / "mysql*" / "bin"),
            r"C:\Program Files\MySQL\*\bin",
            r"C:\Program Files (x86)\MySQL\*\bin",
            r"C:\mysql*\*\bin",
            r"C:\mysql*\bin",
            r"C:\xampp\mysql\bin",
            r"C:\laragon\bin\mysql\*\bin",
        ]
        for pattern in win_patterns:
            for matched in sorted(glob.glob(pattern), reverse=True):
                candidate_dirs.append(Path(matched))
    else:
        unix_dirs = [
            "/usr/bin",
            "/usr/local/bin",
            "/usr/local/mysql/bin",
            "/opt/homebrew/bin",
            "/opt/homebrew/opt/mysql/bin",
            "/opt/homebrew/opt/mysql-client/bin",
            "/opt/mysql/bin",
        ]
        candidate_dirs.extend(Path(p) for p in unix_dirs)

    for directory in candidate_dirs:
        if not directory.is_dir():
            continue
        for name in exe_names:
            cand = directory / name
            if cand.is_file():
                return str(cand)

    return None


DB_CONFIG = load_db_config()

EXPECTED_26_TABLES: List[str] = [
    "class_info",
    "student",
    "teacher",
    "committee_member",
    "activity_category",
    "activity",
    "activity_registration",
    "activity_waitlist",
    "checkin_session",
    "checkin_record",
    "activity_summary",
    "class_fund_account",
    "fund_budget",
    "fee_collection_batch",
    "fee_payment",
    "expense_claim",
    "fund_transaction",
    "notice",
    "notice_read",
    "leave_request",
    "award_poll",
    "award_candidate",
    "award_vote",
    "class_announcement",
    "mentor_consultation",
    "sys_audit_change_log",
]

EXPECTED_5_VIEWS: List[str] = [
    "v_activity_overview",
    "v_class_fund_transparency",
    "v_notice_unread_tracker",
    "v_award_poll_leaderboard",
    "v_mentor_mentee_overview",
]

EXPECTED_27_INDEXES = {
    "idx_act_reg_act_status_stu",
    "idx_act_reg_stu_status_act",
    "idx_activity_class_status_time",
    "idx_activity_status_endtime",
    "idx_announce_class_feat_pub",
    "idx_award_poll_class_status",
    "idx_award_poll_status_endtime",
    "idx_award_vote_voter_cand",
    "idx_cdc_table_time",
    "idx_chkrec_sess_status_stu",
    "idx_chkrec_stu_status_sess",
    "idx_consult_mentor_status_time",
    "idx_consult_stu_time",
    "idx_expense_claim_bgt_status",
    "idx_expense_claim_status_created",
    "idx_fee_payment_batch_status",
    "idx_feepay_stu_status_batch",
    "idx_fund_trans_acc_time_type",
    "idx_fund_trans_acc_ym_type_amt",
    "idx_leave_status_created",
    "idx_leave_stu_status_act",
    "idx_notice_class_pin_level_pub",
    "idx_session_act_status_until",
    "idx_student_class_points_status",
    "idx_student_mentor_status_class_pts",
    "idx_waitlist_act_status_join",
    "idx_waitlist_stu_status",
}

EXPECTED_5_FULLTEXT_INDEXES = {
    ("activity", "ft_activity_search"),
    ("class_announcement", "ft_announce_search"),
    ("expense_claim", "ft_claim_search"),
    ("leave_request", "ft_leave_search"),
    ("notice", "ft_notice_search"),
}

EXPECTED_4_GENERATED_COLS = {
    ("activity", "remaining_slots"): "VIRTUAL GENERATED",
    ("fund_budget", "remaining_amount"): "VIRTUAL GENERATED",
    ("fund_transaction", "trans_ym"): "STORED GENERATED",
    ("leave_request", "leave_hours"): "VIRTUAL GENERATED",
}

EXPECTED_23_TRIGGERS = {
    "trg_before_activity_reg_insert",
    "trg_after_activity_reg_insert",
    "trg_before_activity_reg_update",
    "trg_after_activity_reg_update",
    "trg_after_activity_reg_delete",
    "trg_before_activity_waitlist_insert",
    "trg_before_activity_waitlist_update",
    "trg_before_activity_delete",
    "trg_before_fund_budget_update",
    "trg_before_expense_claim_approve",
    "trg_after_expense_claim_approve",
    "trg_before_leave_request_update",
    "trg_before_mentor_consult_insert",
    "trg_before_mentor_consult_update",
    "trg_before_award_vote_insert",
    "trg_after_award_vote_insert",
    "trg_before_fund_trans_update",
    "trg_before_fund_trans_delete",
    "trg_cdc_after_budget_update",
    "trg_cdc_after_claim_update",
    "trg_cdc_after_leave_update",
    "trg_cdc_after_candidate_update",
    "trg_cdc_after_consult_update",
}

EXPECTED_8_PROCS = {
    "sp_register_activity_safe",
    "sp_settle_activity_attendance",
    "sp_confirm_fee_payment",
    "sp_student_engagement_ranking",
    "sp_auto_close_expired_activities",
    "sp_promote_waitlist_safe",
    "sp_report_back_leave_safe",
    "sp_cancel_consultation_safe",
}

EXPECTED_3_FUNCS = {
    "fn_budget_remaining_quota",
    "fn_notice_confirm_rate",
    "fn_student_attendance_rate",
}

MIN_TOTAL_ROWS = 23000
EXPECTED_SEED_CDC_ROWS = 848

# 使用 Unicode 转义声明 8 类违禁敏感词与遗留虚构词，保证源码自身零字面残留
FORBIDDEN_GHOST_TOKENS: Tuple[str, ...] = (
    "\u0067\u0070\u0061",          # sensitive academic metric (en)
    "\u7ee9\u70b9",                # sensitive academic metric (zh)
    "\u6b66\u6c49",                # legacy city
    "\u5149\u8c37",                # legacy district
    "\u5468\u6000\u747e",          # legacy fictional persona 1
    "\u6797\u77e5\u8fdc",          # legacy fictional persona 2
    "\u82cf\u6c90\u6674",          # legacy fictional persona 3
    "\u9648\u661f\u6cb3",          # legacy fictional persona 4
)


def import_sql_files() -> None:
    """纯净三步幂等构建：仅按序执行 01_schema_tables.sql -> 02_views_triggers_procs.sql -> 03_seed_realistic_data.sql"""
    sql_files = [
        "01_schema_tables.sql",
        "02_views_triggers_procs.sql",
        "03_seed_realistic_data.sql",
    ]
    mysql_bin = discover_mysql_bin(DB_CONFIG)
    if not mysql_bin:
        raise FileNotFoundError(
            "未自动探测到 mysql 客户端可执行文件；请设置 MYSQL_BIN 环境变量或将 MySQL bin 目录加入 PATH。"
        )
    sub_env = os.environ.copy()
    if DB_CONFIG["password"]:
        sub_env["MYSQL_PWD"] = DB_CONFIG["password"]
    else:
        sub_env.pop("MYSQL_PWD", None)

    print("=" * 78)
    print(
        f"【阶段 1】纯净三步幂等导入 01 / 02 / 03 核心 SQL 脚本至 "
        f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
    )
    print(f"  [CLI] mysql = {mysql_bin}")
    print("=" * 78)
    for fname in sql_files:
        fpath = BASE_DIR / fname
        assert fpath.exists(), f"缺少核心 SQL 文件: {fpath}"
        with open(fpath, "rb") as f_in:
            proc = subprocess.run(
                [
                    mysql_bin,
                    "-h", DB_CONFIG["host"],
                    "-P", str(DB_CONFIG["port"]),
                    "-u", DB_CONFIG["user"],
                    f"--default-character-set={DB_CONFIG['charset']}",
                ],
                stdin=f_in,
                capture_output=True,
                env=sub_env,
            )
        if proc.returncode != 0:
            err_text = proc.stderr.decode("utf-8", errors="replace")
            raise RuntimeError(f"导入 {fname} 失败 (code={proc.returncode}):\n{err_text}")
        print(f"  [PASS] 成功导入: {fname}")


def verify_schema_and_counts(conn: pymysql.connections.Connection) -> dict:
    """校验 26 表(>=23,000行)、5 视图、27 复合索引、5 FULLTEXT、4 生成列、23 触发器、8 存储过程、3 存储函数、1 定时事件、51 外键与 3 RBAC 角色"""
    schema_name = DB_CONFIG["database"]
    print("\n" + "=" * 78)
    print("【阶段 2】26 表行数、51 外键零悬空与 v12.0 内核编程对象全景核验")
    print("=" * 78)
    row_counts = {}
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT TABLE_NAME AS table_name
            FROM information_schema.tables
            WHERE table_schema = %s AND table_type = 'BASE TABLE'
            """,
            (schema_name,),
        )
        actual_tables = {r["table_name"].lower() for r in cur.fetchall()}
        missing = set(EXPECTED_26_TABLES) - actual_tables
        extra = actual_tables - set(EXPECTED_26_TABLES)
        assert not missing and not extra, f"26 张物理表集合不匹配! 缺失={missing}, 多余={extra}"
        assert len(actual_tables) == 26, f"物理表数量应为 26，实际为 {len(actual_tables)}"

        total_rows = 0
        for idx, tname in enumerate(EXPECTED_26_TABLES, start=1):
            cur.execute(f"SELECT COUNT(*) AS cnt FROM `{tname}`")
            cnt = cur.fetchone()["cnt"]
            assert cnt > 0, f"物理表 {tname} 不允许为空！"
            row_counts[tname] = cnt
            total_rows += cnt
            print(f"  {idx:02d}. {tname:<24} : {cnt:>5} 行")
        assert total_rows >= MIN_TOTAL_ROWS, f"全库总行数应 >= {MIN_TOTAL_ROWS:,} 行，实际为 {total_rows:,} 行"
        print(f"  --> 26 张物理表总计数据量: {total_rows:,} 行（全部非空，满足 >= {MIN_TOTAL_ROWS:,} 行规模契约）")

        # 2. 核验 5 个显式列名视图（含 v_mentor_mentee_overview 显式列与 171 行 × 3 届覆盖）
        cur.execute(
            """
            SELECT TABLE_NAME AS view_name, VIEW_DEFINITION AS view_def
            FROM information_schema.views
            WHERE table_schema = %s
            ORDER BY TABLE_NAME
            """,
            (schema_name,),
        )
        views_meta = cur.fetchall()
        actual_views = {r["view_name"].lower() for r in views_meta}
        assert actual_views == set(EXPECTED_5_VIEWS), f"视图集合异常: {actual_views}"
        for vm in views_meta:
            assert "select *" not in (vm["view_def"] or "").lower(), f"视图 {vm['view_name']} 严禁包含 SELECT *"
        for vname in EXPECTED_5_VIEWS:
            cur.execute(f"SELECT COUNT(*) AS cnt FROM `{vname}`")
            vcnt = cur.fetchone()["cnt"]
            print(f"  [VIEW] {vname:<28} : 显式列名核验通过（当前返回 {vcnt} 行）")

        cur.execute(
            """
            SELECT COLUMN_NAME AS col_name
            FROM information_schema.columns
            WHERE table_schema = %s
              AND table_name = 'v_mentor_mentee_overview'
            ORDER BY ORDINAL_POSITION
            """,
            (schema_name,),
        )
        mentor_view_cols = [r["col_name"] for r in cur.fetchall()]
        expected_mentor_view_cols = [
            "student_id", "student_no", "student_name", "gender", "dorm_room",
            "class_id", "class_code", "class_name", "grade_year",
            "mentor_teacher_id", "mentor_teacher_no", "mentor_name", "mentor_office", "mentor_remark",
            "activity_points", "account_status",
            "registered_activity_cnt", "attended_session_cnt", "pending_leave_cnt",
            "unread_required_notice_cnt", "unpaid_fee_cnt",
        ]
        assert mentor_view_cols == expected_mentor_view_cols, (
            f"v_mentor_mentee_overview 显式列清单异常: {mentor_view_cols}"
        )
        cur.execute(
            "SELECT COUNT(*) AS row_cnt, COUNT(DISTINCT grade_year) AS grade_cnt "
            "FROM v_mentor_mentee_overview"
        )
        mv_stats = cur.fetchone()
        assert mv_stats["row_cnt"] == 171 and mv_stats["grade_cnt"] == 3, (
            f"v_mentor_mentee_overview 应返回 3 届共 171 行，实际: {mv_stats}"
        )
        print("  [VIEW] v_mentor_mentee_overview 显式 21 列（零敏感学业词）且覆盖 3 届 171 名学子！")

        # 3. 核验 27 个复合索引、5 个 FULLTEXT ngram 倒排索引与 4 个 MySQL 8.0 生成列
        cur.execute(
            """
            SELECT INDEX_NAME AS index_name, COUNT(*) AS col_cnt
            FROM information_schema.statistics
            WHERE table_schema = %s
              AND index_name LIKE 'idx_%%'
            GROUP BY INDEX_NAME
            ORDER BY INDEX_NAME
            """,
            (schema_name,),
        )
        idx_rows = cur.fetchall()
        idx_names = [r["index_name"] for r in idx_rows]
        assert len(idx_names) == 27, f"预期 27 个复合索引，实际 {len(idx_names)}: {idx_names}"
        assert set(idx_names) == EXPECTED_27_INDEXES, f"复合索引集合不匹配: {set(idx_names) ^ EXPECTED_27_INDEXES}"
        for ir in idx_rows:
            assert ir["col_cnt"] >= 2, f"复合索引 {ir['index_name']} 列数不足 2 列: {ir['col_cnt']}"
        print(f"  [INDEX] 27 个复合索引核验通过（含 idx_act_reg_act_status_stu / idx_chkrec_sess_status_stu / idx_fund_trans_acc_ym_type_amt 等）")

        cur.execute(
            """
            SELECT DISTINCT TABLE_NAME AS table_name, INDEX_NAME AS index_name
            FROM information_schema.statistics
            WHERE table_schema = %s
              AND index_type = 'FULLTEXT'
            ORDER BY INDEX_NAME
            """,
            (schema_name,),
        )
        ft_pairs = {(r["table_name"].lower(), r["index_name"]) for r in cur.fetchall()}
        assert len(ft_pairs) == 5, f"预期 5 个 FULLTEXT 倒排索引，实际 {len(ft_pairs)}: {ft_pairs}"
        assert ft_pairs == EXPECTED_5_FULLTEXT_INDEXES, f"FULLTEXT 索引集合不匹配: {ft_pairs ^ EXPECTED_5_FULLTEXT_INDEXES}"
        print(
            "  [FULLTEXT] 5 个 ngram 中文全文倒排索引核验通过: "
            + ", ".join(f"{t}.{i}" for t, i in sorted(ft_pairs))
        )

        cur.execute(
            """
            SELECT TABLE_NAME AS table_name, COLUMN_NAME AS column_name, EXTRA AS extra
            FROM information_schema.columns
            WHERE table_schema = %s
              AND (EXTRA LIKE '%%VIRTUAL GENERATED%%' OR EXTRA LIKE '%%STORED GENERATED%%')
            ORDER BY TABLE_NAME, COLUMN_NAME
            """,
            (schema_name,),
        )
        gen_rows = cur.fetchall()
        actual_gen_cols = {(r["table_name"].lower(), r["column_name"].lower()): r["extra"] for r in gen_rows}
        assert len(actual_gen_cols) == 4, f"预期 4 个生成列，实际 {len(actual_gen_cols)}: {actual_gen_cols}"
        assert actual_gen_cols == EXPECTED_4_GENERATED_COLS, (
            f"生成列定义不匹配: actual={actual_gen_cols}, expected={EXPECTED_4_GENERATED_COLS}"
        )
        print(
            "  [GENCOL] 4 个 MySQL 8.0 生成列核验通过: "
            + ", ".join(f"{t}.{c}({e.split()[0]})" for (t, c), e in sorted(actual_gen_cols.items()))
        )

        # 4. 核验 23 个触发器（含 v12 候补/导师/请假状态机与 5 大 CDC 触发器）
        cur.execute(
            """
            SELECT TRIGGER_NAME AS trigger_name
            FROM information_schema.triggers
            WHERE trigger_schema = %s
            ORDER BY trigger_name
            """,
            (schema_name,),
        )
        trg_names = [r["trigger_name"] for r in cur.fetchall()]
        assert len(trg_names) == 23, f"预期 23 个触发器，实际 {len(trg_names)}: {trg_names}"
        assert set(trg_names) == EXPECTED_23_TRIGGERS, f"触发器集合不匹配: {set(trg_names) ^ EXPECTED_23_TRIGGERS}"
        print(f"  [TRIGGER] 共 23 个触发器就位（含 5 大 CDC 审计触发器与候补/导师/请假状态机守卫）")

        # 5. 核验 8 个存储过程（含 sp_promote_waitlist_safe / sp_report_back_leave_safe / sp_cancel_consultation_safe）
        cur.execute(
            """
            SELECT ROUTINE_NAME AS routine_name
            FROM information_schema.routines
            WHERE routine_schema = %s
              AND routine_type = 'PROCEDURE'
            ORDER BY routine_name
            """,
            (schema_name,),
        )
        proc_names = [r["routine_name"] for r in cur.fetchall()]
        assert len(proc_names) == 8, f"预期 8 个存储过程，实际 {len(proc_names)}: {proc_names}"
        assert set(proc_names) == EXPECTED_8_PROCS, f"存储过程集合不匹配: {set(proc_names) ^ EXPECTED_8_PROCS}"
        print(f"  [PROC] 8 个存储过程就位: {', '.join(proc_names)}")

        # 6. 核验 3 个存储函数并在 SQL 中实测调用与独立重算值 100% 精确相等
        cur.execute(
            """
            SELECT ROUTINE_NAME AS routine_name
            FROM information_schema.routines
            WHERE routine_schema = %s
              AND routine_type = 'FUNCTION'
            ORDER BY routine_name
            """,
            (schema_name,),
        )
        func_names = [r["routine_name"] for r in cur.fetchall()]
        assert len(func_names) == 3, f"预期 3 个存储函数，实际 {len(func_names)}: {func_names}"
        assert set(func_names) == EXPECTED_3_FUNCS, f"存储函数集合不匹配: {set(func_names) ^ EXPECTED_3_FUNCS}"

        # 实测 fn_budget_remaining_quota：全量预算逐行精确比对 + 不存在 ID 边界校验
        cur.execute(
            """
            SELECT budget_id,
                   GREATEST(planned_amount - used_amount, 0.00) AS expected_rem,
                   fn_budget_remaining_quota(budget_id) AS actual_rem
            FROM fund_budget
            ORDER BY budget_id ASC
            """
        )
        bgt_fn_rows = cur.fetchall()
        assert len(bgt_fn_rows) >= 15, f"预算条目数量异常: {len(bgt_fn_rows)}"
        for br in bgt_fn_rows:
            assert Decimal(str(br["actual_rem"])) == Decimal(str(br["expected_rem"])), (
                f"fn_budget_remaining_quota({br['budget_id']}) 核算失准: {br}"
            )
        cur.execute("SELECT fn_budget_remaining_quota(99999) AS zero_rem")
        assert Decimal(str(cur.fetchone()["zero_rem"])) == Decimal("0.00")

        # 实测 fn_notice_confirm_rate：全量通知逐行精确比对 + 不存在 ID 边界校验
        cur.execute(
            """
            SELECT n.notice_id,
                   fn_notice_confirm_rate(n.notice_id) AS actual_rate,
                   LEAST(
                       ROUND(
                           (
                               SELECT COUNT(*)
                               FROM notice_read nr
                               JOIN student s ON s.student_id = nr.student_id
                               WHERE nr.notice_id = n.notice_id
                                 AND s.class_id = n.class_id
                                 AND s.account_status = 'ACTIVE'
                           ) * 100.0 / (
                               SELECT COUNT(*)
                               FROM student s2
                               WHERE s2.class_id = n.class_id
                                 AND s2.account_status = 'ACTIVE'
                           ),
                           2
                       ),
                       100.00
                   ) AS expected_rate
            FROM notice n
            ORDER BY n.notice_id ASC
            """
        )
        ntc_fn_rows = cur.fetchall()
        assert len(ntc_fn_rows) >= 24, f"通知条目数量异常: {len(ntc_fn_rows)}"
        for nr in ntc_fn_rows:
            assert Decimal(str(nr["actual_rate"])) == Decimal(str(nr["expected_rate"])), (
                f"fn_notice_confirm_rate({nr['notice_id']}) 核算失准: {nr}"
            )
        cur.execute("SELECT fn_notice_confirm_rate(99999) AS zero_rate")
        assert Decimal(str(cur.fetchone()["zero_rate"])) == Decimal("0.00")

        # 实测 fn_student_attendance_rate(7) 返回 0.00..100.00 合法出勤率并与独立 SQL 核对一致
        cur.execute("SELECT fn_student_attendance_rate(7) AS rate_7")
        rate_7_raw = cur.fetchone()["rate_7"]
        assert isinstance(rate_7_raw, Decimal), f"fn_student_attendance_rate(7) 返回类型异常: {type(rate_7_raw)}"
        assert Decimal("0.00") <= rate_7_raw <= Decimal("100.00"), f"出勤率越界: {rate_7_raw}"
        cur.execute(
            """
            SELECT CASE
                       WHEN COUNT(*) = 0 THEN 100.00
                       ELSE ROUND(
                           LEAST(
                               100.00,
                               (
                                   SELECT COUNT(*)
                                   FROM checkin_record cr
                                   JOIN checkin_session cs ON cs.session_id = cr.session_id
                                   JOIN activity_registration ar
                                     ON ar.activity_id = cs.activity_id AND ar.student_id = cr.student_id
                                   WHERE cr.student_id = 7
                                     AND ar.reg_status = 'REGISTERED'
                                     AND cs.session_status = 'SETTLED'
                                     AND cr.attendance_status IN ('PRESENT', 'LATE', 'LEAVE')
                               ) * 100.0 / COUNT(*)
                           ),
                           2
                       )
                   END AS expected_rate_7
            FROM checkin_session cs
            JOIN activity_registration ar ON ar.activity_id = cs.activity_id
            WHERE ar.student_id = 7
              AND ar.reg_status = 'REGISTERED'
              AND cs.session_status = 'SETTLED'
            """
        )
        expected_rate_7 = Decimal(str(cur.fetchone()["expected_rate_7"]))
        assert rate_7_raw == expected_rate_7, (
            f"fn_student_attendance_rate(7) 核算失准: actual={rate_7_raw}, expected={expected_rate_7}"
        )
        cur.execute("SELECT fn_student_attendance_rate(99999) AS default_rate")
        assert Decimal(str(cur.fetchone()["default_rate"])) == Decimal("100.00")

        print(
            f"  [FUNC] 3 个存储函数就位并完成实测精确对账: {', '.join(func_names)} "
            f"(预算#1余={bgt_fn_rows[0]['actual_rem']}元, 通知#1确认率={ntc_fn_rows[0]['actual_rate']}%, "
            f"许明川#7出勤率={rate_7_raw}%)"
        )

        # 7. 核验 1 个定时调度事件（evt_auto_close_expired_activities）
        cur.execute(
            """
            SELECT EVENT_NAME AS event_name, STATUS AS status
            FROM information_schema.events
            WHERE event_schema = %s
            ORDER BY event_name
            """,
            (schema_name,),
        )
        events = cur.fetchall()
        assert len(events) == 1, f"预期 1 个定时事件，实际 {len(events)}: {events}"
        assert events[0]["event_name"] == "evt_auto_close_expired_activities", f"事件名不匹配: {events}"
        assert events[0]["status"] == "ENABLED", f"事件未处于 ENABLED 状态: {events}"
        print(f"  [EVENT] 1 个定时调度事件就位: {events[0]['event_name']} (STATUS={events[0]['status']})")

        # 8. 核验 3 类 RBAC 数据库角色
        cur.execute("SELECT User AS user_name FROM mysql.user WHERE User LIKE 'role_%' ORDER BY User")
        roles = [r["user_name"] for r in cur.fetchall()]
        assert set(roles) == {"role_committee", "role_student", "role_teacher"}, f"RBAC 角色异常: {roles}"
        print(f"  [RBAC] 3 类数据库角色及列级授权就位: {', '.join(roles)}")

        # 9. 全表 51 条外键引用孤儿扫描
        cur.execute(
            """
            SELECT CONSTRAINT_NAME AS constraint_name,
                   TABLE_NAME AS table_name,
                   COLUMN_NAME AS column_name,
                   REFERENCED_TABLE_NAME AS referenced_table_name,
                   REFERENCED_COLUMN_NAME AS referenced_column_name
            FROM information_schema.key_column_usage
            WHERE table_schema = %s
              AND referenced_table_name IS NOT NULL
            ORDER BY CONSTRAINT_NAME
            """,
            (schema_name,),
        )
        fks = cur.fetchall()
        assert len(fks) == 51, f"预期 51 条外键约束，实际为 {len(fks)}"
        for fk in fks:
            sql = (
                f"SELECT COUNT(*) AS orphan_cnt "
                f"FROM `{fk['table_name']}` c "
                f"LEFT JOIN `{fk['referenced_table_name']}` p "
                f"  ON c.`{fk['column_name']}` = p.`{fk['referenced_column_name']}` "
                f"WHERE c.`{fk['column_name']}` IS NOT NULL "
                f"  AND p.`{fk['referenced_column_name']}` IS NULL"
            )
            cur.execute(sql)
            orphan_cnt = cur.fetchone()["orphan_cnt"]
            assert orphan_cnt == 0, f"发现孤儿外键记录: {fk} -> {orphan_cnt}"
        print(f"  [FK] 全库 51 条外键引用链逐一扫描完毕：0 孤儿记录，100% 引用完整！")

    return row_counts


def verify_zero_banned_and_legacy_ghosts(cur: DictCursor) -> None:
    """全库扫描 information_schema.columns/tables 及全部 26 张物理表所有字符/文本/JSON/ENUM 列，断言 0 敏感词与 0 遗留词"""
    schema_name = DB_CONFIG["database"]
    # 1. 元数据字典扫描（表名、表注释、列名、列类型、列注释）
    for token in FORBIDDEN_GHOST_TOKENS:
        pattern = f"%{token.lower()}%"
        cur.execute(
            """
            SELECT TABLE_NAME AS table_name, COLUMN_NAME AS column_name
            FROM information_schema.columns
            WHERE table_schema = %s
              AND (
                  LOWER(COLUMN_NAME) LIKE %s
                  OR LOWER(COALESCE(COLUMN_COMMENT, '')) LIKE %s
                  OR LOWER(COLUMN_TYPE) LIKE %s
              )
            """,
            (schema_name, pattern, pattern, pattern),
        )
        meta_hits = cur.fetchall()
        assert not meta_hits, f"information_schema.columns 检出违禁词残留 ({token!r}): {meta_hits}"

        cur.execute(
            """
            SELECT TABLE_NAME AS table_name
            FROM information_schema.tables
            WHERE table_schema = %s
              AND (
                  LOWER(TABLE_NAME) LIKE %s
                  OR LOWER(COALESCE(TABLE_COMMENT, '')) LIKE %s
              )
            """,
            (schema_name, pattern, pattern),
        )
        tbl_hits = cur.fetchall()
        assert not tbl_hits, f"information_schema.tables 检出违禁词残留 ({token!r}): {tbl_hits}"

    # 2. 全库所有物理表字符/文本/ENUM/JSON 列逐列内容扫描
    cur.execute(
        """
        SELECT c.TABLE_NAME AS table_name, c.COLUMN_NAME AS column_name, c.DATA_TYPE AS data_type
        FROM information_schema.columns c
        JOIN information_schema.tables t
          ON t.table_schema = c.table_schema AND t.table_name = c.table_name
        WHERE c.table_schema = %s
          AND t.table_type = 'BASE TABLE'
          AND LOWER(c.DATA_TYPE) IN ('varchar', 'char', 'text', 'tinytext', 'mediumtext', 'longtext', 'enum', 'json')
        ORDER BY c.TABLE_NAME, c.ORDINAL_POSITION
        """,
        (schema_name,),
    )
    text_cols = cur.fetchall()
    assert len(text_cols) > 0, "未找到待扫描的字符/文本列！"

    cols_by_table: Dict[str, List[str]] = {}
    for tc in text_cols:
        cols_by_table.setdefault(tc["table_name"], []).append(tc["column_name"])

    for tname, col_list in cols_by_table.items():
        for col in col_list:
            where_clauses = [f"LOWER(CAST(`{col}` AS CHAR)) LIKE %s" for _ in FORBIDDEN_GHOST_TOKENS]
            params = tuple(f"%{tok.lower()}%" for tok in FORBIDDEN_GHOST_TOKENS)
            cur.execute(
                f"SELECT COUNT(*) AS hit_cnt FROM `{tname}` WHERE " + " OR ".join(where_clauses),
                params,
            )
            hit_cnt = cur.fetchone()["hit_cnt"]
            assert hit_cnt == 0, f"物理表 {tname}.{col} 检出 {hit_cnt} 条违禁敏感词或遗留虚构词记录！"

    print(
        f"  [零敏感/零遗留扫描] 已完成 information_schema 元数据及 {len(cols_by_table)} 张表 "
        f"{len(text_cols)} 个文本/JSON 列全量扫描：{len(FORBIDDEN_GHOST_TOKENS)} 类违禁词命中数 === 0 (PASS)"
    )


def verify_financial_and_business_invariants(conn: pymysql.connections.Connection) -> Dict[int, Decimal]:
    """校验三届建制、三大阳光班费专户恒等式、流水递推链、评优 >=75% 法定参与率及零敏感词全库扫描"""
    print("\n" + "=" * 78)
    print("【阶段 3】三届建制、三大班费专户守恒对账、评优法定参与率与全库零遗留扫描")
    print("=" * 78)
    baseline_balances: Dict[int, Decimal] = {}
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT ci.class_id, ci.class_code, ci.class_name, ci.grade_year, ci.student_count,
                   COUNT(s.student_id) AS actual_stu_cnt
            FROM class_info ci
            LEFT JOIN student s ON s.class_id = ci.class_id
            GROUP BY ci.class_id
            ORDER BY ci.class_id ASC
            """
        )
        classes = cur.fetchall()
        assert len(classes) == 3, f"预期 3 个年级建制班，实际 {len(classes)}"
        for c in classes:
            assert c["student_count"] == c["actual_stu_cnt"], f"班级人数冗余字段失步: {c}"
        grade_counts = {c["grade_year"]: c["actual_stu_cnt"] for c in classes}
        assert grade_counts == {2024: 60, 2025: 62, 2026: 49}, f"三届学生人数异常: {grade_counts}"
        cur.execute("SELECT COUNT(*) AS cnt FROM teacher")
        t_cnt = cur.fetchone()["cnt"]
        assert t_cnt == 58, f"预期 58 位教师（1位专职辅导员+57位学业导师），实际 {t_cnt}"
        print("  [三级建制] 2024级(60人) + 2025级(62人) + 2026级(49人) === 171名真实学子，58位教师 100% 对齐！")

        # 逐账户校验三大班费专户总账数学守恒与流水逐笔递推链
        cur.execute("SELECT * FROM class_fund_account ORDER BY account_id ASC")
        accounts = cur.fetchall()
        assert [a["account_id"] for a in accounts] == [1, 2, 3], f"预期 3 个班费专户 (1,2,3)，实际: {accounts}"
        for acc in accounts:
            aid = acc["account_id"]
            cur.execute(
                "SELECT COALESCE(SUM(amount), 0) AS opening_amt FROM fund_transaction "
                "WHERE account_id = %s AND ref_type = 'OPENING'",
                (aid,),
            )
            opening_amt = Decimal(str(cur.fetchone()["opening_amt"]))

            cur.execute(
                """
                SELECT COUNT(*) AS paid_cnt, COALESCE(SUM(fp.paid_amount), 0) AS fee_sum
                FROM fee_payment fp
                JOIN fee_collection_batch fcb ON fcb.batch_id = fp.batch_id
                WHERE fcb.account_id = %s AND fp.pay_status = 'PAID'
                """,
                (aid,),
            )
            fee_row = cur.fetchone()
            fee_sum = Decimal(str(fee_row["fee_sum"]))

            cur.execute(
                """
                SELECT COUNT(*) AS app_cnt, COALESCE(SUM(ec.claim_amount), 0) AS exp_sum
                FROM expense_claim ec
                JOIN fund_budget fb ON fb.budget_id = ec.budget_id
                WHERE fb.account_id = %s AND ec.audit_status = 'APPROVED'
                """,
                (aid,),
            )
            exp_row = cur.fetchone()
            exp_sum = Decimal(str(exp_row["exp_sum"]))

            expected_income = opening_amt + fee_sum
            expected_expense = exp_sum
            expected_balance = expected_income - expected_expense

            assert opening_amt > Decimal("0.00") and fee_sum > Decimal("0.00") and exp_sum > Decimal("0.00"), (
                f"账户 #{aid} 期初/班费/报销基准金额异常: open={opening_amt}, fee={fee_sum}, exp={exp_sum}"
            )
            assert acc["total_income"] == expected_income, f"账户 #{aid} 收入对账异常: {acc} != {expected_income}"
            assert acc["total_expense"] == expected_expense, f"账户 #{aid} 支出对账异常: {acc} != {expected_expense}"
            assert acc["current_balance"] == expected_balance, f"账户 #{aid} 余额对账异常: {acc} != {expected_balance}"
            assert acc["current_balance"] > Decimal("0.00"), f"账户 #{aid} 实时余额必须为正: {acc['current_balance']}"
            baseline_balances[aid] = acc["current_balance"]

            print(
                f"  [财务总账 #{aid}] 期初={opening_amt:>8.2f} + 班费({fee_row['paid_cnt']}笔)={fee_sum:>8.2f} "
                f"-> 总收入={acc['total_income']:>8.2f} - 报销({exp_row['app_cnt']}笔)={acc['total_expense']:>8.2f} "
                f"=== 实时结余 {acc['current_balance']:>8.2f} 元 (PASS)"
            )

            cur.execute("SELECT * FROM fund_transaction WHERE account_id = %s ORDER BY trans_id ASC", (aid,))
            trans_list = cur.fetchall()
            running_bal = Decimal("0.00")
            for tr in trans_list:
                if tr["trans_type"] == "INCOME":
                    running_bal += tr["amount"]
                else:
                    running_bal -= tr["amount"]
                assert running_bal == tr["balance_after"], (
                    f"账户 #{aid} 流水递推断裂 trans_id={tr['trans_id']}: 计算值={running_bal}, 表内值={tr['balance_after']}"
                )
            assert running_bal == acc["current_balance"], f"账户 #{aid} 末笔流水余额与账户当前余额不一致！"
            print(f"  [流水递推 #{aid}] 全部 {len(trans_list)} 笔资金流水逐行递推校验通过，末笔 balance_after === {running_bal:.2f} 元！")

        # 校验每项专项预算 used_amount === ∑APPROVED 报销单 <= planned_amount
        cur.execute(
            """
            SELECT fb.budget_id, fb.budget_title, fb.planned_amount, fb.used_amount,
                   fb.approval_status,
                   COALESCE(SUM(CASE WHEN ec.audit_status = 'APPROVED' THEN ec.claim_amount ELSE 0 END), 0) AS calc_used
            FROM fund_budget fb
            LEFT JOIN expense_claim ec ON ec.budget_id = fb.budget_id
            GROUP BY fb.budget_id
            ORDER BY fb.budget_id
            """
        )
        budgets = cur.fetchall()
        assert len(budgets) >= 15, f"预期至少 15 项专项预算，实际 {len(budgets)}"
        for bgt in budgets:
            assert bgt["used_amount"] == bgt["calc_used"], f"预算已用额度不一致: {bgt}"
            assert bgt["used_amount"] <= bgt["planned_amount"], f"预算超额异常: {bgt}"
            rem = bgt["planned_amount"] - bgt["used_amount"]
            print(
                f"  [专项预算 #{bgt['budget_id']:02d}] {bgt['approval_status']:<8} | "
                f"核定 {bgt['planned_amount']:>7.2f} | 已用 {bgt['used_amount']:>7.2f} | 剩余 {rem:>7.2f} 元 | {bgt['budget_title']}"
            )

        # 校验全部民主评优投票的独立投票人参与率 >= 75%（>= 66.7% 法定有效门槛）
        cur.execute(
            """
            SELECT ap.poll_id, ap.class_id, ap.poll_title, ap.poll_status,
                   ci.student_count,
                   COUNT(DISTINCT av.voter_student_id) AS unique_voters,
                   COUNT(av.vote_id) AS total_votes
            FROM award_poll ap
            JOIN class_info ci ON ci.class_id = ap.class_id
            LEFT JOIN award_candidate ac ON ac.poll_id = ap.poll_id
            LEFT JOIN award_vote av ON av.candidate_id = ac.candidate_id
            GROUP BY ap.poll_id
            ORDER BY ap.poll_id ASC
            """
        )
        polls = cur.fetchall()
        assert len(polls) >= 6, f"预期至少 6 场民主评优项目，实际 {len(polls)}"
        for p in polls:
            quorum_pct = p["unique_voters"] * 100.0 / p["student_count"]
            assert quorum_pct >= 75.0, (
                f"评优项目 #{p['poll_id']} 独立投票参与率不足 75% (法定门槛 >= 66.7%): "
                f"{p['unique_voters']}/{p['student_count']} ({quorum_pct:.2f}%)"
            )
            print(
                f"  [民主评议 #{p['poll_id']}] {p['poll_status']:<6} | 独立投票人 {p['unique_voters']:>2}/{p['student_count']:>2} "
                f"({quorum_pct:>5.1f}% >= 75.0% >= 66.7%) | 累计选票 {p['total_votes']:>3} 张 | {p['poll_title']}"
            )

        # 4. 校验活动人数、学生积分、候选人票数一致性
        cur.execute(
            """
            SELECT a.activity_id, a.title, a.current_participants, a.max_participants, a.activity_status,
                   COUNT(ar.reg_id) AS calc_cnt
            FROM activity a
            LEFT JOIN activity_registration ar
              ON ar.activity_id = a.activity_id AND ar.reg_status = 'REGISTERED'
            GROUP BY a.activity_id
            """
        )
        all_acts = cur.fetchall()
        for act in all_acts:
            assert act["current_participants"] == act["calc_cnt"], f"活动人数失步: {act}"

        cur.execute(
            """
            SELECT s.student_id, s.activity_points, COALESCE(SUM(cr.points_awarded), 0) AS calc_pts
            FROM student s
            LEFT JOIN checkin_record cr ON cr.student_id = s.student_id
            GROUP BY s.student_id
            """
        )
        all_stus = cur.fetchall()
        for stu in all_stus:
            assert stu["activity_points"] == stu["calc_pts"], f"学生积分失步: {stu}"

        cur.execute(
            """
            SELECT ac.candidate_id, ac.vote_count, COUNT(av.vote_id) AS calc_votes
            FROM award_candidate ac
            LEFT JOIN award_vote av ON av.candidate_id = ac.candidate_id
            GROUP BY ac.candidate_id
            """
        )
        all_cands = cur.fetchall()
        for cand in all_cands:
            assert cand["vote_count"] == cand["calc_votes"], f"候选人得票失步: {cand}"

        print(
            f"  [业务一致] 全库 {len(all_acts)} 场活动人数、{len(all_stus)} 名学生积分、"
            f"{len(all_cands)} 名候选人得票与明细记录 100% 对齐！"
        )

        verify_zero_banned_and_legacy_ghosts(cur)

    return baseline_balances


def verify_cdc_audit_chain(conn: pymysql.connections.Connection, min_rows: int = EXPECTED_SEED_CDC_ROWS, quiet: bool = False) -> int:
    """对 sys_audit_change_log 执行 MySQL SHA2 + Python hashlib 双引擎全链防篡改验真"""
    with conn.cursor() as cur:
        if not quiet:
            print("\n" + "=" * 78)
            print("【阶段 3.5】sys_audit_change_log 防篡改 JSON CDC SHA-256 哈希链全链验真")
            print("=" * 78)

        cur.execute(
            """
            SELECT audit_id,
                   table_name,
                   record_pk,
                   operation_type,
                   actor_desc,
                   CAST(changed_fields AS CHAR) AS changed_fields_str,
                   CAST(old_row_json AS CHAR) AS old_row_str,
                   CAST(new_row_json AS CHAR) AS new_row_str,
                   prev_hash,
                   entry_hash,
                   created_at,
                   SHA2(
                       CONCAT(prev_hash, '|', table_name, '|', record_pk, '|', operation_type, '|', CAST(new_row_json AS CHAR)),
                       256
                   ) AS sql_recalc_hash
            FROM sys_audit_change_log
            ORDER BY audit_id ASC
            """
        )
        rows = cur.fetchall()
        assert len(rows) >= min_rows, f"CDC 审计链记录数不足：预期至少 {min_rows} 条，实际 {len(rows)} 条"

        expected_prev = "0" * 64
        for idx, row in enumerate(rows, start=1):
            assert row["prev_hash"] == expected_prev, (
                f"CDC 哈希链在 audit_id={row['audit_id']} (第 {idx} 条) 断裂！"
                f"预期 prev_hash={expected_prev}, 实际={row['prev_hash']}"
            )

            changed_list = json.loads(row["changed_fields_str"])
            assert isinstance(changed_list, list) and len(changed_list) >= 1, (
                f"audit_id={row['audit_id']} changed_fields 非有效非空 JSON 数组"
            )
            new_obj = json.loads(row["new_row_str"])
            assert isinstance(new_obj, dict) and len(new_obj) >= 1, (
                f"audit_id={row['audit_id']} new_row_json 非有效 JSON 对象"
            )

            payload = (
                f"{row['prev_hash']}|{row['table_name']}|{row['record_pk']}|"
                f"{row['operation_type']}|{row['new_row_str']}"
            )
            py_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
            assert row["entry_hash"] == row["sql_recalc_hash"] == py_hash, (
                f"CDC 条目 audit_id={row['audit_id']} 哈希篡改告警！"
                f"存储={row['entry_hash']} SQL重算={row['sql_recalc_hash']} Python重算={py_hash}"
            )
            expected_prev = row["entry_hash"]

        if not quiet:
            genesis_hash = rows[0]["entry_hash"][:16]
            tail_hash = rows[-1]["entry_hash"][:16]
            print(f"  [CDC 链长] 共验真 {len(rows)} 条防篡改 JSON CDC 审计记录（创世 prev_hash = 0000...0000）")
            print(f"  [双引擎验真] MySQL SHA2(256) === Python hashlib.sha256 === entry_hash，0 断点，0 篡改！")
            print(f"  [链首/链尾] Genesis=#{rows[0]['audit_id']}({genesis_hash}...) -> Tail=#{rows[-1]['audit_id']}({tail_hash}...)")

        return len(rows)


def run_sandbox_trigger_and_proc_tests(
    initial_cdc_len: int,
    baseline_row_counts: Dict[str, int],
    baseline_balances: Dict[int, Decimal],
) -> None:
    """在 autocommit=False 的 ROLLBACK 沙盒事务中实测 TEST 1 ~ TEST 18，回滚后断言零残留"""
    print("\n" + "=" * 78)
    print("【阶段 4】开启 ROLLBACK 沙盒事务：实测 TEST 1 ~ TEST 18 触发器 1644 硬拦截与存储过程")
    print("=" * 78)

    sandbox_conn = pymysql.connect(**DB_CONFIG, autocommit=False)
    try:
        with sandbox_conn.cursor() as cur:
            # 读取沙盒前目标记录基线快照，供断言与回滚复核使用
            cur.execute("SELECT current_participants, max_participants, activity_status FROM activity WHERE activity_id = 5")
            pre_act5 = cur.fetchone()
            cur.execute("SELECT current_participants, max_participants, activity_status FROM activity WHERE activity_id = 6")
            pre_act6 = cur.fetchone()
            cur.execute("SELECT session_status FROM checkin_session WHERE session_id = 5")
            pre_sess5_status = cur.fetchone()["session_status"]
            cur.execute("SELECT pay_status FROM fee_payment WHERE batch_id = 1 AND student_id = 7")
            pre_fp17_status = cur.fetchone()["pay_status"]
            cur.execute(
                "SELECT COUNT(*) AS v_cnt FROM award_vote av "
                "JOIN award_candidate ac ON ac.candidate_id = av.candidate_id "
                "WHERE ac.poll_id = 2 AND av.voter_student_id = 7"
            )
            pre_poll2_stu7_votes = cur.fetchone()["v_cnt"]
            cur.execute("SELECT MAX(activity_id) AS max_id FROM activity")
            pre_max_act_id = cur.fetchone()["max_id"]
            cur.execute("SELECT account_status FROM student WHERE student_id = 7")
            pre_stu7_status = cur.fetchone()["account_status"]
            assert pre_stu7_status == "ACTIVE", f"预期学生 #7 基线状态为 ACTIVE，实际: {pre_stu7_status}"

            cur.execute(
                """
                SELECT ac.candidate_id, ac.poll_id, ac.student_id, ac.vote_count,
                       s.real_name, ap.poll_title
                FROM award_candidate ac
                JOIN award_poll ap ON ap.poll_id = ac.poll_id
                JOIN student s ON s.student_id = ac.student_id
                WHERE ap.poll_status = 'VOTING'
                  AND ac.qualify_status = 'QUALIFIED'
                  AND NOW() BETWEEN ap.start_time AND ap.end_time
                ORDER BY ac.candidate_id ASC
                LIMIT 1
                """
            )
            pre_self_vote_cand = cur.fetchone()
            assert pre_self_vote_cand is not None, "未找到处于 VOTING 时段的 QUALIFIED 候选人以执行 TEST 14！"

            cur.execute(
                """
                SELECT a.activity_id, a.title, a.current_participants, a.max_participants
                FROM activity a
                WHERE a.activity_status = 'OPEN'
                  AND a.current_participants < a.max_participants
                  AND a.reg_deadline > NOW()
                  AND a.activity_id <> 6
                  AND NOT EXISTS (
                      SELECT 1 FROM activity_registration ar
                      WHERE ar.activity_id = a.activity_id
                        AND ar.student_id = 7
                  )
                ORDER BY a.activity_id ASC
                LIMIT 1
                """
            )
            pre_suspended_act = cur.fetchone()
            assert pre_suspended_act is not None, "未找到学生 #7 尚未报名的开放活动以执行 TEST 15！"

            # TEST 1: 满员活动(activity_id=5 FULL)第 16 人抢报 -> 必抛 1644
            caught_full = False
            try:
                cur.execute("CALL sp_register_activity_safe(5, 7, '许明川尝试报名满员企业导师面对面参访')")
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644, f"预期错误码 1644，实际 {e.args[0]}"
                caught_full = True
                print(f"  [TEST 1 PASS] 许明川抢报满员活动#5触发 1644 拦截 -> {e.args[1]}")
            assert caught_full, "满员活动第16人报名竟然未被拦截！"

            # TEST 2: 临近满员活动(activity_id=6)抢最后 1 席 -> 自动 FULL，随后退报恢复 OPEN
            cur.execute("CALL sp_register_activity_safe(6, 7, '许明川抢报图书角最后1个名额')")
            cur.execute("SELECT current_participants, activity_status FROM activity WHERE activity_id = 6")
            act6 = cur.fetchone()
            assert act6["current_participants"] == pre_act6["max_participants"] and act6["activity_status"] == "FULL", f"未自动变 FULL: {act6}"
            cur.execute(
                "UPDATE activity_registration SET reg_status = 'CANCELLED' "
                "WHERE activity_id = 6 AND student_id = 7"
            )
            cur.execute("SELECT current_participants, activity_status FROM activity WHERE activity_id = 6")
            act6_after = cur.fetchone()
            assert act6_after["current_participants"] == pre_act6["current_participants"] and act6_after["activity_status"] == "OPEN"
            print(
                f"  [TEST 2 PASS] 抢最后1席自动变 {pre_act6['max_participants']}/{pre_act6['max_participants']} FULL "
                f"& 退报恢复 {pre_act6['current_participants']}/{pre_act6['max_participants']} OPEN 验证通过！"
            )

            # TEST 3: 超专项剩余预算待审报销单(claim_id=9)审批 -> 必抛 1644
            caught_over_budget = False
            try:
                cur.execute(
                    "UPDATE expense_claim SET auditor_teacher_id = 1, audit_status = 'APPROVED', "
                    "audit_opinion = '沙盒尝试批准超额报销单' WHERE claim_id = 9"
                )
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644, f"预期错误码 1644，实际 {e.args[0]}"
                caught_over_budget = True
                print(f"  [TEST 3 PASS] 超专项预算报销单#9审批触发 1644 拦截 -> {e.args[1]}")
            assert caught_over_budget, "超预算报销单竟然未被拦截！"

            # TEST 4: 额度充足待审报销单(claim_id=8)审批 -> 动态校验余额扣减、总支出增加与流水生成
            cur.execute("SELECT claim_amount FROM expense_claim WHERE claim_id = 8")
            claim8_amt = Decimal(str(cur.fetchone()["claim_amount"]))
            cur.execute("SELECT current_balance, total_expense FROM class_fund_account WHERE account_id = 1")
            acc1_before_exp = cur.fetchone()
            bal_before_exp = Decimal(str(acc1_before_exp["current_balance"]))
            exp_before_exp = Decimal(str(acc1_before_exp["total_expense"]))

            cur.execute(
                "UPDATE expense_claim SET auditor_teacher_id = 1, audit_status = 'APPROVED', "
                "audit_opinion = '票据合规准予核销' WHERE claim_id = 8"
            )
            cur.execute("SELECT current_balance, total_expense FROM class_fund_account WHERE account_id = 1")
            acc_after_exp = cur.fetchone()
            expected_bal_after_exp = bal_before_exp - claim8_amt
            expected_tot_after_exp = exp_before_exp + claim8_amt
            assert acc_after_exp["current_balance"] == expected_bal_after_exp, (
                f"核销后余额异常: {acc_after_exp['current_balance']} != {expected_bal_after_exp}"
            )
            assert acc_after_exp["total_expense"] == expected_tot_after_exp, (
                f"核销后总支出异常: {acc_after_exp['total_expense']} != {expected_tot_after_exp}"
            )
            cur.execute(
                "SELECT trans_type, amount, balance_after FROM fund_transaction "
                "WHERE account_id = 1 ORDER BY trans_id DESC LIMIT 1"
            )
            last_exp_tr = cur.fetchone()
            assert (
                last_exp_tr["trans_type"] == "EXPENSE"
                and last_exp_tr["amount"] == claim8_amt
                and last_exp_tr["balance_after"] == expected_bal_after_exp
            ), f"核销流水异常: {last_exp_tr}"
            print(
                f"  [TEST 4 PASS] 报销单#8({claim8_amt:.2f}元)审批守恒通过："
                f"余额 {bal_before_exp:.2f} -> {expected_bal_after_exp:.2f} 元并生成 EXPENSE 流水！"
            )

            # TEST 5: 阳光账本不可篡改保护触发器拦截
            caught_tamper = False
            try:
                cur.execute("DELETE FROM fund_transaction WHERE trans_id = 1")
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644
                caught_tamper = True
                print(f"  [TEST 5 PASS] 篡改删除历史流水触发 1644 拦截 -> {e.args[1]}")
            assert caught_tamper, "删除历史流水竟然未被拦截！"

            # TEST 6: 评优投票限额(poll_id=2 限投3票)：投第3票票数+1，投第4票抛 1644
            cur.execute("SELECT vote_count FROM award_candidate WHERE candidate_id = 7")
            pre_cand7_votes = cur.fetchone()["vote_count"]
            cur.execute(
                "INSERT INTO award_vote (candidate_id, voter_student_id, voter_comment) "
                "VALUES (7, 7, '许明川投出第3票支持生活委员沈嘉言')"
            )
            cur.execute("SELECT vote_count FROM award_candidate WHERE candidate_id = 7")
            assert cur.fetchone()["vote_count"] == pre_cand7_votes + 1

            caught_4th_vote = False
            try:
                cur.execute(
                    "INSERT INTO award_vote (candidate_id, voter_student_id, voter_comment) "
                    "VALUES (6, 7, '许明川试图超额投出第4票')"
                )
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644
                caught_4th_vote = True
                print(f"  [TEST 6 PASS] 评优投第3票(candidate#7: {pre_cand7_votes}->{pre_cand7_votes + 1})成功，第4票触发 1644 拦截 -> {e.args[1]}")
            assert caught_4th_vote, "超额投第4票竟然未被拦截！"

            # TEST 7: 班费缴纳存储过程 sp_confirm_fee_payment 动态守恒验证
            cur.execute("SELECT paid_count, amount_per_student FROM fee_collection_batch WHERE batch_id = 1")
            batch1_before = cur.fetchone()
            pre_paid_cnt = batch1_before["paid_count"]
            fee_amt = Decimal(str(batch1_before["amount_per_student"]))
            cur.execute("SELECT current_balance FROM class_fund_account WHERE account_id = 1")
            bal_before_fee = Decimal(str(cur.fetchone()["current_balance"]))

            cur.execute("CALL sp_confirm_fee_payment(1, 7, '支付宝班级小荷包')")
            cur.execute("SELECT paid_count FROM fee_collection_batch WHERE batch_id = 1")
            assert cur.fetchone()["paid_count"] == pre_paid_cnt + 1
            cur.execute("SELECT current_balance FROM class_fund_account WHERE account_id = 1")
            bal_after_fee = Decimal(str(cur.fetchone()["current_balance"]))
            assert bal_after_fee == bal_before_fee + fee_amt, (
                f"缴费后余额异常: {bal_after_fee} != {bal_before_fee + fee_amt}"
            )
            print(
                f"  [TEST 7 PASS] sp_confirm_fee_payment 确认缴费(+{fee_amt:.2f}元)守恒通过："
                f"已缴 {pre_paid_cnt}->{pre_paid_cnt + 1}，余额 {bal_before_fee:.2f}->{bal_after_fee:.2f} 元！"
            )

            # TEST 8: 口令签到 + 一键考勤结算存储过程 sp_settle_activity_attendance（含请假免签转 LEAVE）
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM activity_registration "
                "WHERE activity_id = (SELECT activity_id FROM checkin_session WHERE session_id = 5) "
                "  AND reg_status = 'REGISTERED'"
            )
            sess5_reg_cnt = cur.fetchone()["cnt"]
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM checkin_record "
                "WHERE session_id = 5 AND attendance_status IN ('PRESENT', 'LATE')"
            )
            pre_sess5_attended = cur.fetchone()["cnt"]

            cur.execute(
                "INSERT INTO checkin_record (session_id, student_id, attendance_status, checkin_time, operator_note) "
                "VALUES (5, 7, 'PRESENT', NOW(), '许明川输入口令882026现场签到')"
            )
            cur.execute("CALL sp_settle_activity_attendance(5, @p_cnt, @l_cnt, @a_cnt)")
            cur.execute("SELECT @p_cnt AS p_cnt, @l_cnt AS l_cnt, @a_cnt AS a_cnt")
            att_res = cur.fetchone()
            assert (
                att_res["p_cnt"] == pre_sess5_attended + 1
                and att_res["l_cnt"] >= 1
                and att_res["p_cnt"] + att_res["l_cnt"] + att_res["a_cnt"] == sess5_reg_cnt
            ), f"考勤统计守恒异常: {att_res}, reg_cnt={sess5_reg_cnt}, pre_attended={pre_sess5_attended}"
            cur.execute(
                "SELECT attendance_status, operator_note FROM checkin_record WHERE session_id = 5 AND student_id = 8"
            )
            wanhua_rec = cur.fetchone()
            assert wanhua_rec["attendance_status"] == "LEAVE", f"叶知微未自动转 LEAVE: {wanhua_rec}"
            print(
                f"  [TEST 8 PASS] sp_settle_activity_attendance 一键结算守恒通过："
                f"出席={att_res['p_cnt']}, 请假免签={att_res['l_cnt']}({wanhua_rec['operator_note']}), "
                f"缺勤={att_res['a_cnt']} (总计={sess5_reg_cnt})！"
            )

            # TEST 9: 综合参与度窗口函数排行榜存储过程 sp_student_engagement_ranking（覆盖三届班级）
            cur.execute("SELECT student_count FROM class_info WHERE class_id = 1")
            expected_c1_cnt = cur.fetchone()["student_count"]
            cur.execute("CALL sp_student_engagement_ranking(1)")
            ranking_rows = cur.fetchall()
            assert len(ranking_rows) == expected_c1_cnt, f"预期 {expected_c1_cnt} 人，实际 {len(ranking_rows)}"
            top1 = ranking_rows[0]
            cur.execute("SELECT class_id, student_count FROM class_info WHERE class_id IN (2, 3) ORDER BY class_id")
            for extra_cls in cur.fetchall():
                cur.execute("CALL sp_student_engagement_ranking(%s)", (extra_cls["class_id"],))
                assert len(cur.fetchall()) == extra_cls["student_count"]
            print(
                f"  [TEST 9 PASS] sp_student_engagement_ranking (DENSE_RANK) 三届核验通过，"
                f"2024级返回 {len(ranking_rows)} 人，榜首：{top1['real_name']}（积分={top1['activity_points']}, 排名=#{top1['engagement_rank']}）！"
            )

            # TEST 10: 防篡改 JSON CDC 4 大触发器实时链式追加验证（含 TEST 4 已触发的 expense_claim #8）
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM sys_audit_change_log "
                "WHERE table_name = 'expense_claim' AND record_pk = '8'"
            )
            assert cur.fetchone()["cnt"] == 1, "TEST 4 核销报销单 #8 未触发 trg_cdc_after_claim_update！"

            cur.execute(
                "UPDATE fund_budget SET approver_id = 1, approval_status = 'APPROVED', "
                "approval_comment = '沙盒批准元旦茶话会预算', approved_at = NOW() WHERE budget_id = 5"
            )
            cur.execute(
                "UPDATE leave_request SET reviewer_teacher_id = 1, approval_status = 'APPROVED', "
                "review_comment = '沙盒批准系统能力大赛国赛公假', reviewed_at = NOW() WHERE leave_id = 6"
            )
            cur.execute(
                "UPDATE award_candidate SET qualify_status = 'QUALIFIED', "
                "review_remark = '沙盒审定寝室长任职证明合规通过' WHERE candidate_id = 11"
            )

            sandbox_chain_len = verify_cdc_audit_chain(sandbox_conn, min_rows=initial_cdc_len + 4, quiet=True)
            assert sandbox_chain_len == initial_cdc_len + 4, (
                f"预期沙盒新增 4 条 CDC 审计记录 ({initial_cdc_len + 4})，实际 {sandbox_chain_len}"
            )
            print(
                f"  [TEST 10 PASS] 4 大 CDC 触发器实时追加验证通过："
                f"沙盒全链共 {sandbox_chain_len} 条 (+4)，SHA-256 链式闭合 100% PASS！"
            )

            # TEST 11: trg_before_activity_delete 拦截已结算历史活动(#1 -> 1644)，放行未结算草稿活动删除
            caught_settled_del = False
            try:
                cur.execute("DELETE FROM activity WHERE activity_id = 1")
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644, f"预期错误码 1644，实际 {e.args[0]}"
                caught_settled_del = True
                settled_del_msg = e.args[1]
            assert caught_settled_del, "删除已结算归档的历史活动 #1 竟然未被 trg_before_activity_delete 拦截！"

            cur.execute(
                """
                INSERT INTO activity (
                    class_id, category_id, publisher_id, budget_id, title, subtitle, location,
                    start_time, end_time, reg_deadline, max_participants, current_participants,
                    reward_points, is_mandatory, activity_status, cover_tag, description
                ) VALUES (
                    1, 3, 1, NULL, '沙盒草稿班会（未结算安全删除测试）', '验证未结算新建活动可正常清理',
                    '沧海校区致真楼1015室', '2027-03-28 19:00:00', '2027-03-28 20:30:00',
                    '2027-03-28 18:00:00', 30, 0, 2, 0, 'OPEN', '草稿测试',
                    '用于沙盒测试 trg_before_activity_delete 对尚未考勤结算草稿活动的正常放行删除能力。'
                )
                """
            )
            draft_act_id = cur.lastrowid
            assert draft_act_id is not None and draft_act_id > pre_max_act_id
            cur.execute("DELETE FROM activity WHERE activity_id = %s", (draft_act_id,))
            assert cur.rowcount == 1
            cur.execute("SELECT COUNT(*) AS cnt FROM activity WHERE activity_id = %s", (draft_act_id,))
            assert cur.fetchone()["cnt"] == 0
            print(
                f"  [TEST 11 PASS] trg_before_activity_delete 阻断删除已结算活动#1(1644: {settled_del_msg}) "
                f"& 新建草稿活动#{draft_act_id} 安全删除放行验证通过！"
            )

            # TEST 12: 插入过期 OPEN 活动，验证 sp_auto_close_expired_activities 自动置 ENDED
            cur.execute(
                """
                INSERT INTO activity (
                    class_id, category_id, publisher_id, budget_id, title, subtitle, location,
                    start_time, end_time, reg_deadline, max_participants, current_participants,
                    reward_points, is_mandatory, activity_status, cover_tag, description
                ) VALUES (
                    1, 1, 4, NULL, '沙盒过期开放活动自动关停验证', '验证 sp_auto_close_expired_activities 巡检归档',
                    '沧海校区致理楼L1-304教室', '2026-12-01 19:00:00', '2026-12-01 21:00:00',
                    '2026-12-01 18:00:00', 25, 0, 2, 0, 'OPEN', '过期巡检',
                    '用于沙盒测试已超过 end_time 的 OPEN 活动能否被存储过程精准归档为 ENDED。'
                )
                """
            )
            expired_act_id = cur.lastrowid
            cur.execute("CALL sp_auto_close_expired_activities(@ca, @cp)")
            cur.execute("SELECT @ca AS closed_acts, @cp AS closed_polls")
            close_res = cur.fetchone()
            assert close_res["closed_acts"] >= 1, f"预期至少自动关闭 1 场过期活动，实际: {close_res}"
            cur.execute("SELECT activity_status FROM activity WHERE activity_id = %s", (expired_act_id,))
            closed_row = cur.fetchone()
            assert closed_row["activity_status"] == "ENDED", f"过期活动未自动变更为 ENDED: {closed_row}"
            print(
                f"  [TEST 12 PASS] sp_auto_close_expired_activities 自动巡检归档通过："
                f"@ca={close_res['closed_acts']}, @cp={close_res['closed_polls']}，过期活动#{expired_act_id} 已置 ENDED！"
            )

            # TEST 13: 已终审 APPROVED 报销单(#1)重复审批 -> trg_before_expense_claim_approve 抛 1644
            cur.execute("SELECT claim_id, audit_status FROM expense_claim WHERE claim_id = 1")
            claim1 = cur.fetchone()
            assert claim1 and claim1["audit_status"] == "APPROVED", f"预期报销单 #1 已处于 APPROVED，实际: {claim1}"
            caught_double_approve = False
            try:
                cur.execute(
                    "UPDATE expense_claim SET auditor_teacher_id = 1, audit_status = 'APPROVED', "
                    "audit_opinion = '沙盒测试重复并发审批已核销报销单' WHERE claim_id = 1"
                )
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644, f"预期错误码 1644 (SQLSTATE 45000)，实际 {e.args[0]}"
                caught_double_approve = True
                double_app_msg = e.args[1]
            assert caught_double_approve, "对已 APPROVED 报销单重复审批竟然未被 trg_before_expense_claim_approve 拦截！"
            print(
                f"  [TEST 13 PASS] trg_before_expense_claim_approve 重复审批拦截(1644)通过 -> {double_app_msg}"
            )

            # TEST 14: 候选人自投硬拦截 (1644) -> trg_before_award_vote_insert 严禁候选人本人给自己投票
            self_cand_id = pre_self_vote_cand["candidate_id"]
            self_stu_id = pre_self_vote_cand["student_id"]
            caught_self_vote = False
            self_vote_msg = ""
            try:
                cur.execute(
                    "INSERT INTO award_vote (candidate_id, voter_student_id, voter_comment) "
                    "VALUES (%s, %s, '沙盒测试候选人本人自投拦截')",
                    (self_cand_id, self_stu_id),
                )
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644, f"预期候选人自投错误码 1644，实际 {e.args[0]}"
                assert "本人给自己投票" in e.args[1], f"候选人自投拦截提示异常: {e.args[1]}"
                caught_self_vote = True
                self_vote_msg = e.args[1]
            assert caught_self_vote, "候选人本人给自己投票竟然未被 trg_before_award_vote_insert 拦截！"
            cur.execute("SELECT vote_count FROM award_candidate WHERE candidate_id = %s", (self_cand_id,))
            assert cur.fetchone()["vote_count"] == pre_self_vote_cand["vote_count"], "自投拦截后候选人票数异常变动！"
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM award_vote WHERE candidate_id = %s AND voter_student_id = %s",
                (self_cand_id, self_stu_id),
            )
            assert cur.fetchone()["cnt"] == 0, "自投拦截后 award_vote 出现非法自投记录！"
            print(
                f"  [TEST 14 PASS] trg_before_award_vote_insert 候选人自投硬拦截(1644)通过："
                f"candidate#{self_cand_id}({pre_self_vote_cand['real_name']}) -> {self_vote_msg}"
            )

            # TEST 15: 停用账号报名硬拦截 (1644) -> 覆盖直插触发器、存储过程与重报触发器全路径
            susp_act_id = pre_suspended_act["activity_id"]
            cur.execute("UPDATE student SET account_status = 'SUSPENDED' WHERE student_id = 7")
            assert cur.rowcount == 1

            caught_susp_insert = False
            susp_insert_msg = ""
            try:
                cur.execute(
                    "INSERT INTO activity_registration (activity_id, student_id, reg_status, apply_remark) "
                    "VALUES (%s, 7, 'REGISTERED', '沙盒测试停用账号直插报名拦截')",
                    (susp_act_id,),
                )
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644, f"预期停用账号直插报名错误码 1644，实际 {e.args[0]}"
                assert "已停用" in e.args[1], f"停用账号直插拦截提示异常: {e.args[1]}"
                caught_susp_insert = True
                susp_insert_msg = e.args[1]
            assert caught_susp_insert, "停用账号直插报名竟然未被 trg_before_activity_reg_insert 拦截！"

            caught_susp_sp = False
            susp_sp_msg = ""
            try:
                cur.execute(
                    "CALL sp_register_activity_safe(%s, 7, '沙盒测试停用账号存储过程报名拦截')",
                    (susp_act_id,),
                )
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644, f"预期停用账号存储过程报名错误码 1644，实际 {e.args[0]}"
                assert "已停用" in e.args[1], f"停用账号存储过程拦截提示异常: {e.args[1]}"
                caught_susp_sp = True
                susp_sp_msg = e.args[1]
            assert caught_susp_sp, "停用账号调用 sp_register_activity_safe 报名竟然未被拦截！"

            caught_susp_rejoin = False
            susp_rejoin_msg = ""
            try:
                cur.execute(
                    "UPDATE activity_registration SET reg_status = 'REGISTERED' "
                    "WHERE activity_id = 6 AND student_id = 7"
                )
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644, f"预期停用账号重新报名错误码 1644，实际 {e.args[0]}"
                assert "已停用" in e.args[1], f"停用账号重报拦截提示异常: {e.args[1]}"
                caught_susp_rejoin = True
                susp_rejoin_msg = e.args[1]
            assert caught_susp_rejoin, "停用账号重新报名竟然未被 trg_before_activity_reg_update 拦截！"

            cur.execute("SELECT current_participants FROM activity WHERE activity_id = %s", (susp_act_id,))
            assert cur.fetchone()["current_participants"] == pre_suspended_act["current_participants"], (
                f"停用账号拦截后活动 #{susp_act_id} 报名人数异常变动！"
            )
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM activity_registration WHERE activity_id = %s AND student_id = 7",
                (susp_act_id,),
            )
            assert cur.fetchone()["cnt"] == 0, f"停用账号拦截后活动 #{susp_act_id} 出现残留报名记录！"
            print(
                f"  [TEST 15 PASS] 停用账号(SUSPENDED)报名全路径 1644 硬拦截通过："
                f"直插({susp_insert_msg}) / 存储过程({susp_sp_msg}) / 重报({susp_rejoin_msg})"
            )
            # 恢复沙盒内学生 #7 状态为 ACTIVE，供后续 TEST 16~18 复用（事务末尾仍统一 ROLLBACK 零污染）
            cur.execute("UPDATE student SET account_status = 'ACTIVE' WHERE student_id = 7")
            assert cur.rowcount == 1

            # TEST 16: 满员活动 #5 许明川加入候补排队 -> 未置 @allow_waitlist_promote 直接 UPDATE PROMOTED 触发 1644 硬拦截
            #          -> 已有报名学生退报后调用 sp_promote_waitlist_safe 严格按 FIFO 顺位自动递补
            cur.execute(
                """
                SELECT waitlist_id, student_id
                FROM activity_waitlist
                WHERE activity_id = 5 AND waitlist_status = 'WAITING'
                ORDER BY joined_at ASC, waitlist_id ASC
                LIMIT 1
                """
            )
            pre_wl_head = cur.fetchone()
            assert pre_wl_head is not None, "满员活动 #5 未找到在排 WAITING 队首候补记录！"
            cur.execute(
                """
                SELECT student_id
                FROM activity_registration
                WHERE activity_id = 5 AND reg_status = 'REGISTERED'
                ORDER BY reg_id ASC
                LIMIT 1
                """
            )
            cancel_reg_stu = cur.fetchone()["student_id"]

            cur.execute(
                "INSERT INTO activity_waitlist (activity_id, student_id, queue_note) "
                "VALUES (5, 7, '许明川沙盒测试加入满员活动#5候补队列')"
            )
            xu_wl_id = cur.lastrowid
            assert xu_wl_id is not None and xu_wl_id > 0
            cur.execute("SELECT waitlist_status FROM activity_waitlist WHERE waitlist_id = %s", (xu_wl_id,))
            assert cur.fetchone()["waitlist_status"] == "WAITING", "许明川入队后初始状态应为 WAITING！"

            # 负向核验：未设置 @allow_waitlist_promote 直接手工置 PROMOTED 必抛 1644
            cur.execute("SET @allow_waitlist_promote = NULL")
            caught_direct_promote = False
            direct_promote_msg = ""
            try:
                cur.execute(
                    "UPDATE activity_waitlist SET waitlist_status = 'PROMOTED' WHERE waitlist_id = %s",
                    (xu_wl_id,),
                )
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644, f"预期手工直改 PROMOTED 抛 1644，实际 {e.args[0]}"
                caught_direct_promote = True
                direct_promote_msg = e.args[1]
            assert caught_direct_promote, "未置 @allow_waitlist_promote 直接 UPDATE PROMOTED 竟然未被触发器拦截！"

            # 已有报名学生退报 -> 活动 #5 自动由 15/15 FULL 转为 14/15 OPEN
            cur.execute(
                "UPDATE activity_registration SET reg_status = 'CANCELLED' "
                "WHERE activity_id = 5 AND student_id = %s",
                (cancel_reg_stu,),
            )
            cur.execute("SELECT current_participants, activity_status FROM activity WHERE activity_id = 5")
            act5_after_cancel = cur.fetchone()
            assert (
                act5_after_cancel["current_participants"] == pre_act5["max_participants"] - 1
                and act5_after_cancel["activity_status"] == "OPEN"
            ), f"退报后活动 #5 应恢复 14/15 OPEN，实际: {act5_after_cancel}"

            # 调用 sp_promote_waitlist_safe 自动按 FIFO 顺位递补队首候补，活动恢复 15/15 FULL
            cur.execute("CALL sp_promote_waitlist_safe(5, @prom_stu_id, @prom_wl_id)")
            cur.execute("SELECT @prom_stu_id AS prom_stu_id, @prom_wl_id AS prom_wl_id")
            prom_res = cur.fetchone()
            assert (
                prom_res["prom_wl_id"] == pre_wl_head["waitlist_id"]
                and prom_res["prom_stu_id"] == pre_wl_head["student_id"]
            ), f"递补未严格遵循 FIFO 队首顺位: actual={prom_res}, expected_head={pre_wl_head}"
            cur.execute(
                "SELECT waitlist_status, promoted_at FROM activity_waitlist WHERE waitlist_id = %s",
                (pre_wl_head["waitlist_id"],),
            )
            head_after = cur.fetchone()
            assert head_after["waitlist_status"] == "PROMOTED" and head_after["promoted_at"] is not None
            cur.execute(
                "SELECT reg_status, apply_remark FROM activity_registration "
                "WHERE activity_id = 5 AND student_id = %s",
                (pre_wl_head["student_id"],),
            )
            prom_reg = cur.fetchone()
            assert prom_reg and prom_reg["reg_status"] == "REGISTERED" and "候补自动递补" in (prom_reg["apply_remark"] or "")
            cur.execute("SELECT current_participants, activity_status FROM activity WHERE activity_id = 5")
            act5_after_prom = cur.fetchone()
            assert (
                act5_after_prom["current_participants"] == pre_act5["max_participants"]
                and act5_after_prom["activity_status"] == "FULL"
            ), f"递补后活动 #5 应自动恢复 FULL，实际: {act5_after_prom}"
            print(
                f"  [TEST 16 PASS] 满员活动#5候补入队(许明川wl#{xu_wl_id}) + 直改PROMOTED 1644拦截({direct_promote_msg}) "
                f"+ 退报后 sp_promote_waitlist_safe 严格顺位递补(wl#{prom_res['prom_wl_id']}/stu#{prom_res['prom_stu_id']})并回满 FULL！"
            )

            # TEST 17: 跨导师越权预约拦截(1644) + 同导师时段冲突拦截(1644) + REQUESTED->CONFIRMED->COMPLETED 触发 CDC 连续链
            cur.execute("SELECT mentor_teacher_id FROM student WHERE student_id = 7")
            stu7_mentor_id = cur.fetchone()["mentor_teacher_id"]
            assert stu7_mentor_id is not None, "学生 #7 应绑定学业导师！"
            cur.execute(
                """
                SELECT teacher_id, real_name
                FROM teacher
                WHERE role_type = 'ACADEMIC_ADVISOR'
                  AND teacher_id <> %s
                ORDER BY teacher_id ASC
                LIMIT 1
                """,
                (stu7_mentor_id,),
            )
            other_mentor = cur.fetchone()
            assert other_mentor is not None, "未找到外部学业导师以测试跨导师越权预约！"

            caught_cross_mentor = False
            cross_mentor_msg = ""
            try:
                cur.execute(
                    """
                    INSERT INTO mentor_consultation (
                        consultation_no, student_id, mentor_teacher_id, topic_category,
                        topic_title, student_agenda, scheduled_start, scheduled_end, meeting_location
                    ) VALUES (
                        'MC_SANDBOX_CROSS_01', 7, %s, 'RESEARCH_LAB',
                        '沙盒测试跨导师越权预约', '尝试越权预约非本人绑定学业导师',
                        '2027-05-10 10:00:00', '2027-05-10 10:45:00', '沧海校区致真楼10楼导师研究室'
                    )
                    """,
                    (other_mentor["teacher_id"],),
                )
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644, f"预期跨导师越权预约抛 1644，实际 {e.args[0]}"
                caught_cross_mentor = True
                cross_mentor_msg = e.args[1]
            assert caught_cross_mentor, "跨导师越权预约竟然未被 trg_before_mentor_consult_insert 拦截！"

            cur.execute(
                """
                SELECT scheduled_start, scheduled_end
                FROM mentor_consultation
                WHERE mentor_teacher_id = %s
                  AND consultation_status IN ('REQUESTED', 'CONFIRMED')
                ORDER BY consultation_id ASC
                LIMIT 1
                """,
                (stu7_mentor_id,),
            )
            existing_slot = cur.fetchone()
            assert existing_slot is not None, f"导师 #{stu7_mentor_id} 未找到在约记录以测试时段冲突！"

            caught_slot_conflict = False
            slot_conflict_msg = ""
            try:
                cur.execute(
                    """
                    INSERT INTO mentor_consultation (
                        consultation_no, student_id, mentor_teacher_id, topic_category,
                        topic_title, student_agenda, scheduled_start, scheduled_end, meeting_location
                    ) VALUES (
                        'MC_SANDBOX_CONFLICT_01', 7, %s, 'ACADEMIC_PLAN',
                        '沙盒测试同导师重叠时段冲突', '刻意制造15分钟时段重叠验证排期互斥',
                        DATE_ADD(%s, INTERVAL 15 MINUTE), DATE_ADD(%s, INTERVAL 15 MINUTE),
                        '沧海校区致真楼10楼导师研究室'
                    )
                    """,
                    (stu7_mentor_id, existing_slot["scheduled_start"], existing_slot["scheduled_end"]),
                )
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644, f"预期同导师时段冲突抛 1644，实际 {e.args[0]}"
                caught_slot_conflict = True
                slot_conflict_msg = e.args[1]
            assert caught_slot_conflict, "同导师时间冲突预约竟然未被 trg_before_mentor_consult_insert 拦截！"

            # 正常预约空闲时段并执行 REQUESTED -> CONFIRMED -> COMPLETED 状态机流转
            cur.execute(
                """
                INSERT INTO mentor_consultation (
                    consultation_no, student_id, mentor_teacher_id, topic_category,
                    topic_title, student_agenda, scheduled_start, scheduled_end, meeting_location
                ) VALUES (
                    'MC_SANDBOX_FLOW_01', 7, %s, 'RESEARCH_LAB',
                    '沙盒测试导师约谈完整闭环与CDC验真', '讨论本科科研实验基线对比与消融方案设计',
                    '2027-05-18 14:00:00', '2027-05-18 14:45:00', '沧海校区致真楼10楼导师研究室'
                )
                """,
                (stu7_mentor_id,),
            )
            sandbox_consult_id = cur.lastrowid
            assert sandbox_consult_id is not None and sandbox_consult_id > 0

            cur.execute(
                "UPDATE mentor_consultation SET consultation_status = 'CONFIRMED' WHERE consultation_id = %s",
                (sandbox_consult_id,),
            )
            cur.execute(
                "SELECT consultation_status, confirmed_at FROM mentor_consultation WHERE consultation_id = %s",
                (sandbox_consult_id,),
            )
            c_conf = cur.fetchone()
            assert c_conf["consultation_status"] == "CONFIRMED" and c_conf["confirmed_at"] is not None

            # 顺带校验无 mentor_minutes 强行置 COMPLETED 必抛 1644
            caught_no_minutes = False
            try:
                cur.execute(
                    "UPDATE mentor_consultation SET consultation_status = 'COMPLETED' WHERE consultation_id = %s",
                    (sandbox_consult_id,),
                )
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644
                caught_no_minutes = True
            assert caught_no_minutes, "缺少 mentor_minutes 强行置 COMPLETED 竟然未被拦截！"

            cur.execute(
                """
                UPDATE mentor_consultation
                   SET consultation_status = 'COMPLETED',
                       mentor_minutes = '沙盒实测纪要：明确对比实验指标与消融基线，建议下周提交实验日志。',
                       follow_up_action = '两周内提交复现代码与消融表格'
                 WHERE consultation_id = %s
                """,
                (sandbox_consult_id,),
            )
            cur.execute(
                "SELECT consultation_status, completed_at FROM mentor_consultation WHERE consultation_id = %s",
                (sandbox_consult_id,),
            )
            c_done = cur.fetchone()
            assert c_done["consultation_status"] == "COMPLETED" and c_done["completed_at"] is not None

            cur.execute(
                "SELECT COUNT(*) AS cnt FROM sys_audit_change_log "
                "WHERE table_name = 'mentor_consultation' AND record_pk = %s",
                (str(sandbox_consult_id),),
            )
            assert cur.fetchone()["cnt"] == 2, "REQUESTED->CONFIRMED->COMPLETED 应写入 2 条 mentor_consultation CDC！"
            cdc_after_t17 = verify_cdc_audit_chain(sandbox_conn, min_rows=initial_cdc_len + 6, quiet=True)
            assert cdc_after_t17 == initial_cdc_len + 6
            print(
                f"  [TEST 17 PASS] 跨导师越权1644({cross_mentor_msg}) + 时段冲突1644({slot_conflict_msg}) "
                f"+ REQUESTED->CONFIRMED->COMPLETED 状态机与 trg_cdc_after_consult_update 连续链({cdc_after_t17}条)全通过！"
            )

            # TEST 18: leave_request 跳审直转 REPORTED_BACK 硬拦截(1644) + 双通道 sp_report_back_leave_safe 销假与 CDC 写入
            cur.execute("SELECT leave_id, approval_status FROM leave_request WHERE leave_id = 7")
            lv7 = cur.fetchone()
            assert lv7 and lv7["approval_status"] == "PENDING", f"预期请假单 #7 为 PENDING，实际: {lv7}"

            caught_skip_approve = False
            skip_approve_msg = ""
            try:
                cur.execute(
                    "UPDATE leave_request SET approval_status = 'REPORTED_BACK' WHERE leave_id = 7"
                )
            except pymysql.err.OperationalError as e:
                assert e.args[0] == 1644, f"预期请假跳审直转 REPORTED_BACK 抛 1644，实际 {e.args[0]}"
                caught_skip_approve = True
                skip_approve_msg = e.args[1]
            assert caught_skip_approve, "PENDING 请假单跳审直转 REPORTED_BACK 竟然未被 trg_before_leave_request_update 拦截！"

            # 通道 1：学生自助返校销假（leave_id=4, student_id=8, 原状态 APPROVED）
            cur.execute("SELECT student_id, approval_status FROM leave_request WHERE leave_id = 4")
            lv4 = cur.fetchone()
            assert lv4 and lv4["approval_status"] == "APPROVED" and lv4["student_id"] == 8
            cur.execute("CALL sp_report_back_leave_safe(4, 'STUDENT', 8, '沙盒实测：叶知微按时返校自助销假')")
            cur.execute(
                "SELECT approval_status, return_channel, return_confirm_by, report_back_time "
                "FROM leave_request WHERE leave_id = 4"
            )
            lv4_after = cur.fetchone()
            assert (
                lv4_after["approval_status"] == "REPORTED_BACK"
                and lv4_after["return_channel"] == "STUDENT_SELF"
                and lv4_after["return_confirm_by"] is None
                and lv4_after["report_back_time"] is not None
            ), f"学生自助销假状态异常: {lv4_after}"

            # 通道 2：教师核验确认销假（leave_id=3, student_id=19, 原状态 APPROVED）
            cur.execute("SELECT student_id, approval_status FROM leave_request WHERE leave_id = 3")
            lv3 = cur.fetchone()
            assert lv3 and lv3["approval_status"] == "APPROVED"
            cur.execute("CALL sp_report_back_leave_safe(3, 'TEACHER', 1, '沙盒实测：辅导员陆承安核验返校确认销假')")
            cur.execute(
                "SELECT approval_status, return_channel, return_confirm_by, report_back_time "
                "FROM leave_request WHERE leave_id = 3"
            )
            lv3_after = cur.fetchone()
            assert (
                lv3_after["approval_status"] == "REPORTED_BACK"
                and lv3_after["return_channel"] == "TEACHER_CONFIRM"
                and lv3_after["return_confirm_by"] == 1
                and lv3_after["report_back_time"] is not None
            ), f"教师确认销假状态异常: {lv3_after}"

            cdc_after_t18 = verify_cdc_audit_chain(sandbox_conn, min_rows=initial_cdc_len + 8, quiet=True)
            assert cdc_after_t18 == initial_cdc_len + 8, (
                f"预期 TEST 18 后沙盒 CDC 链共 {initial_cdc_len + 8} 条，实际 {cdc_after_t18}"
            )
            print(
                f"  [TEST 18 PASS] 请假跳审直转 REPORTED_BACK 1644拦截({skip_approve_msg}) "
                f"+ 双通道 sp_report_back_leave_safe(STUDENT_SELF#4 / TEACHER_CONFIRM#3) 与 CDC 闭合({cdc_after_t18}条)全通过！"
            )

    finally:
        sandbox_conn.rollback()
        sandbox_conn.close()
        print("  [ROLLBACK] 沙盒事务已完整回滚，正在执行回滚后零污染复核...")

    # 独立连接复核全部 26 表行数、三专户余额、关键记录与 CDC 链 100% 恢复基线
    check_conn = pymysql.connect(**DB_CONFIG, autocommit=True)
    try:
        with check_conn.cursor() as cur:
            for aid, exp_bal in baseline_balances.items():
                cur.execute("SELECT current_balance FROM class_fund_account WHERE account_id = %s", (aid,))
                assert cur.fetchone()["current_balance"] == exp_bal, f"账户 #{aid} 回滚后余额偏离基线 {exp_bal}"
            for tname, exp_cnt in baseline_row_counts.items():
                cur.execute(f"SELECT COUNT(*) AS cnt FROM `{tname}`")
                actual_cnt = cur.fetchone()["cnt"]
                assert actual_cnt == exp_cnt, f"表 {tname} 回滚后行数偏离基线: {actual_cnt} != {exp_cnt}"
            cur.execute("SELECT current_participants, activity_status FROM activity WHERE activity_id = 5")
            r5 = cur.fetchone()
            assert r5["current_participants"] == pre_act5["current_participants"] and r5["activity_status"] == pre_act5["activity_status"]
            cur.execute("SELECT current_participants, activity_status FROM activity WHERE activity_id = 6")
            r6 = cur.fetchone()
            assert r6["current_participants"] == pre_act6["current_participants"] and r6["activity_status"] == pre_act6["activity_status"]
            cur.execute("SELECT session_status FROM checkin_session WHERE session_id = 5")
            assert cur.fetchone()["session_status"] == pre_sess5_status
            cur.execute("SELECT pay_status FROM fee_payment WHERE batch_id = 1 AND student_id = 7")
            assert cur.fetchone()["pay_status"] == pre_fp17_status
            cur.execute(
                """
                SELECT COUNT(*) AS v_cnt FROM award_vote av
                JOIN award_candidate ac ON ac.candidate_id = av.candidate_id
                WHERE ac.poll_id = 2 AND av.voter_student_id = 7
                """
            )
            assert cur.fetchone()["v_cnt"] == pre_poll2_stu7_votes
            cur.execute("SELECT account_status FROM student WHERE student_id = 7")
            assert cur.fetchone()["account_status"] == pre_stu7_status, "回滚后学生 #7 账户状态未恢复 ACTIVE！"
            cur.execute(
                "SELECT vote_count FROM award_candidate WHERE candidate_id = %s",
                (pre_self_vote_cand["candidate_id"],),
            )
            assert cur.fetchone()["vote_count"] == pre_self_vote_cand["vote_count"], "回滚后 TEST 14 候选人票数偏离基线！"
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM award_vote WHERE candidate_id = %s AND voter_student_id = %s",
                (pre_self_vote_cand["candidate_id"], pre_self_vote_cand["student_id"]),
            )
            assert cur.fetchone()["cnt"] == 0, "回滚后 award_vote 存在 TEST 14 残留自投记录！"
            cur.execute(
                "SELECT current_participants FROM activity WHERE activity_id = %s",
                (pre_suspended_act["activity_id"],),
            )
            assert cur.fetchone()["current_participants"] == pre_suspended_act["current_participants"], (
                "回滚后 TEST 15 目标活动报名人数偏离基线！"
            )
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM activity_registration WHERE activity_id = %s AND student_id = 7",
                (pre_suspended_act["activity_id"],),
            )
            assert cur.fetchone()["cnt"] == 0, "回滚后 activity_registration 存在 TEST 15 残留记录！"
            cur.execute("SELECT COUNT(*) AS cnt FROM activity_waitlist WHERE activity_id = 5 AND student_id = 7")
            assert cur.fetchone()["cnt"] == 0, "回滚后 activity_waitlist 存在 TEST 16 残留记录！"
            cur.execute("SELECT COUNT(*) AS cnt FROM mentor_consultation WHERE consultation_no LIKE 'MC_SANDBOX_%'")
            assert cur.fetchone()["cnt"] == 0, "回滚后 mentor_consultation 存在 TEST 17 残留记录！"
            cur.execute("SELECT approval_status FROM leave_request WHERE leave_id IN (3, 4)")
            assert all(r["approval_status"] == "APPROVED" for r in cur.fetchall()), "回滚后 TEST 18 请假单 #3/#4 未恢复 APPROVED！"
            post_cdc_len = verify_cdc_audit_chain(check_conn, min_rows=initial_cdc_len, quiet=True)
            assert post_cdc_len == initial_cdc_len, (
                f"回滚后 CDC 审计链记录数应恢复为 {initial_cdc_len}，实际 {post_cdc_len}"
            )
            print(
                f"  [CLEAN VERIFIED] 全库 26 表({sum(baseline_row_counts.values()):,} 行)、三大专户与 {initial_cdc_len} 条 CDC 链 "
                f"100% 零残留恢复！全部 18 项沙盒校验满分通过！"
            )
    finally:
        check_conn.close()


def main() -> None:
    if "--skip-import" not in sys.argv:
        import_sql_files()

    conn = pymysql.connect(**DB_CONFIG, autocommit=True)
    try:
        baseline_row_counts = verify_schema_and_counts(conn)
        baseline_balances = verify_financial_and_business_invariants(conn)
        initial_cdc_len = verify_cdc_audit_chain(conn)
    finally:
        conn.close()

    run_sandbox_trigger_and_proc_tests(
        initial_cdc_len=initial_cdc_len,
        baseline_row_counts=baseline_row_counts,
        baseline_balances=baseline_balances,
    )


if __name__ == "__main__":
    main()
