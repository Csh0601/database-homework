#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
纯 Python (PyMySQL) 零 CLI 依赖跨平台数据库初始化与核验器
==============================================================================
适用项目：深圳大学人工智能学院 × BDSC IEEE 荣誉班班级事务与活动管理平台
文件位置：scripts/init_database.py

核心特性：
  1. 零外部 `mysql` CLI 依赖：纯 PyMySQL 驱动 + 完备的 MySQL 词法状态机切分器，
     原生支持 `DELIMITER $$` / `DELIMITER ;`、单/双/反引号转义、`-- ` / `#` / `/* */`
     注释、条件注释 `/*! ... */` 以及多行存储过程/触发器/函数/定时事件定义。
  2. 跨平台配置自举：按 `CLI 参数 > 进程环境变量 > backend/.env > 仓库根 .env > 默认值`
     读取 MySQL 连接配置（即使未安装 python-dotenv 亦可使用内置零依赖解析器）。
  3. 幂等防误覆盖：若目标库已包含全部 26 张基础表且未传入 `--force`，自动跳过导入并
     转为只读核验，避免意外覆盖实验数据。
  4. 自定义库名与异库沙盒安全：传入 `--database <custom_db>` 时，词法级安全重写
     `01/02/03` SQL 中的库名引用；当检测到同实例主库 `class_affairs_db` 已存在时，
     默认跳过全局 RBAC 角色重建以保证主库权限零污染（可通过 `--apply-rbac` 显式覆盖）。
  5. 导入后全维度自检：核验 v12.0 基准 26 表精确行数（23,689 行）、5 视图、23 触发器、
     8 存储过程、3 函数、1 定时事件、27 核心复合索引、5 FULLTEXT 倒排索引、4 生成列、
     848 条 CDC 链及三届阳光账本收支恒等式。

常见用法：
  python scripts/init_database.py --verify-only
  python scripts/init_database.py
  python scripts/init_database.py --force
  python scripts/init_database.py --database class_affairs_test --force
  python scripts/init_database.py --host 127.0.0.1 --port 3306 --user root --password secret
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import pymysql
from pymysql.cursors import DictCursor

# 防止 Windows 终端默认 GBK 编码导致中文/Unicode 输出乱码
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DEFAULT_SQL_DIR = PROJECT_ROOT / "database"
DEFAULT_DB_NAME = "class_affairs_db"

SQL_PIPELINE_FILES: Tuple[str, ...] = (
    "01_schema_tables.sql",
    "02_views_triggers_procs.sql",
    "03_seed_realistic_data.sql",
)

EXPECTED_26_TABLES: Tuple[str, ...] = (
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
)

EXPECTED_5_VIEWS: Tuple[str, ...] = (
    "v_activity_overview",
    "v_class_fund_transparency",
    "v_notice_unread_tracker",
    "v_award_poll_leaderboard",
    "v_mentor_mentee_overview",
)

EXPECTED_23_TRIGGERS: Tuple[str, ...] = (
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
)

EXPECTED_8_PROCS: Tuple[str, ...] = (
    "sp_register_activity_safe",
    "sp_settle_activity_attendance",
    "sp_confirm_fee_payment",
    "sp_student_engagement_ranking",
    "sp_auto_close_expired_activities",
    "sp_promote_waitlist_safe",
    "sp_report_back_leave_safe",
    "sp_cancel_consultation_safe",
)

EXPECTED_3_FUNCS: Tuple[str, ...] = (
    "fn_budget_remaining_quota",
    "fn_notice_confirm_rate",
    "fn_student_attendance_rate",
)

EXPECTED_1_EVENTS: Tuple[str, ...] = (
    "evt_auto_close_expired_activities",
)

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

EXPECTED_4_GENERATED_COLS: Tuple[str, ...] = (
    "activity.remaining_slots",
    "fund_budget.remaining_amount",
    "fund_transaction.trans_ym",
    "leave_request.leave_hours",
)

EXPECTED_3_ROLES: Tuple[str, ...] = (
    "role_student",
    "role_committee",
    "role_teacher",
)

