"""MySQL 8.0 连接池、事务管理与请求级 SQL 追踪引擎。"""

from __future__ import annotations

import json
import os
import queue
import re
import sys
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime, time as dt_time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, Generator, Iterable, List, NoReturn, Optional, Sequence, Tuple, Union

import pymysql
import pymysql.cursors
from pymysql.connections import Connection

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
_ENV_LOADED = False


def _parse_dotenv_fallback(env_path: Path) -> None:
    """无 python-dotenv 时的零依赖 .env 兜底解析（绝不覆盖已有进程环境变量）。"""
    for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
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
        os.environ.setdefault(key, val)


def load_project_env(*, force: bool = False) -> List[Path]:
    """按 backend/.env -> 仓库根 .env 顺序加载可选环境文件，且不覆盖已有环境变量。"""
    global _ENV_LOADED
    if _ENV_LOADED and not force:
        return []
    _ENV_LOADED = True
    try:
        from dotenv import load_dotenv as _dotenv_load  # type: ignore[import-not-found]
    except ImportError:
        _dotenv_load = None

    loaded: List[Path] = []
    for candidate in (BACKEND_DIR / ".env", PROJECT_ROOT / ".env"):
        if not candidate.is_file():
            continue
        if _dotenv_load is not None:
            _dotenv_load(dotenv_path=candidate, override=False)
        else:
            _parse_dotenv_fallback(candidate)
        loaded.append(candidate)
    return loaded


load_project_env()


def get_db_config() -> Dict[str, Any]:
    """读取 MySQL 连接配置（环境变量优先）。"""
    env = os.environ
    return {
        "host": env.get("DB_HOST") or env.get("MYSQL_HOST") or "127.0.0.1",
        "port": int(env.get("DB_PORT") or env.get("MYSQL_PORT") or 3306),
        "user": env.get("DB_USER") or env.get("MYSQL_USER") or "root",
        "password": env["DB_PASSWORD"] if "DB_PASSWORD" in env else env.get("MYSQL_PASSWORD", env.get("DB_PASS", "")),
        "database": env.get("DB_NAME") or env.get("MYSQL_DATABASE") or env.get("DB_DATABASE") or "class_affairs_db",
        "charset": env.get("DB_CHARSET", "utf8mb4"),
    }


class DatabaseTriggerError(Exception):
    """MySQL 触发器/存储过程抛出 SIGNAL SQLSTATE '45000' (1644) 的业务拦截异常。"""

    def __init__(self, message: str, sql: str = "", code: int = 1644):
        super().__init__(message)
        self.message = message
        self.sql = sql
        self.code = code


