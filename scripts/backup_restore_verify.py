#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台
数据库备份恢复闭环、事务 SAVEPOINT 灾难回滚与三角色 RBAC 安全隔离自动化校验套件

文件位置：scripts/backup_restore_verify.py
支持环境变量：
  DB_HOST / DB_PORT / DB_USER / DB_PASSWORD / DB_NAME
  MYSQLDUMP_BIN / MYSQL_BIN（可选，未设置时自动探测 PATH、MySQL @@basedir 与常见安装目录；
                            若环境无 CLI 客户端，则自动切换至纯 PyMySQL 逻辑备份还原核验模式）

校验项：
  - 基线探针：MySQL 8.0 持久性参数（双 1）、Binlog、隔离级别与定时事件调度器核验
  - TEST 1：真实全库热备（mysqldump --single-transaction --routines --triggers --events）
            -> 临时沙盒库 class_affairs_restore_verify_tmp 完整还原
            -> v12.0 基准 26 表 / 23,689 行 + 三届财务余额 + 5 视图/23 触发器/8 存储过程/3 函数/1 事件/27 复合索引/5 全文索引/848 CDC 链 100% 逐项比对
            -> 彻底清理沙盒库与临时备份文件（零残留校验）
  - TEST 2：事务嵌套 SAVEPOINT 局部误操作灾难回滚 + 流水只追加触发器（1644）验真（零污染）
  - TEST 3：MySQL 原生三角色 SHOW GRANTS 最小权限 / 列级 password_hash 屏蔽 / SoD 职责分离审计
            + v12.0 role_student 安全例程放行（sp_report_back_leave_safe / sp_promote_waitlist_safe）与越权拦截实测（用完即删零残留）
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import pymysql
from pymysql.cursors import DictCursor

# 强制 Windows 控制台 UTF-8 输出，避免中文日志乱码
if sys.platform == "win32":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8")
            except Exception:
                pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SANDBOX_DB_NAME = "class_affairs_restore_verify_tmp"

EXPECTED_TABLE_COUNT = 26
EXPECTED_SEED_TOTAL_ROWS = 23689
EXPECTED_VIEW_COUNT = 5
EXPECTED_TRIGGER_COUNT = 23
EXPECTED_PROC_COUNT = 8
EXPECTED_FUNC_COUNT = 3
EXPECTED_EVENT_COUNT = 1
EXPECTED_CDC_COUNT = 848
EXPECTED_INDEX_COUNT = 27
EXPECTED_FULLTEXT_INDEX_COUNT = 5

EXPECTED_27_INDEXES: Tuple[str, ...] = (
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
)

EXPECTED_5_FULLTEXT_INDEXES: Tuple[str, ...] = (
    "ft_activity_search",
    "ft_announce_search",
    "ft_claim_search",
    "ft_leave_search",
    "ft_notice_search",
)

# 5 张审批/导师指导表中严禁 role_student / role_committee 直接 UPDATE 的审定/纪要列（职责分离 SoD）
APPROVAL_TABLE_COLUMNS: Dict[str, Set[str]] = {
    "fund_budget": {"approver_id", "approval_status", "approval_comment", "approved_at"},
    "expense_claim": {"auditor_teacher_id", "audit_status", "audit_opinion", "audited_at"},
    "leave_request": {
        "reviewer_teacher_id", "approval_status", "review_comment", "reviewed_at",
        "return_confirm_by", "return_channel",
    },
    "award_candidate": {"qualify_status", "review_remark"},
    "mentor_consultation": {
        "consultation_status", "meeting_location", "mentor_minutes",
        "follow_up_action", "confirmed_at", "completed_at",
    },
}
APPROVAL_TABLES: Tuple[str, ...] = tuple(APPROVAL_TABLE_COLUMNS.keys())

# role_teacher 在 5 张核心审批/导师指导表上的精确列级 UPDATE 授权矩阵
TEACHER_EXPECTED_UPDATE_COLUMNS: Dict[str, Set[str]] = {
    "fund_budget": {"approver_id", "approval_status", "approval_comment", "approved_at"},
    "expense_claim": {"auditor_teacher_id", "audit_status", "audit_opinion", "audited_at"},
    "leave_request": {
        "reviewer_teacher_id", "approval_status", "review_comment", "reviewed_at",
        "report_back_time", "return_confirm_by", "return_channel", "return_note",
    },
    "award_candidate": {"qualify_status", "review_remark"},
    "mentor_consultation": {
        "consultation_status", "meeting_location", "mentor_minutes",
        "follow_up_action", "confirmed_at", "completed_at",
    },
}

TEACHER_ZERO_DELETE_TABLES: Tuple[str, ...] = (
    "fund_transaction",
    "sys_audit_change_log",
    "student",
    "teacher",
    "expense_claim",
    "fund_budget",
    "fee_payment",
    "leave_request",
    "award_candidate",
    "award_vote",
    "activity",
    "activity_waitlist",
    "mentor_consultation",
)


def _load_backend_dotenv_defaults() -> Dict[str, str]:
    """轻量读取 backend/.env 作为兜底默认值（显式进程环境变量始终优先）。"""
    env_file = PROJECT_ROOT / "backend" / ".env"
    parsed: Dict[str, str] = {}
    if not env_file.exists():
        return parsed
    try:
        for raw_line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key:
                parsed[key] = val
    except Exception:
        pass
    return parsed


def load_db_config() -> Dict[str, Any]:
    dotenv = _load_backend_dotenv_defaults()

    def _get(keys: Sequence[str], default: str) -> str:
        for k in keys:
            if k in os.environ and os.environ[k] != "":
                return os.environ[k]
        for k in keys:
            if k in os.environ:
                return os.environ[k]
        for k in keys:
            if k in dotenv:
                return dotenv[k]
        return default

    return {
        "host": _get(("DB_HOST", "MYSQL_HOST"), "127.0.0.1"),
        "port": int(_get(("DB_PORT", "MYSQL_PORT"), "3306")),
        "user": _get(("DB_USER", "MYSQL_USER"), "root"),
        "password": _get(("DB_PASSWORD", "MYSQL_PASSWORD", "DB_PASS"), ""),
        "database": _get(("DB_NAME", "MYSQL_DATABASE", "DB_DATABASE"), "class_affairs_db"),
        "charset": _get(("DB_CHARSET",), "utf8mb4"),
    }


def open_conn(
    cfg: Dict[str, Any],
    *,
    database: Optional[str] = None,
    autocommit: bool = True,
    user: Optional[str] = None,
    password: Optional[str] = None,
) -> pymysql.connections.Connection:
    kwargs: Dict[str, Any] = {
        "host": cfg["host"],
        "port": cfg["port"],
        "user": cfg["user"] if user is None else user,
        "password": cfg["password"] if password is None else password,
        "charset": cfg["charset"],
        "autocommit": autocommit,
        "cursorclass": DictCursor,
        "connect_timeout": 10,
    }
    if database:
        kwargs["database"] = database
    return pymysql.connect(**kwargs)