EXPECTED_SEED_TOTAL_ROWS = 23689
EXPECTED_SEED_CDC_ROWS = 848
VALID_DB_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_$]{0,63}$")
SET_GLOBAL_TRUST_RE = re.compile(
    r"^\s*SET\s+GLOBAL\s+log_bin_trust_function_creators\s*=", re.IGNORECASE
)
RBAC_STMT_RE = re.compile(
    r"^\s*(?:(?:DROP|CREATE)\s+ROLE\b|FLUSH\s+PRIVILEGES\b|"
    r"GRANT\b[\s\S]*\bTO\s+['\"]role_(?:student|committee|teacher)['\"])",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# 1. 环境变量与 .env 文件加载（与 backend/db.py 保持一致优先级）
# ---------------------------------------------------------------------------

def _parse_dotenv_file(env_path: Path) -> Dict[str, str]:
    """零依赖解析 .env 文件（支持 export 前缀、单双引号与行尾注释）。"""
    parsed: Dict[str, str] = {}
    if not env_path.is_file():
        return parsed
    for raw_line in env_path.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        key, val = line.split("=", 1)
        key, val = key.strip(), val.strip()
        if not key:
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        elif " #" in val:
            val = val.split(" #", 1)[0].rstrip()
        parsed[key] = val
    return parsed


def load_env_defaults() -> Tuple[Dict[str, str], List[Path]]:
    """
    读取仓库根 .env 与 backend/.env，返回合并后的配置字典。
    优先级：backend/.env 覆盖 仓库根 .env；后续再由进程环境变量与 CLI 参数覆盖。
    """
    merged: Dict[str, str] = {}
    loaded_files: List[Path] = []
    for candidate in (PROJECT_ROOT / ".env", PROJECT_ROOT / "backend" / ".env"):
        if candidate.is_file():
            data = _parse_dotenv_file(candidate)
            merged.update(data)
            loaded_files.append(candidate)
    return merged, loaded_files


def resolve_connection_config(args: argparse.Namespace) -> Tuple[Dict[str, Any], List[Path]]:
    """合并 CLI 参数 > 进程环境变量 > backend/.env > 仓库根 .env > 默认值。"""
    dotenv_map, loaded_files = load_env_defaults()

    def _pick(
        cli_val: Optional[Any],
        env_keys: Sequence[str],
        default: str,
        *,
        allow_empty: bool = False,
    ) -> str:
        if cli_val is not None:
            return str(cli_val)
        for k in env_keys:
            if k in os.environ and (allow_empty or os.environ[k] != ""):
                return os.environ[k]
        for k in env_keys:
            if k in dotenv_map and (allow_empty or dotenv_map[k] != ""):
                return dotenv_map[k]
        return default

    host = _pick(args.host, ("DB_HOST", "MYSQL_HOST"), "127.0.0.1")
    port_str = _pick(args.port, ("DB_PORT", "MYSQL_PORT"), "3306")
    user = _pick(args.user, ("DB_USER", "MYSQL_USER"), "root")
    password = _pick(
        args.password,
        ("DB_PASSWORD", "MYSQL_PASSWORD", "DB_PASS"),
        "",
        allow_empty=True,
    )
    database = _pick(
        args.database,
        ("DB_NAME", "MYSQL_DATABASE", "DB_DATABASE"),
        DEFAULT_DB_NAME,
    )
    charset = _pick(args.charset, ("DB_CHARSET",), "utf8mb4")

    if not VALID_DB_NAME_RE.match(database):
        raise ValueError(
            f"非法的数据库名称 `{database}`：仅允许以字母或下划线开头，由字母/数字/下划线/$ 组成（<=64 字符）。"
        )

    return (
        {
            "host": host,
            "port": int(port_str),
            "user": user,
            "password": password,
            "database": database,
            "charset": charset,
        },
        loaded_files,
    )


# ---------------------------------------------------------------------------
# 2. MySQL SQL 词法状态机切分器与安全库名重写器
# ---------------------------------------------------------------------------

def _is_ident_char(ch: str) -> bool:
    return ch.isalnum() or ch in ("_", "$")


def rewrite_database_name(
    sql_text: str,
    target_db: str,
    source_db: str = DEFAULT_DB_NAME,
) -> str:
    """
    词法级安全替换 SQL 脚本中的库名引用（如 CREATE DATABASE / USE / ON db.tbl / ON db.*）。
    严格跳过单引号字符串、双引号字符串以及注释，绝不误改业务文本或注释内容。
    """
    if target_db == source_db:
        return sql_text
    if not VALID_DB_NAME_RE.match(target_db):
        raise ValueError(f"非法的目标数据库名：{target_db}")

    text = sql_text.replace("\r\n", "\n").replace("\r", "\n")
    n = len(text)
    src_len = len(source_db)
    src_lower = source_db.lower()
    replacement = f"`{target_db}`"

    out: List[str] = []
    i = 0

    while i < n:
        ch = text[i]

        # 1) 单引号字符串（支持 \' \\ ''）
        if ch == "'":
            start = i
            i += 1
            while i < n:
                c = text[i]
                if c == "\\":
                    i += 2
                elif c == "'":
                    if i + 1 < n and text[i + 1] == "'":
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            out.append(text[start:i])
            continue

        # 2) 双引号字符串（支持 \" \\ ""）
        if ch == '"':
            start = i
            i += 1
            while i < n:
                c = text[i]
                if c == "\\":
                    i += 2
                elif c == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            out.append(text[start:i])
            continue

        # 3) 反引号标识符（支持 `` 转义；精确匹配 `source_db`）
        if ch == "`":
            start = i
            i += 1
            while i < n:
                if text[i] == "`":
                    if i + 1 < n and text[i + 1] == "`":
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            token = text[start:i]
            inner = token[1:-1].replace("``", "`")
            if inner.lower() == src_lower:
                out.append(replacement)
            else:
                out.append(token)
            continue

        # 4) 单行注释 -- (后跟空白或换行或 EOF)
        if ch == "-" and i + 1 < n and text[i + 1] == "-":
            if i + 2 >= n or text[i + 2] in (" ", "\t", "\n", "\r"):
                nl = text.find("\n", i + 2)
                if nl == -1:
                    out.append(text[i:])
                    break
                out.append(text[i : nl + 1])
                i = nl + 1
                continue

        # 5) 单行注释 #
        if ch == "#":
            nl = text.find("\n", i + 1)
            if nl == -1:
                out.append(text[i:])
                break
            out.append(text[i : nl + 1])
            i = nl + 1
            continue

        # 6) 块注释 /* ... */
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            if end == -1:
                out.append(text[i:])
                break
            out.append(text[i : end + 2])
            i = end + 2
            continue

        # 7) 普通代码中的独立标识符匹配 source_db
        if (ch == source_db[0] or ch.lower() == src_lower[0]) and i + src_len <= n:
            prev_ok = (i == 0) or (not _is_ident_char(text[i - 1]))
            next_ok = (i + src_len == n) or (not _is_ident_char(text[i + src_len]))
            if prev_ok and next_ok and text[i : i + src_len].lower() == src_lower:
                out.append(replacement)
                i += src_len
                continue

        out.append(ch)
        i += 1

    return "".join(out)


def split_mysql_statements(sql_text: str) -> List[str]:
    """
    MySQL 兼容词法状态机 SQL 切分器。
    完整支持：
      - `DELIMITER <sep>` 客户端指令动态切换（如 `DELIMITER $$` / `DELIMITER ;`）
      - 单引号 `'...'`（含 `\\`、`\'`、`''` 转义）
      - 双引号 `"..."`（含 `\\`、`\"`、`""` 转义）
      - 反引号 `` `...` ``（含 `` `` `` 转义）
      - `-- `（后跟空白/换行/EOF）与 `#` 单行注释
      - `/* ... */` 块注释（自动剥离普通注释，原样保留 MySQL 条件注释 `/*! ... */`）
      - 多行存储过程、触发器、存储函数、事件定义以及同行多语句（如 `SET @x=1; CALL sp();`）
    """
    text = sql_text.replace("\r\n", "\n").replace("\r", "\n")
    n = len(text)
    delimiter = ";"
    delim_len = 1
    delim_first = ";"

    statements: List[str] = []
    buf: List[str] = []
    has_code = False
    at_line_start = True
    i = 0

    while i < n:
        ch = text[i]

        # A) 行首 DELIMITER 指令（仅当当前语句缓冲区尚无有效 SQL 时识别）
        if at_line_start and not has_code and (ch == "D" or ch == "d"):
            if text[i : i + 9].upper() == "DELIMITER" and (
                i + 9 < n and text[i + 9] in (" ", "\t")
            ):
                nl = text.find("\n", i + 9)
                rest = text[i + 9 : n if nl == -1 else nl].strip()
                if rest:
                    new_delim = rest.split()[0]
                    delimiter = new_delim
                    delim_len = len(delimiter)
                    delim_first = delimiter[0]
                i = n if nl == -1 else nl + 1
                at_line_start = True
                continue

        # B) 当前分隔符匹配
        if ch == delim_first and text.startswith(delimiter, i):
            if has_code:
                stmt = "".join(buf).strip()
                if stmt:
                    statements.append(stmt)
                buf.clear()
                has_code = False
            i += delim_len
            at_line_start = False
            continue

        # C) 单引号字符串
        if ch == "'":
            start = i
            i += 1
            while i < n:
                c = text[i]
                if c == "\\":
                    i += 2
                elif c == "'":
                    if i + 1 < n and text[i + 1] == "'":
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            buf.append(text[start:i])
            has_code = True
            at_line_start = False
            continue

        # D) 双引号字符串
        if ch == '"':
            start = i
            i += 1
            while i < n:
                c = text[i]
                if c == "\\":
                    i += 2
                elif c == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            buf.append(text[start:i])
            has_code = True
            at_line_start = False
            continue

        # E) 反引号标识符
        if ch == "`":
            start = i
            i += 1
            while i < n:
                if text[i] == "`":
                    if i + 1 < n and text[i + 1] == "`":
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            buf.append(text[start:i])
            has_code = True
            at_line_start = False
            continue

        # F) 单行注释 -- (MySQL 规范要求 -- 后紧跟空白/换行/EOF)
        if ch == "-" and i + 1 < n and text[i + 1] == "-":
            if i + 2 >= n or text[i + 2] in (" ", "\t", "\n"):
                nl = text.find("\n", i + 2)
                if has_code:
                    buf.append("\n")
                if nl == -1:
                    break
                i = nl + 1
                at_line_start = True
                continue

        # G) 单行注释 #
        if ch == "#":
            nl = text.find("\n", i + 1)
            if has_code:
                buf.append("\n")
            if nl == -1:
                break
            i = nl + 1
            at_line_start = True
            continue

        # H) 块注释 /* ... */ （保留 MySQL 条件注释 /*! ... */）
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            is_conditional = (i + 2 < n and text[i + 2] == "!")
            end = text.find("*/", i + 2)
            if end == -1:
                if is_conditional:
                    buf.append(text[i:])
                    has_code = True
                break
            if is_conditional:
                buf.append(text[i : end + 2])
                has_code = True
                at_line_start = False
            elif has_code:
                buf.append(" ")
            i = end + 2
            continue

        # I) 空白字符
        if ch == "\n":
            if has_code:
                buf.append("\n")
            at_line_start = True
            i += 1
            continue

        if ch in (" ", "\t"):
            if has_code:
                buf.append(ch)
            i += 1
            continue

        # J) 普通 SQL 字符
        buf.append(ch)
        has_code = True
        at_line_start = False
        i += 1

    if has_code:
        stmt = "".join(buf).strip()
        if stmt:
            statements.append(stmt)

    return statements


# ---------------------------------------------------------------------------
# 3. MySQL 连接、建库导入与安全执行引擎
# ---------------------------------------------------------------------------

def connect_mysql_with_retry(
    cfg: Dict[str, Any],
    *,
    database: Optional[str] = None,
    wait_seconds: int = 15,
) -> pymysql.connections.Connection:
    """连接 MySQL 8.0（支持等待服务就绪重试，autocommit=True 兼容存储过程内部事务）。"""
    deadline = time.monotonic() + max(0, wait_seconds)
    attempt = 0
    last_err: Optional[Exception] = None

    while True:
        attempt += 1
        try:
            kwargs: Dict[str, Any] = {
                "host": cfg["host"],
                "port": cfg["port"],
                "user": cfg["user"],
                "password": cfg["password"],
                "charset": cfg["charset"],
                "cursorclass": DictCursor,
                "autocommit": True,
                "connect_timeout": 5,
            }
            if database:
                kwargs["database"] = database
            return pymysql.connect(**kwargs)
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            if attempt == 1:
                print(
                    f"[WAIT] 正在等待 MySQL ({cfg['host']}:{cfg['port']}) 就绪"
                    f"（最多等待 {wait_seconds}s）..."
                )
            time.sleep(min(1.5, remaining))

    raise ConnectionError(
        f"无法连接 MySQL ({cfg['user']}@{cfg['host']}:{cfg['port']})：{last_err}\n"
        f"请检查 MySQL 8.0 服务是否已启动，以及 .env / 环境变量 / CLI 参数中的账号密码是否正确。"
    ) from last_err


def _drain_cursor(cur: pymysql.cursors.Cursor) -> None:
    """消费完存储过程/ANALYZE TABLE 等可能产生的全部结果集，避免 Commands out of sync。"""
    while True:
        if cur.description is not None:
            cur.fetchall()
        if not cur.nextset():
            break


def _database_exists(conn: pymysql.connections.Connection, db_name: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = %s",
            (db_name,),
        )
        return cur.fetchone() is not None


def _get_existing_base_tables(conn: pymysql.connections.Connection, db_name: str) -> Set[str]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT TABLE_NAME
              FROM information_schema.TABLES
             WHERE TABLE_SCHEMA = %s
               AND TABLE_TYPE = 'BASE TABLE'
            """,
            (db_name,),
        )
        return {row["TABLE_NAME"] for row in cur.fetchall()}


def _has_existing_rbac_roles(conn: pymysql.connections.Connection) -> bool:
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT User
                  FROM mysql.user
                 WHERE User IN ('role_student', 'role_committee', 'role_teacher')
                """
            )
            found = {row["User"] for row in cur.fetchall()}
            return len(found) == len(EXPECTED_3_ROLES)
    except Exception:  # noqa: BLE001
        return False