def serialize_value(val: Any) -> Any:
    """递归将 Decimal/datetime/date/time/timedelta/bytes 转为 JSON 兼容类型。"""
    if val is None:
        return None
    if isinstance(val, Decimal):
        num = float(val)
        return 0.0 if num == 0 else num
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(val, date):
        return val.isoformat()
    if isinstance(val, dt_time):
        return val.strftime("%H:%M:%S")
    if isinstance(val, timedelta):
        total_seconds = int(val.total_seconds())
        sign = "-" if total_seconds < 0 else ""
        hours, remainder = divmod(abs(total_seconds), 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{sign}{hours:02d}:{minutes:02d}:{seconds:02d}"
    if isinstance(val, (bytes, bytearray)):
        return val.decode("utf-8", errors="replace")
    if isinstance(val, dict):
        return {str(k): serialize_value(v) for k, v in val.items()}
    if isinstance(val, (list, tuple, set)):
        return [serialize_value(item) for item in val]
    return val


def serialize_row(row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    return None if row is None else {k: serialize_value(v) for k, v in row.items()}


def serialize_rows(rows: Optional[Sequence[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    return [{k: serialize_value(v) for k, v in row.items()} for row in rows] if rows else []


class DBJSONEncoder(json.JSONEncoder):
    def default(self, obj: Any) -> Any:
        converted = serialize_value(obj)
        return converted if converted is not obj else super().default(obj)


sql_trace_list: ContextVar[Optional[List[Dict[str, Any]]]] = ContextVar("sql_trace_list", default=None)
_tx_conn_var: ContextVar[Optional[Connection]] = ContextVar("db_tx_conn", default=None)

KNOWN_VIEWS = {
    "v_activity_overview",
    "v_class_fund_transparency",
    "v_notice_unread_tracker",
    "v_award_poll_leaderboard",
    "v_mentor_mentee_overview",
}

_VIEW_REGEX = re.compile(r"\b(v_[a-zA-Z0-9_]+)\b", re.IGNORECASE)
_PROC_REGEX = re.compile(r"\b(sp_[a-zA-Z0-9_]+)\b", re.IGNORECASE)
_TRIG_REGEX = re.compile(r"\b(trg_[a-zA-Z0-9_]+|tr_[a-zA-Z0-9_]+)\b", re.IGNORECASE)
_UK_REGEX = re.compile(r"\b(uk_[a-zA-Z0-9_]+)\b", re.IGNORECASE)
_CATALOG_REGEX = re.compile(r"\binformation_schema\.([a-zA-Z0-9_]+)\b", re.IGNORECASE)
_TABLE_TARGET_REGEX = re.compile(r"\b(?:FROM|JOIN|INTO|UPDATE)\s+`?([a-zA-Z_][a-zA-Z0-9_]*)`?", re.IGNORECASE)
_IGNORED_TABLE_TOKENS = {"information_schema", "select", "dual"}
_SQL_OPERATIONS = {"SELECT", "INSERT", "UPDATE", "DELETE", "CALL", "WITH", "EXPLAIN"}


def init_sql_trace() -> List[Dict[str, Any]]:
    traces: List[Dict[str, Any]] = []
    sql_trace_list.set(traces)
    return traces


def _ensure_trace_list() -> List[Dict[str, Any]]:
    traces = sql_trace_list.get()
    if traces is None:
        traces = []
        sql_trace_list.set(traces)
    return traces


def get_current_traces() -> List[Dict[str, Any]]:
    traces = sql_trace_list.get()
    return serialize_value(list(traces)) if traces else []


def _normalize_sql(sql: str) -> str:
    return re.sub(r"\s+", " ", (sql or "").strip())


def _format_sql_preview(conn: Optional[Connection], sql: str, params: Any = None) -> str:
    """生成仅用于透视面板展示的参数化 SQL 预览（实际执行仍严格参数化）。"""
    clean_sql = _normalize_sql(sql)
    if params in (None, (), []) or conn is None:
        return clean_sql
    try:
        if isinstance(params, dict):
            escaped: Any = {k: conn.escape(serialize_value(v)) for k, v in params.items()}
        elif isinstance(params, (list, tuple)):
            escaped = tuple(conn.escape(serialize_value(v)) for v in params)
        else:
            escaped = conn.escape(serialize_value(params))
        return clean_sql % escaped
    except Exception:
        return clean_sql


def _extend_unique(target: List[str], items: Iterable[str], *, case_insensitive: bool = False) -> None:
    seen = {x.lower() for x in target} if case_insensitive else set(target)
    for item in items:
        key = item.lower() if case_insensitive else item
        if key not in seen:
            seen.add(key)
            target.append(item)


def _infer_trigger_target(clean: str, operation: str, table_hits: List[str], explicit_proc: Optional[str]) -> str:
    explicit_hit = _TRIG_REGEX.search(clean) or _UK_REGEX.search(clean)
    if explicit_hit:
        return explicit_hit.group(1).lower()

    table_set = set(table_hits)
    rules = (
        ("expense_claim" in table_set, "trg_before_expense_claim_approve"),
        ("fund_transaction" in table_set, "trg_before_fund_trans_delete" if operation == "DELETE" else "trg_before_fund_trans_update"),
        ("award_vote" in table_set, "trg_before_award_vote_insert"),
        (
            explicit_proc == "sp_register_activity_safe" or "activity_registration" in table_set,
            "trg_before_activity_reg_update" if operation == "UPDATE" else "trg_before_activity_reg_insert",
        ),
    )
    for matched, target_name in rules:
        if matched:
            return target_name
    return explicit_proc or (table_hits[0] if table_hits else "SIGNAL SQLSTATE '45000'")


def _detect_kernel_objects(
    sql: str,
    explicit_proc: Optional[str] = None,
    is_trigger_blocked: bool = False,
) -> Tuple[str, str, str, List[str]]:
    clean = _normalize_sql(sql)
    first_token = clean.split(" ", 1)[0].upper() if clean else "SQL"
    operation = "SELECT" if first_token == "WITH" else (first_token if first_token in _SQL_OPERATIONS else "SQL")

    matched_objects: List[str] = []
    if explicit_proc:
        operation = "CALL"
        matched_objects.append(explicit_proc)
    _extend_unique(matched_objects, (m.lower() for m in _PROC_REGEX.findall(clean)), case_insensitive=True)

    sql_lower = clean.lower()
    found_views: List[str] = []
    _extend_unique(found_views, (kv for kv in KNOWN_VIEWS if kv in sql_lower))
    _extend_unique(found_views, (m.lower() for m in _VIEW_REGEX.findall(clean)))
    _extend_unique(matched_objects, found_views)

    catalog_hits = [f"information_schema.{m.lower()}" for m in _CATALOG_REGEX.findall(clean)]
    _extend_unique(matched_objects, catalog_hits)

    view_set = set(found_views)
    table_hits: List[str] = []
    _extend_unique(
        table_hits,
        (t for m in _TABLE_TARGET_REGEX.findall(clean) if (t := m.lower()) not in _IGNORED_TABLE_TOKENS and t not in view_set),
    )
    _extend_unique(matched_objects, table_hits)

    # 优先级：TRIGGER > PROCEDURE > VIEW > SYSTEM_CATALOG > TABLE
    if is_trigger_blocked:
        return operation, "TRIGGER", _infer_trigger_target(clean, operation, table_hits, explicit_proc), matched_objects
    if explicit_proc or operation == "CALL" or any(obj.startswith("sp_") for obj in matched_objects):
        proc_obj = explicit_proc or next((o for o in matched_objects if o.startswith("sp_")), "stored_procedure")
        return "CALL", "PROCEDURE", proc_obj, matched_objects
    if found_views:
        return operation, "VIEW", found_views[0], matched_objects
    if catalog_hits:
        return operation, "SYSTEM_CATALOG", catalog_hits[0], matched_objects
    return operation, "TABLE", (table_hits[0] if table_hits else "class_affairs_db"), matched_objects


def record_sql_trace(
    *,
    sql: str,
    rendered_sql: Optional[str] = None,
    params: Any = None,
    duration_ms: float = 0.0,
    status: str = "OK",
    row_count: int = 0,
    tag: Optional[str] = None,
    explicit_proc: Optional[str] = None,
    error: Optional[str] = None,
) -> Dict[str, Any]:
    """向当前请求上下文写入一条结构化 SQL 追踪记录。"""
    traces = _ensure_trace_list()
    is_trigger_blocked = status == "TRIGGER_BLOCKED"
    operation, object_type, object_name, objects = _detect_kernel_objects(
        sql, explicit_proc=explicit_proc, is_trigger_blocked=is_trigger_blocked
    )
    entry: Dict[str, Any] = {
        "seq": len(traces) + 1,
        "sql": rendered_sql or _normalize_sql(sql),
        "raw_sql": _normalize_sql(sql),
        "params": serialize_value(params) if params not in (None, (), []) else None,
        "operation": operation,
        "object_type": object_type,
        "object_name": object_name,
        "objects": objects,
        "view": object_name if object_type == "VIEW" else None,
        "procedure": object_name if object_type == "PROCEDURE" else explicit_proc,
        "trigger_name": object_name if is_trigger_blocked else None,
        "trigger_blocked": is_trigger_blocked,
        "tag": tag or f"{object_type}:{object_name}",
        "status": status,
        "row_count": int(row_count or 0),
        "duration_ms": round(float(duration_ms), 3),
        "error": error,
        "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
    }
    traces.append(entry)
    return entry


def _safe_close(conn: Optional[Connection]) -> None:
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass


class MySQLConnectionPool:
    """基于 LifoQueue 的线程安全 PyMySQL 连接池，支持配置变更刷新与断线重连。"""

    def __init__(self, maxsize: int = 24):
        self._maxsize = maxsize
        self._pool: queue.LifoQueue[Connection] = queue.LifoQueue(maxsize=maxsize)
        self._lock = threading.Lock()
        self._config_snapshot: Optional[Dict[str, Any]] = None

    def _create_connection(self) -> Connection:
        return pymysql.connect(
            **get_db_config(),
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,
            connect_timeout=5,
            read_timeout=20,
            write_timeout=20,
        )

    def acquire(self) -> Connection:
        cfg = get_db_config()
        with self._lock:
            if self._config_snapshot != cfg:
                while not self._pool.empty():
                    try:
                        _safe_close(self._pool.get_nowait())
                    except queue.Empty:
                        break
                self._config_snapshot = dict(cfg)

        while not self._pool.empty():
            try:
                conn = self._pool.get_nowait()
            except queue.Empty:
                break
            try:
                conn.ping(reconnect=True)
                if not conn.get_autocommit():
                    conn.autocommit(True)
                return conn
            except Exception:
                _safe_close(conn)

        return self._create_connection()

    def release(self, conn: Optional[Connection], *, discard: bool = False) -> None:
        if conn is None:
            return
        if discard or not getattr(conn, "open", False):
            _safe_close(conn)
            return
        try:
            if not conn.get_autocommit():
                conn.autocommit(True)
            self._pool.put_nowait(conn)
        except Exception:
            _safe_close(conn)


_pool = MySQLConnectionPool(maxsize=24)
_proc_meta_cache: Dict[str, List[Dict[str, Any]]] = {}
_proc_meta_lock = threading.Lock()


@contextmanager
def _checkout_connection() -> Generator[Tuple[Connection, bool], None, None]:
    """优先复用当前事务连接；否则从连接池借出并在退出时归还。"""
    tx_conn = _tx_conn_var.get()
    if tx_conn is not None:
        yield tx_conn, True
        return

    conn = _pool.acquire()
    discard = False
    try:
        yield conn, False
    except pymysql.err.OperationalError as err:
        # 1644 为业务触发器拦截，连接本身完好；其余协议/网络错误丢弃连接
        if not err.args or err.args[0] != 1644:
            discard = True
        raise
    except pymysql.err.Error:
        discard = True
        raise
    finally:
        _pool.release(conn, discard=discard)


def _record_and_raise_sql_error(
    err: Exception,
    *,
    sql: str,
    rendered: str,
    params: Any,
    t0: float,
    tag: Optional[str] = None,
    trigger_tag: Optional[str] = None,
    explicit_proc: Optional[str] = None,
) -> NoReturn:
    is_trigger = isinstance(err, pymysql.err.OperationalError) and bool(err.args) and err.args[0] == 1644
    msg = (str(err.args[1]) if len(err.args) > 1 else str(err)) if is_trigger else str(err)
    record_sql_trace(
        sql=sql,
        rendered_sql=rendered,
        params=params,
        duration_ms=(time.perf_counter() - t0) * 1000.0,
        status="TRIGGER_BLOCKED" if is_trigger else "ERROR",
        row_count=0,
        tag=(trigger_tag or tag) if is_trigger else tag,
        explicit_proc=explicit_proc,
        error=msg,
    )
    if is_trigger:
        raise DatabaseTriggerError(message=msg, sql=rendered) from err
    raise err


def _execute_traced(sql: str, params: Any = None, mode: str = "all", tag: Optional[str] = None) -> Any:
    with _checkout_connection() as (conn, _):
        rendered = _format_sql_preview(conn, sql, params)
        t0 = time.perf_counter()
        try:
            with conn.cursor() as cur:
                affected = cur.execute(sql, params)
                if mode == "all":
                    result: Any = serialize_rows(cur.fetchall())
                    row_count = len(result)
                elif mode == "one":
                    result = serialize_row(cur.fetchone())
                    row_count = 1 if result is not None else 0
                elif mode == "write":
                    last_id = cur.lastrowid
                    result = int(last_id) if (sql.lstrip().upper().startswith("INSERT") and last_id) else int(affected)
                    row_count = affected
                else:
                    raise ValueError(f"不支持的 SQL 执行模式: {mode}")

            record_sql_trace(
                sql=sql,
                rendered_sql=rendered,
                params=params,
                duration_ms=(time.perf_counter() - t0) * 1000.0,
                status="OK",
                row_count=row_count,
                tag=tag,
            )
            return result
        except Exception as err:
            _record_and_raise_sql_error(err, sql=sql, rendered=rendered, params=params, t0=t0, tag=tag)


def query_all(sql: str, params: Any = None, tag: Optional[str] = None) -> List[Dict[str, Any]]:
    return _execute_traced(sql, params=params, mode="all", tag=tag)


def query_one(sql: str, params: Any = None, tag: Optional[str] = None) -> Optional[Dict[str, Any]]:
    return _execute_traced(sql, params=params, mode="one", tag=tag)


def query_scalar(sql: str, params: Any = None, default: Any = 0, tag: Optional[str] = None) -> Any:
    row = query_one(sql, params=params, tag=tag)
    if not row:
        return default
    first_val = next(iter(row.values()), None)
    return default if first_val is None else first_val


def execute_write(sql: str, params: Any = None, tag: Optional[str] = None) -> int:
    return _execute_traced(sql, params=params, mode="write", tag=tag)


def _get_proc_param_modes(conn: Connection, proc_name: str) -> List[Dict[str, Any]]:
    """查询并缓存存储过程参数模式（不计入业务 SQL 追踪）。"""
    key = proc_name.lower()
    with _proc_meta_lock:
        if key in _proc_meta_cache:
            return _proc_meta_cache[key]

    modes: List[Dict[str, Any]] = []
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT PARAMETER_MODE AS mode, PARAMETER_NAME AS name "
                "FROM information_schema.PARAMETERS "
                "WHERE SPECIFIC_SCHEMA = DATABASE() AND LOWER(SPECIFIC_NAME) = %s AND ORDINAL_POSITION > 0 "
                "ORDER BY ORDINAL_POSITION ASC",
                (key,),
            )
            modes = list(cur.fetchall() or [])
    except Exception:
        modes = []

    if modes:
        with _proc_meta_lock:
            _proc_meta_cache[key] = modes
    return modes


def _prepare_proc_call(
    conn: Connection,
    proc_name: str,
    arg_list: List[Any],
    out_count: int,
) -> Tuple[str, List[Any], List[str], List[str], List[Tuple[str, Any]]]:
    in_values: List[Any] = []
    call_tokens: List[str] = []
    out_var_names: List[str] = []
    out_param_labels: List[str] = []
    inout_inits: List[Tuple[str, Any]] = []
    meta = _get_proc_param_modes(conn, proc_name) if out_count > 0 else []

    if out_count > 0 and meta and len(arg_list) == len(meta):
        out_idx = 0
        for idx, p_info in enumerate(meta):
            mode = str(p_info.get("mode") or "IN").upper()
            if mode in ("OUT", "INOUT") and out_idx < out_count:
                var_name = f"@_sp_out_{out_idx}"
                if mode == "INOUT":
                    inout_inits.append((var_name, arg_list[idx]))
                out_var_names.append(var_name)
                out_param_labels.append(str(p_info.get("name") or f"out_{out_idx}"))
                call_tokens.append(var_name)
                out_idx += 1
            else:
                call_tokens.append("%s")
                in_values.append(arg_list[idx])
    else:
        call_tokens.extend("%s" for _ in arg_list)
        in_values.extend(arg_list)
        out_meta = meta[-out_count:] if (out_count > 0 and meta and len(arg_list) == len(meta) - out_count) else []
        for idx in range(out_count):
            var_name = f"@_sp_out_{idx}"
            label = out_meta[idx].get("name") if idx < len(out_meta) and out_meta[idx].get("name") else f"out_{idx}"
            out_var_names.append(var_name)
            out_param_labels.append(str(label))
            call_tokens.append(var_name)

    return f"CALL {proc_name}({', '.join(call_tokens)})", in_values, out_var_names, out_param_labels, inout_inits


def call_proc(
    proc_name: str,
    args: Sequence[Any] = (),
    out_count: int = 0,
    tag: Optional[str] = None,
) -> Union[List[Dict[str, Any]], Dict[str, Any]]:
    """调用存储过程并记录追踪；out_count > 0 时返回含 out/out_map 的字典。"""
    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", proc_name):
        raise ValueError(f"非法存储过程名称: {proc_name}")

    arg_list = list(args) if args is not None else []
    with _checkout_connection() as (conn, _):
        call_sql, in_values, out_var_names, out_param_labels, inout_inits = _prepare_proc_call(
            conn, proc_name, arg_list, out_count
        )
        in_params = tuple(in_values) if in_values else None
        rendered = _format_sql_preview(conn, call_sql, tuple(in_values))
        t0 = time.perf_counter()

        try:
            result_sets: List[List[Dict[str, Any]]] = []
            out_values: List[Any] = []
            out_map: Dict[str, Any] = {}
            with conn.cursor() as cur:
                if out_var_names:
                    inout_names = {var for var, _ in inout_inits}
                    reset_vars = [v for v in out_var_names if v not in inout_names]
                    if reset_vars:
                        cur.execute("SET " + ", ".join(f"{v} = NULL" for v in reset_vars))
                    for var_name, init_val in inout_inits:
                        cur.execute(f"SET {var_name} = %s", (init_val,))

                cur.execute(call_sql, in_params)
                while True:
                    if cur.description is not None:
                        result_sets.append(serialize_rows(cur.fetchall()))
                    if not cur.nextset():
                        break

                if out_var_names:
                    cur.execute("SELECT " + ", ".join(f"{v} AS `out_{i}`" for i, v in enumerate(out_var_names)))
                    out_row = serialize_row(cur.fetchone()) or {}
                    for i, label in enumerate(out_param_labels):
                        val = out_row.get(f"out_{i}")
                        out_values.append(val)
                        out_map[label] = val

            primary_rows = result_sets[-1] if result_sets else []
            record_sql_trace(
                sql=call_sql,
                rendered_sql=rendered,
                params=in_params,
                duration_ms=(time.perf_counter() - t0) * 1000.0,
                status="OK",
                row_count=len(primary_rows) if primary_rows else len(out_values),
                tag=tag or f"调用存储过程 {proc_name}",
                explicit_proc=proc_name,
            )
            if out_count > 0:
                return {"rows": primary_rows, "result_sets": result_sets, "out": out_values, "out_map": out_map}
            return primary_rows
        except Exception as err:
            _record_and_raise_sql_error(
                err,
                sql=call_sql,
                rendered=rendered,
                params=in_params,
                t0=t0,
                tag=tag or f"调用存储过程 {proc_name}",
                trigger_tag=tag or f"存储过程/触发器拦截 {proc_name}",
                explicit_proc=proc_name,
            )


class TransactionSession:
    def __init__(self, conn: Connection):
        self.conn = conn

    def cursor(self):
        return self.conn.cursor()

    def query_all(self, sql: str, params: Any = None, tag: Optional[str] = None) -> List[Dict[str, Any]]:
        return query_all(sql, params=params, tag=tag)

    def query_one(self, sql: str, params: Any = None, tag: Optional[str] = None) -> Optional[Dict[str, Any]]:
        return query_one(sql, params=params, tag=tag)

    def execute_write(self, sql: str, params: Any = None, tag: Optional[str] = None) -> int:
        return execute_write(sql, params=params, tag=tag)

    def call_proc(
        self, proc_name: str, args: Sequence[Any] = (), out_count: int = 0, tag: Optional[str] = None
    ) -> Union[List[Dict[str, Any]], Dict[str, Any]]:
        return call_proc(proc_name, args=args, out_count=out_count, tag=tag)


@contextmanager
def transaction(tag: Optional[str] = None) -> Generator[TransactionSession, None, None]:
    """显式事务上下文管理器（支持重入嵌套，正常提交、异常回滚）。"""
    existing_conn = _tx_conn_var.get()
    if existing_conn is not None:
        yield TransactionSession(existing_conn)
        return

    conn = _pool.acquire()
    discard = False
    token = _tx_conn_var.set(conn)
    try:
        conn.autocommit(False)
        yield TransactionSession(conn)
        conn.commit()
    except Exception as err:
        try:
            conn.rollback()
        except Exception:
            discard = True
        if isinstance(err, pymysql.err.InterfaceError) or (
            isinstance(err, pymysql.err.OperationalError) and (not err.args or err.args[0] != 1644)
        ):
            discard = True
        raise
    finally:
        _tx_conn_var.reset(token)
        try:
            if not discard and getattr(conn, "open", False):
                conn.autocommit(True)
        except Exception:
            discard = True
        _pool.release(conn, discard=discard)


# 确保 `backend.db` 与 `db` 共享同一模块单例与 ContextVar
sys.modules.setdefault("db", sys.modules[__name__])
sys.modules.setdefault("backend.db", sys.modules[__name__])