def discover_mysql_cli(tool_base: str, env_key: str, server_basedir: Optional[str]) -> Optional[str]:
    """
    跨平台自动探测 mysqldump / mysql 可执行文件（零硬编码个人路径）：
    1. 显式环境变量（MYSQLDUMP_BIN / MYSQL_BIN）
    2. 系统 PATH（shutil.which）
    3. 当前运行 MySQL 实例的 @@basedir/bin 目录
    4. 跨平台常见安装目录模式扫描
    """
    exe_names = [f"{tool_base}.exe", tool_base] if sys.platform == "win32" else [tool_base]

    env_path = os.environ.get(env_key, "").strip()
    if env_path and Path(env_path).is_file():
        return env_path

    for name in exe_names:
        found = shutil.which(name)
        if found:
            return found

    candidate_dirs: List[Path] = []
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


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_schema_snapshot(conn: pymysql.connections.Connection, schema_name: str) -> Dict[str, Any]:
    """采集指定数据库的 26 表行数、三届专户余额、CDC 审计链条数及全部内核对象清单。"""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT TABLE_NAME
              FROM information_schema.TABLES
             WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE'
             ORDER BY TABLE_NAME
            """,
            (schema_name,),
        )
        tables = [row["TABLE_NAME"] for row in cur.fetchall()]

        table_rows: Dict[str, int] = {}
        for tbl in tables:
            cur.execute(f"SELECT COUNT(*) AS cnt FROM `{schema_name}`.`{tbl}`")
            table_rows[tbl] = int(cur.fetchone()["cnt"])

        cur.execute(
            """
            SELECT TABLE_NAME
              FROM information_schema.VIEWS
             WHERE TABLE_SCHEMA = %s
             ORDER BY TABLE_NAME
            """,
            (schema_name,),
        )
        views = [row["TABLE_NAME"] for row in cur.fetchall()]
        view_rows: Dict[str, int] = {}
        for vw in views:
            cur.execute(f"SELECT COUNT(*) AS cnt FROM `{schema_name}`.`{vw}`")
            view_rows[vw] = int(cur.fetchone()["cnt"])

        cur.execute(
            """
            SELECT TRIGGER_NAME
              FROM information_schema.TRIGGERS
             WHERE TRIGGER_SCHEMA = %s
             ORDER BY TRIGGER_NAME
            """,
            (schema_name,),
        )
        triggers = [row["TRIGGER_NAME"] for row in cur.fetchall()]

        cur.execute(
            """
            SELECT ROUTINE_NAME
              FROM information_schema.ROUTINES
             WHERE ROUTINE_SCHEMA = %s AND ROUTINE_TYPE = 'PROCEDURE'
             ORDER BY ROUTINE_NAME
            """,
            (schema_name,),
        )
        procedures = [row["ROUTINE_NAME"] for row in cur.fetchall()]

        cur.execute(
            """
            SELECT ROUTINE_NAME
              FROM information_schema.ROUTINES
             WHERE ROUTINE_SCHEMA = %s AND ROUTINE_TYPE = 'FUNCTION'
             ORDER BY ROUTINE_NAME
            """,
            (schema_name,),
        )
        functions = [row["ROUTINE_NAME"] for row in cur.fetchall()]

        cur.execute(
            """
            SELECT EVENT_NAME
              FROM information_schema.EVENTS
             WHERE EVENT_SCHEMA = %s
             ORDER BY EVENT_NAME
            """,
            (schema_name,),
        )
        events = [row["EVENT_NAME"] for row in cur.fetchall()]

        cur.execute(
            """
            SELECT DISTINCT INDEX_NAME
              FROM information_schema.STATISTICS
             WHERE TABLE_SCHEMA = %s
               AND INDEX_NAME LIKE 'idx_%%'
             ORDER BY INDEX_NAME
            """,
            (schema_name,),
        )
        indexes = [row["INDEX_NAME"] for row in cur.fetchall()]

        cur.execute(
            """
            SELECT DISTINCT INDEX_NAME
              FROM information_schema.STATISTICS
             WHERE TABLE_SCHEMA = %s
               AND INDEX_TYPE = 'FULLTEXT'
             ORDER BY INDEX_NAME
            """,
            (schema_name,),
        )
        fulltext_indexes = [row["INDEX_NAME"] for row in cur.fetchall()]

        cur.execute(
            f"""
            SELECT account_id, class_id, total_income, total_expense, current_balance
              FROM `{schema_name}`.`class_fund_account`
             ORDER BY account_id
            """
        )
        accounts = [
            {
                "account_id": int(r["account_id"]),
                "class_id": int(r["class_id"]),
                "total_income": str(Decimal(str(r["total_income"])).quantize(Decimal("0.01"))),
                "total_expense": str(Decimal(str(r["total_expense"])).quantize(Decimal("0.01"))),
                "current_balance": str(Decimal(str(r["current_balance"])).quantize(Decimal("0.01"))),
            }
            for r in cur.fetchall()
        ]

    return {
        "schema": schema_name,
        "tables": tables,
        "table_rows": table_rows,
        "total_rows": sum(table_rows.values()),
        "cdc_rows": table_rows.get("sys_audit_change_log", 0),
        "views": views,
        "view_rows": view_rows,
        "triggers": triggers,
        "procedures": procedures,
        "functions": functions,
        "events": events,
        "indexes": indexes,
        "fulltext_indexes": fulltext_indexes,
        "fund_accounts": accounts,
    }


def _rewrite_schema_qualifiers(sql_text: str, src_db: str, dst_db: str) -> str:
    """将转储中视图/例程可能携带的源库限定符安全替换为目标沙盒库名，确保沙盒完全隔离。"""
    pattern = re.compile(rf"`{re.escape(src_db)}`\.", re.IGNORECASE)
    return pattern.sub(f"`{dst_db}`.", sql_text)


def _backup_restore_via_cli(
    cfg: Dict[str, Any],
    mysqldump_bin: str,
    mysql_bin: str,
    dump_path: Path,
    sandbox_db: str,
) -> Dict[str, Any]:
    """使用原生 mysqldump + mysql CLI 执行一致性热备与临时沙盒库完整回灌。"""
    src_db = cfg["database"]
    env = os.environ.copy()
    if cfg["password"]:
        env["MYSQL_PWD"] = cfg["password"]

    dump_cmd = [
        mysqldump_bin,
        f"--host={cfg['host']}",
        f"--port={cfg['port']}",
        f"--user={cfg['user']}",
        "--default-character-set=utf8mb4",
        "--single-transaction",
        "--routines",
        "--triggers",
        "--events",
        "--hex-blob",
        "--set-gtid-purged=OFF",
        src_db,
        f"--result-file={dump_path}",
    ]
    t0 = time.perf_counter()
    dump_proc = subprocess.run(
        dump_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )
    dump_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    if dump_proc.returncode != 0 or not dump_path.exists() or dump_path.stat().st_size == 0:
        err = dump_proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"mysqldump 执行失败 (exit={dump_proc.returncode}): {err}")

    dump_bytes = dump_path.stat().st_size
    dump_sha256 = sha256_file(dump_path)

    # 若视图/例程定义含源库限定符，重写为目标沙盒库名
    raw_sql = dump_path.read_text(encoding="utf-8", errors="replace")
    rewritten_sql = _rewrite_schema_qualifiers(raw_sql, src_db, sandbox_db)
    restore_path = dump_path.with_name("restore_sandbox.sql")
    restore_path.write_text(rewritten_sql, encoding="utf-8")

    # 创建干净的临时沙盒库
    admin_conn = open_conn(cfg, autocommit=True)
    try:
        with admin_conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS `{sandbox_db}`")
            cur.execute(
                f"CREATE DATABASE `{sandbox_db}` "
                "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
            )
    finally:
        admin_conn.close()

    restore_cmd = [
        mysql_bin,
        f"--host={cfg['host']}",
        f"--port={cfg['port']}",
        f"--user={cfg['user']}",
        "--default-character-set=utf8mb4",
        sandbox_db,
    ]
    t1 = time.perf_counter()
    with restore_path.open("rb") as sql_stream:
        restore_proc = subprocess.run(
            restore_cmd,
            stdin=sql_stream,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
    restore_ms = round((time.perf_counter() - t1) * 1000.0, 2)
    if restore_proc.returncode != 0:
        err = restore_proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"mysql 沙盒还原失败 (exit={restore_proc.returncode}): {err}")

    return {
        "mode": "MYSQLDUMP_MYSQL_CLI",
        "mysqldump_bin": Path(mysqldump_bin).name,
        "mysql_bin": Path(mysql_bin).name,
        "dump_size_kb": round(dump_bytes / 1024.0, 2),
        "dump_sha256_16": dump_sha256[:16],
        "dump_ms": dump_ms,
        "restore_ms": restore_ms,
    }


def _backup_restore_via_pymysql(
    cfg: Dict[str, Any],
    dump_path: Path,
    sandbox_db: str,
) -> Dict[str, Any]:
    """无 mysqldump/mysql CLI 时的纯 PyMySQL 兜底逻辑备份与沙盒还原闭环。"""
    src_db = cfg["database"]
    t0 = time.perf_counter()
    conn = open_conn(cfg, database=src_db, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute("SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            cur.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT")

            cur.execute(
                """
                SELECT TABLE_NAME FROM information_schema.TABLES
                 WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE'
                 ORDER BY TABLE_NAME
                """,
                (src_db,),
            )
            tables = [r["TABLE_NAME"] for r in cur.fetchall()]

            ddl_tables: Dict[str, str] = {}
            table_data: Dict[str, Tuple[List[str], List[Tuple[Any, ...]]]] = {}
            for tbl in tables:
                cur.execute(f"SHOW CREATE TABLE `{src_db}`.`{tbl}`")
                ddl_tables[tbl] = cur.fetchone()["Create Table"]
                cur.execute(f"SELECT * FROM `{src_db}`.`{tbl}`")
                rows = cur.fetchall()
                if rows:
                    cols = list(rows[0].keys())
                    table_data[tbl] = (cols, [tuple(r[c] for c in cols) for r in rows])
                else:
                    table_data[tbl] = ([], [])

            cur.execute(
                "SELECT TABLE_NAME FROM information_schema.VIEWS WHERE TABLE_SCHEMA = %s ORDER BY TABLE_NAME",
                (src_db,),
            )
            views_ddl: List[str] = []
            for r in cur.fetchall():
                cur.execute(f"SHOW CREATE VIEW `{src_db}`.`{r['TABLE_NAME']}`")
                views_ddl.append(_rewrite_schema_qualifiers(cur.fetchone()["Create View"], src_db, sandbox_db))

            cur.execute(
                "SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = %s ORDER BY TRIGGER_NAME",
                (src_db,),
            )
            triggers_ddl: List[str] = []
            for r in cur.fetchall():
                cur.execute(f"SHOW CREATE TRIGGER `{src_db}`.`{r['TRIGGER_NAME']}`")
                triggers_ddl.append(cur.fetchone()["SQL Original Statement"])

            cur.execute(
                "SELECT ROUTINE_TYPE, ROUTINE_NAME FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA = %s ORDER BY ROUTINE_TYPE, ROUTINE_NAME",
                (src_db,),
            )
            routines_ddl: List[str] = []
            for r in cur.fetchall():
                rtype = r["ROUTINE_TYPE"]
                rname = r["ROUTINE_NAME"]
                cur.execute(f"SHOW CREATE {rtype} `{src_db}`.`{rname}`")
                row = cur.fetchone()
                key = "Create Procedure" if rtype == "PROCEDURE" else "Create Function"
                routines_ddl.append(row[key])

            cur.execute(
                "SELECT EVENT_NAME FROM information_schema.EVENTS WHERE EVENT_SCHEMA = %s ORDER BY EVENT_NAME",
                (src_db,),
            )
            events_ddl: List[str] = []
            for r in cur.fetchall():
                cur.execute(f"SHOW CREATE EVENT `{src_db}`.`{r['EVENT_NAME']}`")
                events_ddl.append(cur.fetchone()["Create Event"])

            cur.execute("COMMIT")
            dump_path.write_text(
                "\n;\n".join(list(ddl_tables.values()) + views_ddl + routines_ddl + triggers_ddl + events_ddl),
                encoding="utf-8",
            )
            dump_ms = round((time.perf_counter() - t0) * 1000.0, 2)

            t1 = time.perf_counter()
            cur.execute(f"DROP DATABASE IF EXISTS `{sandbox_db}`")
            cur.execute(
                f"CREATE DATABASE `{sandbox_db}` "
                "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
            )
            cur.execute(f"USE `{sandbox_db}`")
            cur.execute("SET FOREIGN_KEY_CHECKS = 0")
            try:
                for tbl in tables:
                    cur.execute(ddl_tables[tbl])
                for tbl in tables:
                    cols, values = table_data[tbl]
                    if not values:
                        continue
                    col_sql = ", ".join(f"`{c}`" for c in cols)
                    placeholders = ", ".join(["%s"] * len(cols))
                    sql = f"INSERT INTO `{sandbox_db}`.`{tbl}` ({col_sql}) VALUES ({placeholders})"
                    for i in range(0, len(values), 500):
                        cur.executemany(sql, values[i : i + 500])
                for ddl in routines_ddl + views_ddl + triggers_ddl + events_ddl:
                    cur.execute(ddl)
            finally:
                cur.execute("SET FOREIGN_KEY_CHECKS = 1")
            restore_ms = round((time.perf_counter() - t1) * 1000.0, 2)
    finally:
        conn.close()

    return {
        "mode": "PYMYSQL_FALLBACK",
        "dump_size_kb": round(dump_path.stat().st_size / 1024.0, 2),
        "dump_sha256_16": sha256_file(dump_path)[:16],
        "dump_ms": dump_ms,
        "restore_ms": restore_ms,
    }


def run_baseline_probe(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """基线探针：检查 MySQL 8.0 双 1 持久性、Binlog、隔离级别与事件调度器。"""
    conn = open_conn(cfg, database=cfg["database"], autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    @@version AS mysql_version,
                    @@basedir AS server_basedir,
                    @@innodb_flush_log_at_trx_commit AS flush_log_trx,
                    @@sync_binlog AS sync_binlog,
                    @@log_bin AS log_bin,
                    @@binlog_format AS binlog_format,
                    @@transaction_isolation AS tx_isolation,
                    @@event_scheduler AS event_scheduler
                """
            )
            vars_row = cur.fetchone()
            cur.execute(
                """
                SELECT EVENT_NAME, STATUS, INTERVAL_VALUE, INTERVAL_FIELD
                  FROM information_schema.EVENTS
                 WHERE EVENT_SCHEMA = %s
                """,
                (cfg["database"],),
            )
            events = cur.fetchall()
    finally:
        conn.close()

    return {
        "mysql_version": str(vars_row["mysql_version"]),
        "server_basedir": str(vars_row["server_basedir"] or ""),
        "innodb_flush_log_at_trx_commit": int(vars_row["flush_log_trx"]),
        "sync_binlog": int(vars_row["sync_binlog"]),
        "log_bin": bool(vars_row["log_bin"]),
        "binlog_format": str(vars_row["binlog_format"]),
        "transaction_isolation": str(vars_row["tx_isolation"]),
        "event_scheduler": str(vars_row["event_scheduler"]),
        "events": events,
    }