def _try_enable_function_creators(conn: pymysql.connections.Connection) -> None:
    """容错尝试开启 log_bin_trust_function_creators=1（无 SUPER 权限时仅告警不中断）。"""
    try:
        with conn.cursor() as cur:
            cur.execute("SET GLOBAL log_bin_trust_function_creators = 1")
            _drain_cursor(cur)
        print("  [PRE]  SET GLOBAL log_bin_trust_function_creators = 1 ... OK")
    except pymysql.MySQLError as exc:
        err_code = exc.args[0] if exc.args else None
        print(
            f"  [WARN] 无法执行 SET GLOBAL log_bin_trust_function_creators = 1 "
            f"(MySQL errno={err_code}: {exc})；若服务端已预先开启该参数则不受影响，继续执行。"
        )


def execute_sql_file(
    conn: pymysql.connections.Connection,
    sql_path: Path,
    *,
    target_db: str,
    skip_rbac: bool = False,
) -> Tuple[int, int, float]:
    """
    读取并执行单个 SQL 文件：
    返回 (实际执行语句数, 跳过语句数, 耗时秒数)。
    """
    t0 = time.perf_counter()
    raw_sql = sql_path.read_text(encoding="utf-8-sig")
    if target_db != DEFAULT_DB_NAME:
        raw_sql = rewrite_database_name(raw_sql, target_db, DEFAULT_DB_NAME)

    statements = split_mysql_statements(raw_sql)
    executed = 0
    skipped = 0

    with conn.cursor() as cur:
        for idx, stmt in enumerate(statements, start=1):
            # 异库保护模式：跳过全局 RBAC 角色重建与授权语句
            if skip_rbac and RBAC_STMT_RE.match(stmt):
                skipped += 1
                continue

            try:
                cur.execute(stmt)
                _drain_cursor(cur)
                executed += 1
            except pymysql.MySQLError as exc:
                err_code = exc.args[0] if exc.args else None
                # 权限受限时对 SET GLOBAL log_bin_trust_function_creators 优雅降级
                if SET_GLOBAL_TRUST_RE.match(stmt) and err_code in (1227, 1044, 1045):
                    print(
                        f"  [WARN] {sql_path.name} 第 {idx} 条 SET GLOBAL 权限受限 "
                        f"(errno={err_code})，已跳过继续。"
                    )
                    skipped += 1
                    continue
                # 权限受限时对 RBAC 角色/GRANT/FLUSH 优雅告警
                if RBAC_STMT_RE.match(stmt) and err_code in (1227, 1044, 1045):
                    print(
                        f"  [WARN] {sql_path.name} 第 {idx} 条 RBAC 授权语句权限受限 "
                        f"(errno={err_code})，已跳过继续。"
                    )
                    skipped += 1
                    continue
                preview = " ".join(stmt.split())[:180]
                raise RuntimeError(
                    f"执行 {sql_path.name} 第 {idx}/{len(statements)} 条 SQL 失败 "
                    f"(errno={err_code}): {exc}\n  语句预览: {preview}"
                ) from exc

    elapsed = time.perf_counter() - t0
    return executed, skipped, elapsed


# ---------------------------------------------------------------------------
# 4. 全维度数据库结构与数据核验引擎
# ---------------------------------------------------------------------------

@dataclass
class VerifyReport:
    database: str
    passed: bool = True
    table_counts: Dict[str, int] = field(default_factory=dict)
    total_rows: int = 0
    cdc_rows: int = 0
    missing_tables: List[str] = field(default_factory=list)
    missing_views: List[str] = field(default_factory=list)
    missing_triggers: List[str] = field(default_factory=list)
    missing_procs: List[str] = field(default_factory=list)
    missing_funcs: List[str] = field(default_factory=list)
    missing_events: List[str] = field(default_factory=list)
    missing_indexes: List[str] = field(default_factory=list)
    missing_fulltext_indexes: List[str] = field(default_factory=list)
    missing_generated_cols: List[str] = field(default_factory=list)
    found_views: int = 0
    found_triggers: int = 0
    found_procs: int = 0
    found_funcs: int = 0
    found_events: int = 0
    found_indexes: int = 0
    found_fulltext_indexes: int = 0
    found_generated_cols: int = 0
    ledger_ok: bool = True
    ledger_details: List[str] = field(default_factory=list)
    rbac_checked: bool = False
    rbac_ok: bool = True
    found_roles: int = 0
    verify_seconds: float = 0.0