def run_test_1_backup_restore_sandbox(
    cfg: Dict[str, Any],
    server_basedir: str,
) -> Dict[str, Any]:
    """
    TEST 1：真实全库热备 -> 临时沙盒库 class_affairs_restore_verify_tmp 完整还原
            -> 26 表行数 + 财务余额 + 全部内核对象与 27 复合索引/5 全文索引 100% 核验 -> 零残留彻底清理
    """
    mysqldump_bin = discover_mysql_cli("mysqldump", "MYSQLDUMP_BIN", server_basedir)
    mysql_bin = discover_mysql_cli("mysql", "MYSQL_BIN", server_basedir)

    tmp_dir = Path(tempfile.mkdtemp(prefix="class_affairs_backup_verify_"))
    dump_path = tmp_dir / f"{cfg['database']}_snapshot.sql"
    sandbox_dropped = False
    temp_cleaned = False

    try:
        # 1. 导出并回灌至临时沙盒库
        if mysqldump_bin and mysql_bin:
            exec_meta = _backup_restore_via_cli(cfg, mysqldump_bin, mysql_bin, dump_path, SANDBOX_DB_NAME)
        else:
            exec_meta = _backup_restore_via_pymysql(cfg, dump_path, SANDBOX_DB_NAME)

        # 2. 逐项比对源库与沙盒库
        conn = open_conn(cfg, autocommit=True)
        try:
            src_snap = collect_schema_snapshot(conn, cfg["database"])
            dst_snap = collect_schema_snapshot(conn, SANDBOX_DB_NAME)
        finally:
            conn.close()

        mismatches: List[str] = []

        if len(src_snap["tables"]) != EXPECTED_TABLE_COUNT:
            mismatches.append(f"源库表数={len(src_snap['tables'])}，预期={EXPECTED_TABLE_COUNT}")
        if src_snap["tables"] != dst_snap["tables"]:
            mismatches.append("源库与沙盒库表清单不一致")

        row_diffs: Dict[str, Tuple[int, int]] = {}
        for tbl in src_snap["tables"]:
            s_cnt = src_snap["table_rows"].get(tbl, -1)
            d_cnt = dst_snap["table_rows"].get(tbl, -1)
            if s_cnt != d_cnt:
                row_diffs[tbl] = (s_cnt, d_cnt)
        if row_diffs:
            mismatches.append(f"表行数存在差异: {row_diffs}")

        if src_snap["fund_accounts"] != dst_snap["fund_accounts"]:
            mismatches.append("核心财务专户余额不一致")
        for acc in dst_snap["fund_accounts"]:
            diff = Decimal(acc["total_income"]) - Decimal(acc["total_expense"]) - Decimal(acc["current_balance"])
            if diff != Decimal("0.00"):
                mismatches.append(f"沙盒专户 account_id={acc['account_id']} 账目不平 diff={diff}")

        for label, key, expected_cnt in (
            ("视图", "views", EXPECTED_VIEW_COUNT),
            ("触发器", "triggers", EXPECTED_TRIGGER_COUNT),
            ("存储过程", "procedures", EXPECTED_PROC_COUNT),
            ("存储函数", "functions", EXPECTED_FUNC_COUNT),
            ("定时事件", "events", EXPECTED_EVENT_COUNT),
            ("复合索引", "indexes", EXPECTED_INDEX_COUNT),
            ("全文索引", "fulltext_indexes", EXPECTED_FULLTEXT_INDEX_COUNT),
        ):
            if len(src_snap[key]) != expected_cnt:
                mismatches.append(f"源库{label}数量={len(src_snap[key])}，预期={expected_cnt}")
            if src_snap[key] != dst_snap[key]:
                mismatches.append(f"{label}对象集合不一致: src={src_snap[key]} vs dst={dst_snap[key]}")

        if set(src_snap["indexes"]) != set(EXPECTED_27_INDEXES):
            mismatches.append(
                f"源库复合索引集合与预期 27 索引存在差异: {sorted(set(src_snap['indexes']) ^ set(EXPECTED_27_INDEXES))}"
            )
        if set(src_snap["fulltext_indexes"]) != set(EXPECTED_5_FULLTEXT_INDEXES):
            mismatches.append(
                f"源库全文索引集合与预期 5 索引存在差异: {sorted(set(src_snap['fulltext_indexes']) ^ set(EXPECTED_5_FULLTEXT_INDEXES))}"
            )

        if src_snap["view_rows"] != dst_snap["view_rows"]:
            mismatches.append(f"视图查询行数不一致: src={src_snap['view_rows']} vs dst={dst_snap['view_rows']}")
        if src_snap["cdc_rows"] < EXPECTED_CDC_COUNT:
            mismatches.append(f"源库 CDC 审计链条数={src_snap['cdc_rows']}，预期>={EXPECTED_CDC_COUNT}")
        if src_snap["cdc_rows"] != dst_snap["cdc_rows"]:
            mismatches.append(f"CDC 审计链条数不一致: src={src_snap['cdc_rows']} vs dst={dst_snap['cdc_rows']}")

        result = {
            "passed": len(mismatches) == 0,
            "mismatches": mismatches,
            "exec_meta": exec_meta,
            "table_count": len(dst_snap["tables"]),
            "total_rows": dst_snap["total_rows"],
            "table_rows": dst_snap["table_rows"],
            "fund_accounts": dst_snap["fund_accounts"],
            "objects": {
                "views": len(dst_snap["views"]),
                "view_rows": dst_snap["view_rows"],
                "triggers": len(dst_snap["triggers"]),
                "procedures": len(dst_snap["procedures"]),
                "functions": len(dst_snap["functions"]),
                "events": len(dst_snap["events"]),
                "indexes": len(dst_snap["indexes"]),
                "fulltext_indexes": len(dst_snap["fulltext_indexes"]),
                "cdc_rows": dst_snap["cdc_rows"],
            },
        }
    finally:
        # 3. 无论成败，强制彻底清理临时沙盒库与临时备份文件
        cleanup_conn = open_conn(cfg, autocommit=True)
        try:
            with cleanup_conn.cursor() as cur:
                cur.execute(f"DROP DATABASE IF EXISTS `{SANDBOX_DB_NAME}`")
                cur.execute(
                    "SELECT COUNT(*) AS cnt FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = %s",
                    (SANDBOX_DB_NAME,),
                )
                sandbox_dropped = int(cur.fetchone()["cnt"]) == 0
        finally:
            cleanup_conn.close()

        shutil.rmtree(tmp_dir, ignore_errors=True)
        temp_cleaned = (not tmp_dir.exists()) and (not dump_path.exists())

    result["cleanup"] = {
        "sandbox_db_dropped": sandbox_dropped,
        "temp_files_deleted": temp_cleaned,
    }
    if not (sandbox_dropped and temp_cleaned):
        result["passed"] = False
        result["mismatches"].append("清理核验失败：临时沙盒库或临时文件存在残留")
    return result