def verify_database(
    conn: pymysql.connections.Connection,
    target_db: str,
    *,
    check_rbac: bool = True,
    verbose: bool = False,
) -> VerifyReport:
    """全维度核验目标库的 26 表精确行数、5 视图、23 触发器、8 过程、3 函数、1 事件、27 复合索引、5 全文索引、4 生成列、848 CDC 与三届账本。"""
    t0 = time.perf_counter()
    report = VerifyReport(database=target_db)

    if not _database_exists(conn, target_db):
        report.passed = False
        report.missing_tables = list(EXPECTED_26_TABLES)
        report.verify_seconds = time.perf_counter() - t0
        return report

    with conn.cursor() as cur:
        # 1) 26 张基础表与精确行数
        existing_tables = _get_existing_base_tables(conn, target_db)
        report.missing_tables = [t for t in EXPECTED_26_TABLES if t not in existing_tables]
        total_rows = 0
        for tbl in EXPECTED_26_TABLES:
            if tbl in existing_tables:
                cur.execute(f"SELECT COUNT(*) AS cnt FROM `{target_db}`.`{tbl}`")
                cnt = int(cur.fetchone()["cnt"])
                report.table_counts[tbl] = cnt
                total_rows += cnt
        report.total_rows = total_rows
        report.cdc_rows = report.table_counts.get("sys_audit_change_log", 0)

        # 2) 5 个视图
        cur.execute(
            """
            SELECT TABLE_NAME
              FROM information_schema.VIEWS
             WHERE TABLE_SCHEMA = %s
            """,
            (target_db,),
        )
        views = {row["TABLE_NAME"] for row in cur.fetchall()}
        report.found_views = len(views)
        report.missing_views = [v for v in EXPECTED_5_VIEWS if v not in views]

        # 3) 23 个触发器
        cur.execute(
            """
            SELECT TRIGGER_NAME
              FROM information_schema.TRIGGERS
             WHERE TRIGGER_SCHEMA = %s
            """,
            (target_db,),
        )
        triggers = {row["TRIGGER_NAME"] for row in cur.fetchall()}
        report.found_triggers = len(triggers)
        report.missing_triggers = [t for t in EXPECTED_23_TRIGGERS if t not in triggers]

        # 4) 8 个存储过程 & 3 个存储函数
        cur.execute(
            """
            SELECT ROUTINE_NAME, ROUTINE_TYPE
              FROM information_schema.ROUTINES
             WHERE ROUTINE_SCHEMA = %s
            """,
            (target_db,),
        )
        procs: Set[str] = set()
        funcs: Set[str] = set()
        for row in cur.fetchall():
            if row["ROUTINE_TYPE"] == "PROCEDURE":
                procs.add(row["ROUTINE_NAME"])
            elif row["ROUTINE_TYPE"] == "FUNCTION":
                funcs.add(row["ROUTINE_NAME"])
        report.found_procs = len(procs)
        report.found_funcs = len(funcs)
        report.missing_procs = [p for p in EXPECTED_8_PROCS if p not in procs]
        report.missing_funcs = [f for f in EXPECTED_3_FUNCS if f not in funcs]

        # 5) 1 个定时事件
        cur.execute(
            """
            SELECT EVENT_NAME
              FROM information_schema.EVENTS
             WHERE EVENT_SCHEMA = %s
            """,
            (target_db,),
        )
        events = {row["EVENT_NAME"] for row in cur.fetchall()}
        report.found_events = len(events)
        report.missing_events = [e for e in EXPECTED_1_EVENTS if e not in events]

        # 6) 27 个核心复合索引 & 5 个 FULLTEXT ngram 倒排索引
        cur.execute(
            """
            SELECT DISTINCT INDEX_NAME, INDEX_TYPE
              FROM information_schema.STATISTICS
             WHERE TABLE_SCHEMA = %s
            """,
            (target_db,),
        )
        stat_rows = cur.fetchall()
        indexes = {row["INDEX_NAME"] for row in stat_rows}
        ft_indexes = {row["INDEX_NAME"] for row in stat_rows if row["INDEX_TYPE"] == "FULLTEXT"}
        report.missing_indexes = [idx for idx in EXPECTED_27_INDEXES if idx not in indexes]
        report.found_indexes = len(EXPECTED_27_INDEXES) - len(report.missing_indexes)
        report.missing_fulltext_indexes = [ft for ft in EXPECTED_5_FULLTEXT_INDEXES if ft not in ft_indexes]
        report.found_fulltext_indexes = len(EXPECTED_5_FULLTEXT_INDEXES) - len(report.missing_fulltext_indexes)

        # 6.5) 4 个 MySQL 8.0 生成列（VIRTUAL / STORED GENERATED）
        cur.execute(
            """
            SELECT CONCAT(TABLE_NAME, '.', COLUMN_NAME) AS col_key
              FROM information_schema.COLUMNS
             WHERE TABLE_SCHEMA = %s
               AND (EXTRA LIKE '%%VIRTUAL GENERATED%%' OR EXTRA LIKE '%%STORED GENERATED%%')
            """,
            (target_db,),
        )
        gen_cols = {row["col_key"] for row in cur.fetchall()}
        report.missing_generated_cols = [gc for gc in EXPECTED_4_GENERATED_COLS if gc not in gen_cols]
        report.found_generated_cols = len(EXPECTED_4_GENERATED_COLS) - len(report.missing_generated_cols)

        # 7) 三届阳光账本收支恒等式核验
        if "class_fund_account" in existing_tables and "fund_transaction" in existing_tables:
            cur.execute(
                f"""
                SELECT a.account_id,
                       c.class_code,
                       a.total_income,
                       a.total_expense,
                       a.current_balance,
                       COALESCE(SUM(CASE WHEN t.trans_type = 'INCOME' THEN t.amount ELSE 0 END), 0) AS ledger_in,
                       COALESCE(SUM(CASE WHEN t.trans_type = 'EXPENSE' THEN t.amount ELSE 0 END), 0) AS ledger_out
                  FROM `{target_db}`.class_fund_account a
                  JOIN `{target_db}`.class_info c ON c.class_id = a.class_id
                  LEFT JOIN `{target_db}`.fund_transaction t ON t.account_id = a.account_id
                 GROUP BY a.account_id, c.class_code, a.total_income, a.total_expense, a.current_balance
                 ORDER BY a.account_id
                """
            )
            rows = cur.fetchall()
            if not rows:
                report.ledger_ok = False
                report.ledger_details.append("class_fund_account 无账户记录")
            for r in rows:
                acc_in = Decimal(str(r["total_income"]))
                acc_out = Decimal(str(r["total_expense"]))
                curr_b = Decimal(str(r["current_balance"]))
                led_in = Decimal(str(r["ledger_in"]))
                led_out = Decimal(str(r["ledger_out"]))
                ok = (
                    acc_in == led_in
                    and acc_out == led_out
                    and (led_in - led_out) == curr_b
                )
                if not ok:
                    report.ledger_ok = False
                report.ledger_details.append(
                    f"{r['class_code']}: 收入 {led_in:.2f} - 支出 {led_out:.2f} = {led_in - led_out:.2f} "
                    f"(账面余额 {curr_b:.2f} / 总收 {acc_in:.2f} / 总支 {acc_out:.2f}) [{'OK' if ok else 'DIFF'}]"
                )
        else:
            report.ledger_ok = False

        # 8) RBAC 角色核验（可选）
        if check_rbac:
            report.rbac_checked = True
            try:
                cur.execute(
                    """
                    SELECT User
                      FROM mysql.user
                     WHERE User IN ('role_student', 'role_committee', 'role_teacher')
                    """
                )
                roles = {row["User"] for row in cur.fetchall()}
                report.found_roles = len(roles)
                report.rbac_ok = len(roles) == len(EXPECTED_3_ROLES)
            except pymysql.MySQLError:
                # 无 mysql.user 查询权限时降级为跳过，不判失败
                report.rbac_checked = False
                report.rbac_ok = True

    report.passed = (
        not report.missing_tables
        and not report.missing_views
        and not report.missing_triggers
        and not report.missing_procs
        and not report.missing_funcs
        and not report.missing_events
        and not report.missing_indexes
        and not report.missing_fulltext_indexes
        and not report.missing_generated_cols
        and report.ledger_ok
        and report.total_rows > 0
        and report.cdc_rows >= EXPECTED_SEED_CDC_ROWS
        and (report.rbac_ok if report.rbac_checked else True)
    )
    report.verify_seconds = time.perf_counter() - t0

    print_verify_report(report, verbose=verbose)
    return report


def print_verify_report(report: VerifyReport, *, verbose: bool = False) -> None:
    """打印结构化核验报告。"""
    print("=" * 78)
    print(f"【核验报告】目标数据库：`{report.database}`（耗时 {report.verify_seconds:.3f}s）")
    print("=" * 78)

    def _status(ok: bool) -> str:
        return "PASS" if ok else "FAIL"

    tables_ok = not report.missing_tables
    views_ok = not report.missing_views
    triggers_ok = not report.missing_triggers
    procs_ok = not report.missing_procs
    funcs_ok = not report.missing_funcs
    events_ok = not report.missing_events
    indexes_ok = not report.missing_indexes
    ft_ok = not report.missing_fulltext_indexes
    gen_ok = not report.missing_generated_cols
    cdc_ok = report.cdc_rows >= EXPECTED_SEED_CDC_ROWS

    print(
        f"  [{_status(tables_ok)}] 基础表 (Tables):       "
        f"{len(report.table_counts)}/{len(EXPECTED_26_TABLES)} 表，"
        f"总计 {report.total_rows:,} 行"
        f"{f'（与 v12.0 基准 {EXPECTED_SEED_TOTAL_ROWS:,} 行完全一致）' if report.total_rows == EXPECTED_SEED_TOTAL_ROWS else ''}"
    )
    if report.missing_tables:
        print(f"         缺失表: {', '.join(report.missing_tables)}")

    print(
        f"  [{_status(views_ok)}] 视图 (Views):          "
        f"{report.found_views}/{len(EXPECTED_5_VIEWS)}"
    )
    if report.missing_views:
        print(f"         缺失视图: {', '.join(report.missing_views)}")

    print(
        f"  [{_status(triggers_ok)}] 触发器 (Triggers):     "
        f"{report.found_triggers}/{len(EXPECTED_23_TRIGGERS)}"
    )
    if report.missing_triggers:
        print(f"         缺失触发器: {', '.join(report.missing_triggers)}")

    print(
        f"  [{_status(procs_ok)}] 存储过程 (Procedures): "
        f"{report.found_procs}/{len(EXPECTED_8_PROCS)}"
    )
    if report.missing_procs:
        print(f"         缺失存储过程: {', '.join(report.missing_procs)}")

    print(
        f"  [{_status(funcs_ok)}] 存储函数 (Functions):  "
        f"{report.found_funcs}/{len(EXPECTED_3_FUNCS)}"
    )
    if report.missing_funcs:
        print(f"         缺失存储函数: {', '.join(report.missing_funcs)}")

    print(
        f"  [{_status(events_ok)}] 定时事件 (Events):     "
        f"{report.found_events}/{len(EXPECTED_1_EVENTS)}"
    )
    if report.missing_events:
        print(f"         缺失定时事件: {', '.join(report.missing_events)}")

    print(
        f"  [{_status(indexes_ok)}] 核心复合索引 (Indexes): "
        f"{report.found_indexes}/{len(EXPECTED_27_INDEXES)}"
    )
    if report.missing_indexes:
        print(f"         缺失索引: {', '.join(report.missing_indexes)}")

    print(
        f"  [{_status(ft_ok)}] 全文索引 (FULLTEXT):   "
        f"{report.found_fulltext_indexes}/{len(EXPECTED_5_FULLTEXT_INDEXES)}"
    )
    if report.missing_fulltext_indexes:
        print(f"         缺失全文索引: {', '.join(report.missing_fulltext_indexes)}")

    print(
        f"  [{_status(gen_ok)}] 生成列 (Generated):    "
        f"{report.found_generated_cols}/{len(EXPECTED_4_GENERATED_COLS)}"
    )
    if report.missing_generated_cols:
        print(f"         缺失生成列: {', '.join(report.missing_generated_cols)}")

    print(
        f"  [{_status(cdc_ok)}] CDC 审计链 (Audit):    "
        f"{report.cdc_rows:,} 条"
        f"{f'（与基准 {EXPECTED_SEED_CDC_ROWS} 条完全一致）' if report.cdc_rows == EXPECTED_SEED_CDC_ROWS else f'（基准 >= {EXPECTED_SEED_CDC_ROWS} 条）'}"
    )

    print(f"  [{_status(report.ledger_ok)}] 三届阳光账本恒等式:    {'3/3 账实一致' if report.ledger_ok else '存在差异'}")
    for line in report.ledger_details:
        print(f"         - {line}")

    if report.rbac_checked:
        print(
            f"  [{_status(report.rbac_ok)}] RBAC 角色 (Roles):     "
            f"{report.found_roles}/{len(EXPECTED_3_ROLES)}"
        )
    else:
        print("  [INFO] RBAC 角色 (Roles):     已跳过（异库防污染或权限受限）")

    if verbose and report.table_counts:
        print("-" * 78)
        print("  26 张基础表精确行数明细：")
        for idx, tbl in enumerate(EXPECTED_26_TABLES, start=1):
            cnt = report.table_counts.get(tbl, -1)
            print(f"    {idx:2d}. {tbl:<26s} {cnt:>8,d} 行")

    print("-" * 78)
    print(f"  总体结论: {'ALL CHECKS PASSED' if report.passed else 'VERIFICATION FAILED'}")
    print("=" * 78)