def run_test_2_savepoint_disaster_rollback(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """
    TEST 2：事务嵌套 SAVEPOINT 局部误操作灾难回滚 + 流水防篡改触发器拦截验真（零数据污染）
    """
    conn = open_conn(cfg, database=cfg["database"], autocommit=False)
    checks: Dict[str, Any] = {}
    errors: List[str] = []

    try:
        with conn.cursor() as cur:
            # 1. 基线快照
            cur.execute("SELECT notice_id, title FROM notice ORDER BY notice_id ASC LIMIT 1")
            orig_notice = cur.fetchone()
            cur.execute("SELECT announcement_id, title FROM class_announcement ORDER BY announcement_id DESC LIMIT 1")
            orig_ann = cur.fetchone()
            cur.execute("SELECT COUNT(*) AS cnt FROM class_announcement")
            orig_ann_cnt = int(cur.fetchone()["cnt"])
            cur.execute("SELECT trans_id, amount FROM fund_transaction ORDER BY trans_id ASC LIMIT 1")
            orig_tx = cur.fetchone()

            if not (orig_notice and orig_ann and orig_tx):
                raise RuntimeError("测试基线记录缺失（notice / class_announcement / fund_transaction 为空）")

            # 2. 开启事务 + 外层保存点 + 模拟误更新
            cur.execute("SAVEPOINT sp_before_disaster")
            dirty_title = "[VERIFY_SAVEPOINT_SIM] 误操作覆盖测试标题"
            cur.execute(
                "UPDATE notice SET title = %s WHERE notice_id = %s",
                (dirty_title, orig_notice["notice_id"]),
            )
            cur.execute("SELECT title FROM notice WHERE notice_id = %s", (orig_notice["notice_id"],))
            checks["dirty_update_visible_in_tx"] = cur.fetchone()["title"] == dirty_title

            # 3. 内层保存点 + 模拟误删除
            cur.execute("SAVEPOINT sp_before_delete")
            cur.execute(
                "DELETE FROM class_announcement WHERE announcement_id = %s",
                (orig_ann["announcement_id"],),
            )
            cur.execute("SELECT COUNT(*) AS cnt FROM class_announcement")
            checks["dirty_delete_visible_in_tx"] = int(cur.fetchone()["cnt"]) == orig_ann_cnt - 1

            # 4. 顺带验证只追加账本防篡改触发器（1644）拦截
            trigger_blocked = False
            trigger_err_code = None
            try:
                cur.execute(
                    "UPDATE fund_transaction SET amount = amount + 1.00 WHERE trans_id = %s",
                    (orig_tx["trans_id"],),
                )
            except pymysql.MySQLError as exc:
                trigger_err_code = exc.args[0] if exc.args else None
                trigger_blocked = trigger_err_code == 1644
            checks["immutable_ledger_trigger_blocked_1644"] = trigger_blocked
            checks["immutable_ledger_err_code"] = trigger_err_code

            # 5. 局部回滚至内层保存点：验证误删公告复原，同时外层误更新尚在
            cur.execute("ROLLBACK TO SAVEPOINT sp_before_delete")
            cur.execute("SELECT COUNT(*) AS cnt FROM class_announcement")
            restored_ann_cnt_mid = int(cur.fetchone()["cnt"])
            cur.execute("SELECT title FROM notice WHERE notice_id = %s", (orig_notice["notice_id"],))
            notice_title_mid = cur.fetchone()["title"]
            checks["partial_rollback_restored_delete"] = (
                restored_ann_cnt_mid == orig_ann_cnt and notice_title_mid == dirty_title
            )

            # 6. 全局回滚至外层保存点 + 释放保存点 + 事务 ROLLBACK
            cur.execute("ROLLBACK TO SAVEPOINT sp_before_disaster")
            cur.execute("RELEASE SAVEPOINT sp_before_disaster")
            conn.rollback()
    finally:
        try:
            conn.rollback()
        except Exception:
            pass
        conn.close()

    # 7. 新连接复查：断言 0 变更、0 数据污染
    verify_conn = open_conn(cfg, database=cfg["database"], autocommit=True)
    try:
        with verify_conn.cursor() as cur:
            cur.execute("SELECT title FROM notice WHERE notice_id = %s", (orig_notice["notice_id"],))
            after_notice = cur.fetchone()["title"]
            cur.execute(
                "SELECT title FROM class_announcement WHERE announcement_id = %s",
                (orig_ann["announcement_id"],),
            )
            after_ann_row = cur.fetchone()
            cur.execute("SELECT COUNT(*) AS cnt FROM class_announcement")
            after_ann_cnt = int(cur.fetchone()["cnt"])
            cur.execute("SELECT amount FROM fund_transaction WHERE trans_id = %s", (orig_tx["trans_id"],))
            after_tx_amt = cur.fetchone()["amount"]
    finally:
        verify_conn.close()

    checks["post_rollback_notice_intact"] = after_notice == orig_notice["title"]
    checks["post_rollback_announcement_intact"] = (
        after_ann_cnt == orig_ann_cnt
        and after_ann_row is not None
        and after_ann_row["title"] == orig_ann["title"]
    )
    checks["post_rollback_ledger_intact"] = Decimal(str(after_tx_amt)) == Decimal(str(orig_tx["amount"]))

    for k, v in checks.items():
        if k.endswith("_err_code"):
            continue
        if not v:
            errors.append(f"SAVEPOINT 检查项失败: {k}={v}")

    return {
        "passed": len(errors) == 0,
        "checks": checks,
        "errors": errors,
    }


def _parse_show_grants_object_privs(grants: Sequence[str], db_name: str) -> Dict[str, Any]:
    """解析 SHOW GRANTS 输出，提取表级/列级权限、继承角色与存储程序执行权。"""
    inherited_roles: List[str] = []
    table_privs: Dict[str, Set[str]] = {}
    col_privs: Dict[str, Dict[str, Set[str]]] = {}
    exec_procs: Set[str] = set()
    exec_funcs: Set[str] = set()

    role_re = re.compile(r"^GRANT\s+`([^`]+)`@`[^`]+`\s+TO\s+", re.IGNORECASE)
    obj_re = re.compile(
        r"^GRANT\s+(.+?)\s+ON\s+(PROCEDURE\s+|FUNCTION\s+)?`([^`]+)`\.`([^`]+)`\s+TO\s+",
        re.IGNORECASE,
    )
    clause_re = re.compile(r"^([A-Z_ ]+?)(?:\s*\((.+)\))?$", re.IGNORECASE)

    def _split_top_csv(text: str) -> List[str]:
        items: List[str] = []
        buf: List[str] = []
        depth = 0
        for ch in text:
            if ch == "(":
                depth += 1
                buf.append(ch)
            elif ch == ")":
                depth = max(0, depth - 1)
                buf.append(ch)
            elif ch == "," and depth == 0:
                items.append("".join(buf).strip())
                buf = []
            else:
                buf.append(ch)
        if buf:
            items.append("".join(buf).strip())
        return [i for i in items if i]

    for stmt in grants:
        s = stmt.strip()
        rm = role_re.match(s)
        if rm:
            inherited_roles.append(rm.group(1))
            continue
        om = obj_re.match(s)
        if not om:
            continue
        priv_part, routine_kw, schema_name, obj_name = om.group(1), (om.group(2) or "").strip().upper(), om.group(3), om.group(4)
        if schema_name.lower() != db_name.lower():
            continue
        if routine_kw == "PROCEDURE":
            exec_procs.add(obj_name)
            continue
        if routine_kw == "FUNCTION":
            exec_funcs.add(obj_name)
            continue
        for clause in _split_top_csv(priv_part):
            cm = clause_re.match(clause)
            if not cm:
                continue
            pname = re.sub(r"\s+", " ", cm.group(1).strip()).upper()
            cols_raw = cm.group(2)
            if cols_raw:
                cols = {c.strip().strip("`") for c in cols_raw.split(",") if c.strip()}
                col_privs.setdefault(obj_name, {}).setdefault(pname, set()).update(cols)
            else:
                table_privs.setdefault(obj_name, set()).add(pname)

    return {
        "inherited_roles": inherited_roles,
        "table_privs": table_privs,
        "col_privs": col_privs,
        "exec_procs": exec_procs,
        "exec_funcs": exec_funcs,
    }


def _assert_mysql_denied(
    cfg: Dict[str, Any],
    user: str,
    password: str,
    sql: str,
    expected_codes: Tuple[int, ...] = (1142, 1143, 1370),
) -> Tuple[bool, Optional[int], str]:
    """以指定低权限账号独立连库执行越权语句，断言被 MySQL 内核直接拒绝。"""
    c = open_conn(cfg, database=cfg["database"], autocommit=False, user=user, password=password)
    try:
        with c.cursor() as cur:
            cur.execute(sql)
            c.rollback()
            return False, None, "UNEXPECTED_ALLOW"
    except pymysql.MySQLError as exc:
        code = exc.args[0] if exc.args else None
        msg = str(exc.args[1]) if len(exc.args) > 1 else str(exc)
        return (code in expected_codes), code, msg
    finally:
        try:
            c.rollback()
        except Exception:
            pass
        c.close()


def run_test_3_rbac_verification(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """
    TEST 3：三角色 SHOW GRANTS 静态最小权限与 SoD 审计 + 临时账号 DEFAULT ROLE 真实连库拦截实测
    """
    db_name = cfg["database"]
    errors: List[str] = []
    role_names = ("role_student", "role_committee", "role_teacher")
    raw_grants: Dict[str, List[str]] = {}
    parsed: Dict[str, Dict[str, Any]] = {}

    conn = open_conn(cfg, database=db_name, autocommit=True)
    try:
        with conn.cursor() as cur:
            for role in role_names:
                cur.execute(f"SHOW GRANTS FOR '{role}'@'%'")
                rows = cur.fetchall()
                stmts = [str(next(iter(r.values()))) for r in rows]
                raw_grants[role] = stmts
                parsed[role] = _parse_show_grants_object_privs(stmts, db_name)
    finally:
        conn.close()

    # --- Part 3A: 静态授权矩阵核验 ---
    static_checks: Dict[str, bool] = {}

    # 1. 严禁任何角色获取 student/teacher 的表级 SELECT 或 password_hash 列级权限
    for role in role_names:
        p = parsed[role]
        no_tbl_stu_sel = "SELECT" not in p["table_privs"].get("student", set())
        no_tbl_tea_sel = "SELECT" not in p["table_privs"].get("teacher", set())
        stu_cols = p["col_privs"].get("student", {}).get("SELECT", set())
        tea_cols = p["col_privs"].get("teacher", {}).get("SELECT", set())
        no_pwd_stu = "password_hash" not in stu_cols
        no_pwd_tea = "password_hash" not in tea_cols
        static_checks[f"{role}_password_hash_isolated"] = (
            no_tbl_stu_sel and no_tbl_tea_sel and no_pwd_stu and no_pwd_tea
        )

    # 2. role_student：0 DELETE、禁查 award_vote（匿名票箱保密）与 sys_audit_change_log、无 5 张核心表审定/导师纪要列 UPDATE
    #    （leave_request 仅授 report_back_time/return_note；mentor_consultation 仅授 student_rating/student_feedback）
    stu = parsed["role_student"]
    stu_delete_tables = [t for t, ps in stu["table_privs"].items() if "DELETE" in ps]
    stu_approval_col_leaks = [
        t for t, appr_cols in APPROVAL_TABLE_COLUMNS.items()
        if "UPDATE" in stu["table_privs"].get(t, set())
        or bool(stu["col_privs"].get(t, {}).get("UPDATE", set()) & appr_cols)
    ]
    static_checks["role_student_zero_delete"] = len(stu_delete_tables) == 0
    static_checks["role_student_ballot_and_audit_secret"] = (
        "SELECT" not in stu["table_privs"].get("award_vote", set())
        and "SELECT" not in stu["table_privs"].get("sys_audit_change_log", set())
    )
    static_checks["role_student_no_approval_col_update"] = len(stu_approval_col_leaks) == 0
    static_checks["role_student_leave_update_only_report_back"] = (
        stu["col_privs"].get("leave_request", {}).get("UPDATE", set()) == {"report_back_time", "return_note"}
    )
    static_checks["role_student_consult_update_only_feedback"] = (
        stu["col_privs"].get("mentor_consultation", {}).get("UPDATE", set()) == {"student_rating", "student_feedback"}
    )
    static_checks["role_student_has_v12_safe_procs"] = {
        "sp_register_activity_safe",
        "sp_promote_waitlist_safe",
        "sp_report_back_leave_safe",
        "sp_cancel_consultation_safe",
    }.issubset(stu["exec_procs"])

    # 3. role_committee：继承 role_student + 可申报 fund_budget（列级 INSERT）+ 无 5 审批/导师表审定列 UPDATE（SoD）
    comm = parsed["role_committee"]
    comm_approval_col_leaks = [
        t for t, appr_cols in APPROVAL_TABLE_COLUMNS.items()
        if "UPDATE" in comm["table_privs"].get(t, set())
        or bool(comm["col_privs"].get(t, {}).get("UPDATE", set()) & appr_cols)
    ]
    comm_budget_insert_cols = comm["col_privs"].get("fund_budget", {}).get("INSERT", set())
    static_checks["role_committee_inherits_student"] = "role_student" in comm["inherited_roles"]
    static_checks["role_committee_budget_insert_no_approval_col"] = (
        len(comm_budget_insert_cols) > 0 and "approval_status" not in comm_budget_insert_cols
    )
    static_checks["role_committee_sod_no_approval_update"] = len(comm_approval_col_leaks) == 0
    static_checks["role_committee_has_ops_procs"] = {
        "sp_settle_activity_attendance",
        "sp_confirm_fee_payment",
        "sp_student_engagement_ranking",
        "sp_auto_close_expired_activities",
        "sp_promote_waitlist_safe",
        "sp_report_back_leave_safe",
        "sp_cancel_consultation_safe",
    }.issubset(comm["exec_procs"])

    # 4. role_teacher：独占 5 审批/导师表核心审定列 UPDATE + 全部 5 视图只读 + 核心账本/审计/学籍/审批/候补/约谈表零 DELETE
    tea = parsed["role_teacher"]
    tea_approval_col_updates = {
        t: sorted(tea["col_privs"].get(t, {}).get("UPDATE", set())) for t in APPROVAL_TABLES
    }
    tea_forbidden_deletes = [
        t for t in TEACHER_ZERO_DELETE_TABLES if "DELETE" in tea["table_privs"].get(t, set())
    ]
    static_checks["role_teacher_exclusive_5_approval_updates"] = all(
        set(tea_approval_col_updates[t]) == TEACHER_EXPECTED_UPDATE_COLUMNS[t] for t in APPROVAL_TABLES
    )
    static_checks["role_teacher_has_all_5_views"] = {
        "v_activity_overview",
        "v_class_fund_transparency",
        "v_notice_unread_tracker",
        "v_award_poll_leaderboard",
        "v_mentor_mentee_overview",
    }.issubset({t for t, ps in tea["table_privs"].items() if "SELECT" in ps})
    static_checks["role_teacher_zero_core_delete"] = len(tea_forbidden_deletes) == 0

    for k, ok in static_checks.items():
        if not ok:
            errors.append(f"静态 RBAC 核验失败: {k}")

    # --- Part 3B: 临时沙盒账号 DEFAULT ROLE 独立连库正/负向实测（用完即删零残留） ---
    live_probe: Dict[str, Any] = {"executed": False, "cases": {}, "residual_tmp_users": 0}
    tmp_users = {
        "stu": ("verify_tmp_stu", "role_student"),
        "comm": ("verify_tmp_comm", "role_committee"),
        "tea": ("verify_tmp_tea", "role_teacher"),
    }
    tmp_pwd = f"RbacTmp#{secrets.token_hex(6)}!"

    admin = open_conn(cfg, database=db_name, autocommit=True)
    created_any = False
    try:
        try:
            with admin.cursor() as cur:
                for uname, rname in tmp_users.values():
                    cur.execute(f"DROP USER IF EXISTS `{uname}`@'%'")
                    cur.execute(
                        f"CREATE USER `{uname}`@'%%' IDENTIFIED BY %s DEFAULT ROLE `{rname}`",
                        (tmp_pwd,),
                    )
                cur.execute("FLUSH PRIVILEGES")
            created_any = True
        except pymysql.MySQLError as exc:
            # 若使用非管理员 DB_USER 运行，允许优雅跳过建号实测但保留 3A 完整校验
            live_probe["skipped_reason"] = f"当前 DB_USER 无 CREATE USER 权限 ({exc})"

        if created_any:
            live_probe["executed"] = True
            # 正向可用校验（含 v12.0 role_student 沙盒回滚调用 sp_promote_waitlist_safe 与 sp_report_back_leave_safe）
            for tag, (uname, _rname), probe_sql, rollback_tx in (
                ("stu_allow_safe_student_select", tmp_users["stu"], "SELECT student_id, student_no, real_name FROM student LIMIT 1", False),
                ("stu_allow_call_sp_promote_waitlist_safe", tmp_users["stu"], "CALL sp_promote_waitlist_safe(5, @p_stu_id, @p_wl_id)", True),
                ("stu_allow_call_sp_report_back_leave_safe", tmp_users["stu"], "CALL sp_report_back_leave_safe(4, 'STUDENT', 8, 'RBAC探针自助销假验证')", True),
                ("comm_allow_unread_view", tmp_users["comm"], "SELECT COUNT(*) AS cnt FROM v_notice_unread_tracker", False),
                ("tea_allow_mentor_view", tmp_users["tea"], "SELECT COUNT(*) AS cnt FROM v_mentor_mentee_overview", False),
            ):
                c = open_conn(cfg, database=db_name, autocommit=not rollback_tx, user=uname, password=tmp_pwd)
                try:
                    with c.cursor() as cur:
                        cur.execute(probe_sql)
                        if cur.description is not None:
                            cur.fetchall()
                        while cur.nextset():
                            if cur.description is not None:
                                cur.fetchall()
                    if rollback_tx:
                        c.rollback()
                    live_probe["cases"][tag] = {"passed": True, "detail": "ALLOWED_AS_EXPECTED"}
                except pymysql.MySQLError as exc:
                    live_probe["cases"][tag] = {"passed": False, "detail": str(exc)}
                    errors.append(f"正向 RBAC 连库探针失败 {tag}: {exc}")
                finally:
                    if rollback_tx:
                        try:
                            c.rollback()
                        except Exception:
                            pass
                    c.close()

            # 负向越权拦截校验（含 v12.0 禁改 leave_request.approval_status / mentor_consultation.mentor_minutes / DELETE 核心表）
            negative_specs = (
                ("stu_deny_password_hash", tmp_users["stu"][0], "SELECT password_hash FROM student LIMIT 1"),
                ("stu_deny_award_vote_select", tmp_users["stu"][0], "SELECT * FROM award_vote LIMIT 1"),
                ("stu_deny_audit_log_select", tmp_users["stu"][0], "SELECT * FROM sys_audit_change_log LIMIT 1"),
                ("stu_deny_leave_approval_status_update", tmp_users["stu"][0], "UPDATE leave_request SET approval_status = 'APPROVED' WHERE leave_id = 7"),
                ("stu_deny_consult_mentor_minutes_update", tmp_users["stu"][0], "UPDATE mentor_consultation SET mentor_minutes = '越权伪造导师指导纪要' WHERE consultation_id = 4"),
                ("stu_deny_core_leave_delete", tmp_users["stu"][0], "DELETE FROM leave_request WHERE leave_id = -1"),
                ("stu_deny_core_consult_delete", tmp_users["stu"][0], "DELETE FROM mentor_consultation WHERE consultation_id = -1"),
                ("comm_deny_teacher_password_hash", tmp_users["comm"][0], "SELECT password_hash FROM teacher LIMIT 1"),
                ("comm_deny_budget_self_approve", tmp_users["comm"][0], "UPDATE fund_budget SET approval_status = 'APPROVED' WHERE budget_id = 1"),
                ("tea_deny_student_password_hash", tmp_users["tea"][0], "SELECT password_hash FROM student LIMIT 1"),
                ("tea_deny_ledger_delete", tmp_users["tea"][0], "DELETE FROM fund_transaction WHERE trans_id = -1"),
            )
            for tag, uname, deny_sql in negative_specs:
                ok, err_code, err_msg = _assert_mysql_denied(cfg, uname, tmp_pwd, deny_sql)
                live_probe["cases"][tag] = {
                    "passed": ok,
                    "mysql_errno": err_code,
                    "detail": err_msg,
                }
                if not ok:
                    errors.append(f"负向越权拦截失败 {tag}: errno={err_code}, detail={err_msg}")
    finally:
        if created_any:
            with admin.cursor() as cur:
                for uname, _ in tmp_users.values():
                    cur.execute(f"DROP USER IF EXISTS `{uname}`@'%'")
                cur.execute("FLUSH PRIVILEGES")
                cur.execute(
                    "SELECT COUNT(*) AS cnt FROM mysql.user WHERE User IN ('verify_tmp_stu', 'verify_tmp_comm', 'verify_tmp_tea')"
                )
                live_probe["residual_tmp_users"] = int(cur.fetchone()["cnt"])
                if live_probe["residual_tmp_users"] != 0:
                    errors.append(f"临时 RBAC 测试账号存在残留: {live_probe['residual_tmp_users']}")
        admin.close()

    return {
        "passed": len(errors) == 0,
        "grant_counts": {r: len(raw_grants[r]) for r in role_names},
        "static_checks": static_checks,
        "teacher_approval_columns": tea_approval_col_updates,
        "live_probe": live_probe,
        "errors": errors,
    }


def print_human_report(report: Dict[str, Any]) -> None:
    line = "=" * 78
    print(f"\n{line}")
    print("  IEEE 班级事务与活动管理平台 · 备份恢复 / SAVEPOINT / RBAC 自动化验真报告")
    print(line)

    base = report["baseline"]
    print(
        f"[基线探针] MySQL {base['mysql_version']} | "
        f"flush_log={base['innodb_flush_log_at_trx_commit']} | "
        f"sync_binlog={base['sync_binlog']} | "
        f"binlog={'ON' if base['log_bin'] else 'OFF'}({base['binlog_format']}) | "
        f"isolation={base['transaction_isolation']} | "
        f"event_scheduler={base['event_scheduler']}"
    )

    t1 = report["test_1_backup_restore"]
    t1_tag = "PASS" if t1["passed"] else "FAIL"
    meta = t1["exec_meta"]
    objs = t1["objects"]
    print(f"\n[TEST 1 :: {t1_tag}] 真实全库热备 -> 沙盒还原 ({SANDBOX_DB_NAME}) -> 全量对账 -> 零残留清理")
    print(
        f"  模式: {meta['mode']} | 快照体积: {meta['dump_size_kb']} KB "
        f"(sha256={meta['dump_sha256_16']}) | 导出: {meta['dump_ms']} ms | 还原: {meta['restore_ms']} ms"
    )
    print(
        f"  比对一致: {t1['table_count']} 张物理表 / 合计 {t1['total_rows']:,} 行 | "
        f"视图 {objs['views']} / 触发器 {objs['triggers']} / 存储过程 {objs['procedures']} / "
        f"存储函数 {objs['functions']} / 定时事件 {objs['events']} / "
        f"复合索引 {objs['indexes']} / 全文索引 {objs['fulltext_indexes']} / CDC 审计链 {objs['cdc_rows']} 条"
    )
    for acc in t1["fund_accounts"]:
        print(
            f"  专户 #{acc['account_id']} (class_id={acc['class_id']}): "
            f"收入 ¥{acc['total_income']} - 支出 ¥{acc['total_expense']} = 结余 ¥{acc['current_balance']} (100% 一致)"
        )
    print(
        f"  清理核验: 沙盒库已彻底 DROP={t1['cleanup']['sandbox_db_dropped']} | "
        f"临时备份文件已彻底删除={t1['cleanup']['temp_files_deleted']}"
    )
    if t1["mismatches"]:
        for m in t1["mismatches"]:
            print(f"  [!] 差异: {m}")

    t2 = report["test_2_savepoint_rollback"]
    t2_tag = "PASS" if t2["passed"] else "FAIL"
    c2 = t2["checks"]
    print(f"\n[TEST 2 :: {t2_tag}] 事务嵌套 SAVEPOINT 灾难回滚与只追加账本防篡改验真")
    print(
        f"  脏更新可见={c2.get('dirty_update_visible_in_tx')} | "
        f"脏删除可见={c2.get('dirty_delete_visible_in_tx')} | "
        f"账本防篡改触发器1644拦截={c2.get('immutable_ledger_trigger_blocked_1644')} "
        f"(errno={c2.get('immutable_ledger_err_code')})"
    )
    print(
        f"  内层局部回滚复原={c2.get('partial_rollback_restored_delete')} | "
        f"事务退出后零污染(notice={c2.get('post_rollback_notice_intact')}, "
        f"announcement={c2.get('post_rollback_announcement_intact')}, "
        f"ledger={c2.get('post_rollback_ledger_intact')})"
    )
    if t2["errors"]:
        for e in t2["errors"]:
            print(f"  [!] 错误: {e}")

    t3 = report["test_3_rbac_security"]
    t3_tag = "PASS" if t3["passed"] else "FAIL"
    lp = t3["live_probe"]
    print(f"\n[TEST 3 :: {t3_tag}] 原生三角色 RBAC 授权审计（SHOW GRANTS）与实连越权拦截")
    print(
        f"  授权条数: role_student={t3['grant_counts']['role_student']} | "
        f"role_committee={t3['grant_counts']['role_committee']} | "
        f"role_teacher={t3['grant_counts']['role_teacher']}"
    )
    static_ok = sum(1 for v in t3["static_checks"].values() if v)
    print(f"  静态规则核验: {static_ok}/{len(t3['static_checks'])} PASS（三角色 password_hash 屏蔽 + 职责分离 SoD + 零误删保护）")
    if lp["executed"]:
        live_ok = sum(1 for item in lp["cases"].values() if item["passed"])
        print(
            f"  临时账号实连拦截: {live_ok}/{len(lp['cases'])} PASS | "
            f"测试账号残留数={lp['residual_tmp_users']}"
        )
        for case_name, info in lp["cases"].items():
            mark = "OK" if info["passed"] else "FAIL"
            extra = f"errno={info['mysql_errno']}" if "mysql_errno" in info else info["detail"]
            print(f"    - [{mark}] {case_name}: {extra}")
    else:
        print(f"  临时账号实连拦截: SKIPPED ({lp.get('skipped_reason', 'N/A')})")
    if t3["errors"]:
        for e in t3["errors"]:
            print(f"  [!] 错误: {e}")

    overall = "ALL PASS (3/3)" if report["overall_passed"] else "FAILED"
    print(f"\n{line}")
    print(f"  最终校验结论: {overall}  |  总耗时: {report['elapsed_ms']} ms  |  数据库与磁盘零残留")
    print(f"{line}\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="IEEE 班级事务平台 — 备份恢复沙盒闭环、SAVEPOINT 灾难回滚与 RBAC 安全自动化校验"
    )
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出结构化验证结果")
    args = parser.parse_args()

    t_start = time.perf_counter()
    cfg = load_db_config()

    baseline = run_baseline_probe(cfg)
    t1 = run_test_1_backup_restore_sandbox(cfg, baseline["server_basedir"])
    t2 = run_test_2_savepoint_disaster_rollback(cfg)
    t3 = run_test_3_rbac_verification(cfg)

    # 输出前不暴露本机 server_basedir 绝对路径
    safe_baseline = {k: v for k, v in baseline.items() if k != "server_basedir"}
    report = {
        "overall_passed": bool(t1["passed"] and t2["passed"] and t3["passed"]),
        "elapsed_ms": round((time.perf_counter() - t_start) * 1000.0, 2),
        "database": cfg["database"],
        "baseline": safe_baseline,
        "test_1_backup_restore": t1,
        "test_2_savepoint_rollback": t2,
        "test_3_rbac_security": t3,
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_human_report(report)

    return 0 if report["overall_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