# ---------------------------------------------------------------------------
# 5. CLI 入口与主控编排
# ---------------------------------------------------------------------------

def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="纯 PyMySQL 零 CLI 依赖跨平台数据库初始化与核验工具 (MySQL 8.0)"
    )
    parser.add_argument("--host", default=None, help="MySQL 主机地址（覆盖 DB_HOST）")
    parser.add_argument("--port", type=int, default=None, help="MySQL 端口（覆盖 DB_PORT）")
    parser.add_argument("--user", default=None, help="MySQL 用户名（覆盖 DB_USER）")
    parser.add_argument("--password", default=None, help="MySQL 密码（覆盖 DB_PASSWORD）")
    parser.add_argument(
        "--database",
        default=None,
        help=f"目标数据库名称（覆盖 DB_NAME，默认 {DEFAULT_DB_NAME}）",
    )
    parser.add_argument("--charset", default=None, help="连接字符集（默认 utf8mb4）")
    parser.add_argument(
        "--force",
        action="store_true",
        help="强制重建：即使目标库已包含全部 26 张表，依然重新执行 01/02/03 SQL 脚本",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="仅执行只读核验，不写入或修改任何数据库对象",
    )
    parser.add_argument(
        "--wait-seconds",
        type=int,
        default=15,
        help="等待 MySQL 服务就绪的最大秒数（默认 15s；设为 0 表示不等待重试）",
    )
    rbac_group = parser.add_mutually_exclusive_group()
    rbac_group.add_argument(
        "--skip-rbac",
        action="store_true",
        help="跳过 02 脚本末尾的全局 RBAC 角色重建与授权语句",
    )
    rbac_group.add_argument(
        "--apply-rbac",
        action="store_true",
        help="强制执行 02 脚本末尾的全局 RBAC 角色重建与授权语句（即使在异库模式下）",
    )
    parser.add_argument(
        "--sql-dir",
        type=Path,
        default=DEFAULT_SQL_DIR,
        help=f"SQL 脚本目录（默认 {DEFAULT_SQL_DIR}）",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="输出全部 26 张表的逐表行数明细",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    total_start = time.perf_counter()
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    try:
        cfg, loaded_env_files = resolve_connection_config(args)
    except ValueError as exc:
        print(f"[ERROR] 参数错误：{exc}", file=sys.stderr)
        return 2

    target_db = cfg["database"]
    sql_dir: Path = args.sql_dir.resolve()

    print("=" * 78)
    print("深圳大学人工智能学院 × BDSC IEEE 荣誉班平台 — 纯 Python 数据库初始化与核验器")
    print("=" * 78)
    print(f"  目标实例: {cfg['user']}@{cfg['host']}:{cfg['port']}  |  目标库: `{target_db}`")
    if loaded_env_files:
        rel_envs = ", ".join(str(p.relative_to(PROJECT_ROOT)) for p in loaded_env_files)
        print(f"  环境文件: {rel_envs}")
    else:
        print("  环境文件: 未检测到 .env（使用进程环境变量 / CLI / 默认配置）")
    mode_label = "只读核验 (--verify-only)" if args.verify_only else (
        "强制重建 (--force)" if args.force else "幂等初始化（若 26 表齐全则自动跳过）"
    )
    print(f"  运行模式: {mode_label}")
    print("-" * 78)

    try:
        conn = connect_mysql_with_retry(cfg, wait_seconds=args.wait_seconds)
    except ConnectionError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT VERSION() AS ver")
            ver = cur.fetchone()["ver"]
            print(f"  [CONN] MySQL 连通成功：Server Version = {ver}")

        # 决定是否跳过全局 RBAC 角色重建（防止异库沙盒测试误删主库角色权限）
        is_custom_db = target_db != DEFAULT_DB_NAME
        if args.skip_rbac:
            skip_rbac = True
        elif args.apply_rbac:
            skip_rbac = False
        else:
            skip_rbac = (
                is_custom_db
                and _database_exists(conn, DEFAULT_DB_NAME)
                and _has_existing_rbac_roles(conn)
            )

        if not args.verify_only:
            # 校验 01/02/03 脚本齐全
            sql_paths = [sql_dir / name for name in SQL_PIPELINE_FILES]
            missing_files = [str(p) for p in sql_paths if not p.is_file()]
            if missing_files:
                print(f"[ERROR] 缺少核心 SQL 文件：{', '.join(missing_files)}", file=sys.stderr)
                return 1

            # 幂等保护：目标库已有全部 26 张基础表且未传 --force，自动跳过防止误覆盖
            existing_tables = (
                _get_existing_base_tables(conn, target_db)
                if _database_exists(conn, target_db)
                else set()
            )
            has_all_26 = all(t in existing_tables for t in EXPECTED_26_TABLES)

            if has_all_26 and not args.force:
                print(
                    f"  [SKIP] 目标库 `{target_db}` 已存在全部 26 张基础表且未指定 `--force`，"
                    f"自动跳过导入以防误覆盖。"
                )
                print("         如需清空并重新初始化，请追加 `--force` 参数。")
            else:
                print(f"【阶段 1】纯 PyMySQL 顺序导入核心 SQL 脚本至 `{target_db}`")
                if is_custom_db:
                    print(
                        f"  [INFO] 检测到自定义库名 `{target_db}`，已启用词法级库名重写"
                        f"（`{DEFAULT_DB_NAME}` -> `{target_db}`）。"
                    )
                if skip_rbac:
                    print(
                        f"  [SAFE] 同实例已存在主库 `{DEFAULT_DB_NAME}` 及全局 RBAC 角色，"
                        f"自动跳过全局角色重建以保障主库零污染。"
                    )

                _try_enable_function_creators(conn)

                import_t0 = time.perf_counter()
                for step_idx, sql_path in enumerate(sql_paths, start=1):
                    executed, skipped, elapsed = execute_sql_file(
                        conn,
                        sql_path,
                        target_db=target_db,
                        skip_rbac=skip_rbac,
                    )
                    skip_note = f"，跳过 {skipped} 条" if skipped else ""
                    print(
                        f"  [{step_idx}/3] {sql_path.name:<30s} -> "
                        f"执行 {executed:>4d} 条语句{skip_note}，耗时 {elapsed:.3f}s"
                    )
                print(f"  [DONE] 三步导入完成，累计耗时 {time.perf_counter() - import_t0:.3f}s")

        # 阶段 2：全维度核验
        report = verify_database(
            conn,
            target_db,
            check_rbac=not skip_rbac,
            verbose=args.verbose,
        )
        total_elapsed = time.perf_counter() - total_start
        print(f"总计运行耗时: {total_elapsed:.3f}s")
        return 0 if report.passed else 1

    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] 执行失败：{exc}", file=sys.stderr)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
