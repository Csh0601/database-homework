"""数据库内核实验室：实时元数据拓扑、白名单 EXPLAIN、全局检索、CDC 审计与并发对抗路由。"""

from __future__ import annotations

import contextlib
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.auth import get_current_user, get_optional_user
from backend.db import query_all, query_one, record_sql_trace
from backend.services.kernel_audit import (
    ACTIVITY_STATUS_ZH,
    ANNOUNCEMENT_TYPE_ZH,
    AUDIT_STATUS_ZH,
    EXPLAIN_AB_SPECS,
    EXPLAIN_PRESET_MAP,
    LEAVE_TYPE_ZH,
    NOTICE_LEVEL_ZH,
    SAFE_IDENT_RE,
    TABLE_LAYOUT_MAP,
    assemble_schema_topology,
    execute_cdc_tamper_demo,
    get_cdc_audit_report,
    get_rbac_grants_report,
    open_db_connection,
    parse_explain_analyze,
    parse_explain_json,
    truncate_clean,
    warmup_explain_analyze,
)
from backend.utils import (
    escape_like_pattern,
    mask_real_name,
    parse_json_maybe,
    resolve_user_class_id,
    to_float,
    to_int,
)

router = APIRouter(prefix="/api/kernel", tags=["Database Kernel Lab"])

_ARENA_LOCK = threading.Lock()
_ARENA_SLOT_TABLE = "_tmp_arena_slot"
_ARENA_LOG_TABLE = "_tmp_arena_slot_log"


class ExplainPresetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preset_id: str = Field(..., min_length=1, max_length=64, description="白名单 EXPLAIN 预设 ID")


class CdcTamperDemoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    audit_id: Optional[int] = Field(default=None, ge=1, description="指定模拟暗改的 audit_id；留空默认中段第 5 条")
    delta_amount: float = Field(default=500.0, gt=0.0, le=1000000.0, description="模拟恶意加改金额（默认 +500.00 元）")


class ConcurrencyArenaRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    threads: int = Field(default=16, description="并发真实 MySQL 连接数（自动钳制到 8..24）")
    quota: int = Field(default=3, description="活动总名额（自动钳制到 1..5）")

    @field_validator("threads")
    @classmethod
    def _clamp_threads(cls, v: int) -> int:
        return max(8, min(24, int(v)))

    @field_validator("quota")
    @classmethod
    def _clamp_quota(cls, v: int) -> int:
        return max(1, min(5, int(v)))


class ExplainABRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preset_id: str = Field(default="fund_ledger_covering_idx", min_length=1, max_length=64, description="白名单复合索引预设 ID")


def _require_preset(preset_id: str, mapping: Dict[str, Dict[str, Any]], message: str) -> Dict[str, Any]:
    item = mapping.get(preset_id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": message, "allowed_presets": list(mapping.keys())},
        )
    return item


def _require_explain_value(row: Optional[Dict[str, Any]], detail: str) -> Any:
    if not row or "EXPLAIN" not in row:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=detail)
    return row["EXPLAIN"]


@router.get("/schema-topology", summary="获取数据库内核 v11.0.0 跨届全量拓扑元数据与 24 表无碰撞坐标")
def get_schema_topology(
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    """实时查询 MySQL 8.0 information_schema 元数据（24 表 / 257 列 / 46 外键 / 12 复合索引 / 5 视图 / 15 触发器 / 5 存储过程 / 3 存储函数 / 1 定时事件）并组装拓扑视图。"""
    table_rows = query_all(
        """
        SELECT
            TABLE_NAME AS table_name, ENGINE AS engine, TABLE_ROWS AS approx_rows,
            DATA_LENGTH AS data_length, INDEX_LENGTH AS index_length,
            AUTO_INCREMENT AS auto_increment, TABLE_COLLATION AS table_collation,
            TABLE_COMMENT AS table_comment
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE'
        ORDER BY TABLE_NAME ASC
        """,
        tag="Q1: 读取 24 张基表元数据 (information_schema.TABLES)",
    )

    base_table_names = [str(r["table_name"]) for r in table_rows]
    safe_table_names = [t for t in base_table_names if SAFE_IDENT_RE.fullmatch(t) and t in TABLE_LAYOUT_MAP]
    for t in base_table_names:
        if t not in safe_table_names and SAFE_IDENT_RE.fullmatch(t):
            safe_table_names.append(t)

    exact_row_map: Dict[str, int] = {}
    if safe_table_names:
        union_sql = " UNION ALL ".join(
            f"SELECT '{t}' AS table_name, COUNT(*) AS exact_rows FROM `{t}`" for t in safe_table_names
        )
        count_rows = query_all(union_sql, tag="Q1b: 精确实时统计 24 张基表行数 (UNION ALL COUNT)")
        exact_row_map = {str(r["table_name"]): to_int(r.get("exact_rows")) for r in count_rows}

    column_rows = query_all(
        """
        SELECT
            c.TABLE_NAME AS table_name, c.COLUMN_NAME AS column_name,
            c.ORDINAL_POSITION AS ordinal_position, c.COLUMN_TYPE AS column_type,
            c.DATA_TYPE AS data_type, c.IS_NULLABLE AS is_nullable,
            c.COLUMN_KEY AS column_key, c.COLUMN_DEFAULT AS column_default,
            c.EXTRA AS extra, c.COLUMN_COMMENT AS column_comment
        FROM information_schema.COLUMNS c
        JOIN information_schema.TABLES t
          ON t.TABLE_SCHEMA = c.TABLE_SCHEMA AND t.TABLE_NAME = c.TABLE_NAME
        WHERE c.TABLE_SCHEMA = DATABASE() AND t.TABLE_TYPE = 'BASE TABLE'
        ORDER BY c.TABLE_NAME ASC, c.ORDINAL_POSITION ASC
        """,
        tag="Q2: 读取 257 字段结构定义 (information_schema.COLUMNS)",
    )

    fk_rows = query_all(
        """
        SELECT
            kcu.CONSTRAINT_NAME AS constraint_name, kcu.TABLE_NAME AS source_table,
            kcu.COLUMN_NAME AS source_column, kcu.REFERENCED_TABLE_NAME AS target_table,
            kcu.REFERENCED_COLUMN_NAME AS target_column,
            rc.UPDATE_RULE AS update_rule, rc.DELETE_RULE AS delete_rule
        FROM information_schema.KEY_COLUMN_USAGE kcu
        JOIN information_schema.REFERENTIAL_CONSTRAINTS rc
          ON kcu.CONSTRAINT_SCHEMA = rc.CONSTRAINT_SCHEMA
         AND kcu.TABLE_NAME = rc.TABLE_NAME
         AND kcu.CONSTRAINT_NAME = rc.CONSTRAINT_NAME
        WHERE kcu.TABLE_SCHEMA = DATABASE() AND kcu.REFERENCED_TABLE_NAME IS NOT NULL
        ORDER BY kcu.TABLE_NAME ASC, kcu.CONSTRAINT_NAME ASC, kcu.ORDINAL_POSITION ASC
        """,
        tag="Q3: 读取 46 条外键拓扑与级联策略 (KEY_COLUMN_USAGE ⋈ REFERENTIAL_CONSTRAINTS)",
    )

    stat_rows = query_all(
        """
        SELECT
            TABLE_NAME AS table_name, INDEX_NAME AS index_name, NON_UNIQUE AS non_unique,
            INDEX_TYPE AS index_type, SEQ_IN_INDEX AS seq_in_index, COLUMN_NAME AS column_name,
            COLLATION AS collation, CARDINALITY AS cardinality, NULLABLE AS nullable,
            INDEX_COMMENT AS index_comment
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE() AND INDEX_NAME LIKE %s
        ORDER BY TABLE_NAME ASC, INDEX_NAME ASC, SEQ_IN_INDEX ASC
        """,
        ("idx_%",),
        tag="Q4: 读取 12 个复合索引与 DESC 排序方向 (information_schema.STATISTICS)",
    )

    view_rows = query_all(
        """
        SELECT
            TABLE_NAME AS view_name, VIEW_DEFINITION AS view_definition,
            CHECK_OPTION AS check_option, IS_UPDATABLE AS is_updatable,
            SECURITY_TYPE AS security_type
        FROM information_schema.VIEWS
        WHERE TABLE_SCHEMA = DATABASE()
        ORDER BY TABLE_NAME ASC
        """,
        tag="Q5: 读取 5 个业务视图定义 (information_schema.VIEWS)",
    )

    trigger_rows = query_all(
        """
        SELECT
            TRIGGER_NAME AS trigger_name, EVENT_MANIPULATION AS event_manipulation,
            EVENT_OBJECT_TABLE AS event_object_table, ACTION_TIMING AS action_timing,
            ACTION_ORDER AS action_order, ACTION_STATEMENT AS action_statement
        FROM information_schema.TRIGGERS
        WHERE TRIGGER_SCHEMA = DATABASE()
        ORDER BY EVENT_OBJECT_TABLE ASC, ACTION_TIMING ASC, ACTION_ORDER ASC, TRIGGER_NAME ASC
        """,
        tag="Q6: 读取 15 个业务约束与审计触发器 (information_schema.TRIGGERS)",
    )

    routine_param_rows = query_all(
        """
        SELECT
            r.ROUTINE_NAME AS routine_name, r.ROUTINE_TYPE AS routine_type,
            r.DTD_IDENTIFIER AS return_type, r.IS_DETERMINISTIC AS is_deterministic,
            r.ROUTINE_DEFINITION AS routine_definition, r.SQL_DATA_ACCESS AS sql_data_access,
            r.SECURITY_TYPE AS security_type, r.ROUTINE_COMMENT AS routine_comment,
            p.ORDINAL_POSITION AS ordinal_position, p.PARAMETER_MODE AS parameter_mode,
            p.PARAMETER_NAME AS parameter_name, p.DTD_IDENTIFIER AS param_type
        FROM information_schema.ROUTINES r
        LEFT JOIN information_schema.PARAMETERS p
          ON p.SPECIFIC_SCHEMA = r.ROUTINE_SCHEMA
         AND p.SPECIFIC_NAME = r.ROUTINE_NAME
         AND p.ROUTINE_TYPE = r.ROUTINE_TYPE
         AND p.ORDINAL_POSITION > 0
        WHERE r.ROUTINE_SCHEMA = DATABASE() AND r.ROUTINE_TYPE IN ('PROCEDURE', 'FUNCTION')
        ORDER BY FIELD(r.ROUTINE_TYPE, 'PROCEDURE', 'FUNCTION'), r.ROUTINE_NAME ASC, p.ORDINAL_POSITION ASC
        """,
        tag="Q7: 读取 5 个存储过程与 3 个存储函数及参数签名 (ROUTINES ⋈ PARAMETERS)",
    )

    check_rows = query_all(
        """
        SELECT
            tc.TABLE_NAME AS table_name, tc.CONSTRAINT_NAME AS constraint_name,
            cc.CHECK_CLAUSE AS check_clause
        FROM information_schema.TABLE_CONSTRAINTS tc
        JOIN information_schema.CHECK_CONSTRAINTS cc
          ON tc.CONSTRAINT_SCHEMA = cc.CONSTRAINT_SCHEMA
         AND tc.CONSTRAINT_NAME = cc.CONSTRAINT_NAME
        WHERE tc.TABLE_SCHEMA = DATABASE() AND tc.CONSTRAINT_TYPE = 'CHECK'
        ORDER BY tc.TABLE_NAME ASC, tc.CONSTRAINT_NAME ASC
        """,
        tag="Q8: 读取 41 条 CHECK 约束规则 (TABLE_CONSTRAINTS ⋈ CHECK_CONSTRAINTS)",
    )

    event_rows = query_all(
        """
        SELECT
            EVENT_NAME AS event_name, EVENT_TYPE AS event_type,
            INTERVAL_VALUE AS interval_value, INTERVAL_FIELD AS interval_field,
            STATUS AS status, EVENT_COMMENT AS event_comment,
            EVENT_DEFINITION AS event_definition
        FROM information_schema.EVENTS
        WHERE EVENT_SCHEMA = DATABASE()
        ORDER BY EVENT_NAME ASC
        """,
        tag="Q9: 读取 1 个定时调度事件 (information_schema.EVENTS)",
    )

    return assemble_schema_topology(
        table_rows=table_rows,
        base_table_names=base_table_names,
        exact_row_map=exact_row_map,
        column_rows=column_rows,
        fk_rows=fk_rows,
        stat_rows=stat_rows,
        view_rows=view_rows,
        trigger_rows=trigger_rows,
        routine_param_rows=routine_param_rows,
        check_rows=check_rows,
        event_rows=event_rows,
    )


@router.post("/explain-preset", summary="执行白名单预设的 EXPLAIN FORMAT=JSON 并返回结构化计划与实测耗时")
def run_explain_preset(
    payload: ExplainPresetRequest,
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    """按白名单 preset_id 执行只读 EXPLAIN FORMAT=JSON 解析与实测查询。"""
    preset_id = payload.preset_id.strip()
    preset = _require_preset(preset_id, EXPLAIN_PRESET_MAP, f"不支持的 EXPLAIN 预设 ID: {preset_id}")

    sql: str = preset["sql"]
    params: Tuple[Any, ...] = preset["params"]

    t0 = time.perf_counter()
    explain_row = query_one(f"EXPLAIN FORMAT=JSON {sql}", params, tag=f"EXPLAIN FORMAT=JSON [{preset_id}]")
    explain_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    raw_explain_val = _require_explain_value(explain_row, "MySQL 未返回有效的 EXPLAIN FORMAT=JSON 执行计划")
    parsed_explain = parse_json_maybe(raw_explain_val, fallback_raw=False, default={})
    raw_explain: Dict[str, Any] = dict(parsed_explain) if isinstance(parsed_explain, dict) else {}

    t1 = time.perf_counter()
    rows = query_all(sql, params, tag=f"执行白名单只读查询测速 [{preset_id}]")
    execution_ms = round((time.perf_counter() - t1) * 1000.0, 3)

    metrics, plan_nodes, window_specs = parse_explain_json(raw_explain, preset)
    metrics.update({"explain_ms": explain_ms, "execution_ms": execution_ms, "actual_rows_returned": len(rows)})

    return {
        "preset_id": preset["preset_id"],
        "title": preset["title"],
        "category": preset["category"],
        "target_object": preset["target_object"],
        "description": preset["description"],
        "sql_preview": preset["sql_preview"],
        "metrics": metrics,
        "plan_nodes": plan_nodes,
        "window_specs": window_specs,
        "sample_rows": rows[:10],
        "raw_explain": raw_explain,
    }


def _search_students(
    class_id: int,
    like_param: str,
    limit: int,
    viewer_role: str,
    viewer_sid: Optional[Any],
) -> List[Dict[str, Any]]:
    if viewer_role in {"COMMITTEE", "TEACHER"}:
        owner_clause, owner_params, tag = "", (), "GLOBAL_SEARCH_STUDENTS"
    elif viewer_role == "STUDENT" and viewer_sid is not None:
        owner_clause, owner_params, tag = "AND s.student_id = %s", (int(viewer_sid),), "GLOBAL_SEARCH_STUDENTS_SELF_ONLY"
    else:
        return []

    rows = query_all(
        f"""
        SELECT
            s.student_id, s.student_no, s.real_name, s.dorm_room,
            s.political_status, s.activity_points, cm.position_name
        FROM student s
        LEFT JOIN committee_member cm ON cm.student_id = s.student_id AND cm.is_active = 1
        WHERE s.class_id = %s {owner_clause}
          AND (s.real_name LIKE %s OR s.student_no LIKE %s OR s.dorm_room LIKE %s)
        ORDER BY s.activity_points DESC, s.student_no ASC
        LIMIT %s
        """,
        (class_id, *owner_params, like_param, like_param, like_param, limit),
        tag=tag,
    )
    items: List[Dict[str, Any]] = []
    for r in rows:
        pos = r.get("position_name")
        pts = to_int(r.get("activity_points"))
        items.append(
            {
                "id": f"student-{r['student_id']}",
                "title": str(r["real_name"]),
                "subtitle": f"学号 {r['student_no']} · {r.get('dorm_room') or '未登记宿舍'}",
                "meta": f"{pos} · 积分 {pts}" if pos else f"积分 {pts} · {r.get('political_status') or '在籍学生'}",
                "target_view": "dashboard",
                "student_id": int(r["student_id"]),
            }
        )
    return items


def _search_finance(
    class_id: int,
    like_param: str,
    limit: int,
    viewer_role: str,
    viewer_sid: Optional[Any],
) -> List[Dict[str, Any]]:
    is_manager = viewer_role in {"COMMITTEE", "TEACHER"}
    if not is_manager and not (viewer_role == "STUDENT" and viewer_sid is not None):
        return []

    budget_rows = (
        query_all(
            """
            SELECT
                b.budget_id, b.budget_title, b.budget_category,
                b.planned_amount, b.used_amount, b.approval_status
            FROM fund_budget b
            JOIN class_fund_account a ON a.account_id = b.account_id
            WHERE a.class_id = %s
              AND (b.budget_title LIKE %s OR b.budget_category LIKE %s OR b.budget_desc LIKE %s)
            ORDER BY b.budget_id DESC
            LIMIT %s
            """,
            (class_id, like_param, like_param, like_param, limit),
            tag="GLOBAL_SEARCH_FUND_BUDGETS",
        )
        if is_manager
        else []
    )

    if is_manager:
        claim_rows = query_all(
            """
            SELECT /*+ JOIN_ORDER(a, b, c) */
                c.claim_id, c.claim_no, c.claim_title, c.vendor_name,
                c.claim_amount, c.audit_status
            FROM class_fund_account a
            JOIN fund_budget b ON b.account_id = a.account_id
            JOIN expense_claim c ON c.budget_id = b.budget_id
            WHERE a.class_id = %s
              AND (c.claim_no LIKE %s OR c.claim_title LIKE %s OR c.vendor_name LIKE %s OR c.claim_reason LIKE %s)
            ORDER BY c.claim_id DESC
            LIMIT %s
            """,
            (class_id, like_param, like_param, like_param, like_param, limit),
            tag="GLOBAL_SEARCH_EXPENSE_CLAIMS",
        )
    else:
        claim_rows = query_all(
            """
            SELECT
                c.claim_id, c.claim_no, c.claim_title, c.vendor_name,
                c.claim_amount, c.audit_status
            FROM expense_claim c
            JOIN fund_budget b ON b.budget_id = c.budget_id
            JOIN class_fund_account a ON a.account_id = b.account_id
            WHERE a.class_id = %s AND c.applicant_id = %s
              AND (c.claim_no LIKE %s OR c.claim_title LIKE %s OR c.vendor_name LIKE %s OR c.claim_reason LIKE %s)
            ORDER BY c.claim_id DESC
            LIMIT %s
            """,
            (class_id, int(viewer_sid), like_param, like_param, like_param, like_param, limit),
            tag="GLOBAL_SEARCH_EXPENSE_CLAIMS_SELF_ONLY",
        )

    budget_items = [
        {
            "id": f"budget-{r['budget_id']}",
            "title": f"[预算] {r['budget_title']}",
            "subtitle": f"{r['budget_category']} · 核定 ¥{to_float(r.get('planned_amount')):.2f} / 已用 ¥{to_float(r.get('used_amount')):.2f}",
            "meta": AUDIT_STATUS_ZH.get(str(r.get("approval_status") or ""), str(r.get("approval_status") or "")),
            "target_view": "finance",
        }
        for r in budget_rows
    ]
    claim_items = [
        {
            "id": f"claim-{r['claim_id']}",
            "title": f"[报销] {r['claim_title']}",
            "subtitle": f"{r['claim_no']} · {r['vendor_name']}",
            "meta": f"¥{to_float(r.get('claim_amount')):.2f} · {AUDIT_STATUS_ZH.get(str(r.get('audit_status') or ''), str(r.get('audit_status') or ''))}",
            "target_view": "finance",
        }
        for r in claim_rows
    ]

    merged: List[Dict[str, Any]] = []
    for idx in range(max(len(budget_items), len(claim_items))):
        if idx < len(claim_items) and len(merged) < limit:
            merged.append(claim_items[idx])
        if idx < len(budget_items) and len(merged) < limit:
            merged.append(budget_items[idx])
    return merged


def _search_leaves(
    class_id: int,
    like_param: str,
    limit: int,
    viewer_role: str,
    viewer_sid: Optional[Any],
) -> List[Dict[str, Any]]:
    if viewer_role == "TEACHER":
        owner_clause, owner_params, tag = "", (), "GLOBAL_SEARCH_LEAVES_MASKED"
    elif viewer_role in {"STUDENT", "COMMITTEE"} and viewer_sid is not None:
        owner_clause, owner_params, tag = "AND s.student_id = %s", (int(viewer_sid),), "GLOBAL_SEARCH_LEAVES_SELF_ONLY"
    else:
        return []

    rows = query_all(
        f"""
        SELECT /*+ JOIN_ORDER(s, lr) */
            lr.leave_id, lr.leave_no, lr.leave_type, lr.destination,
            lr.reason, lr.approval_status, s.real_name
        FROM student s
        JOIN leave_request lr ON lr.student_id = s.student_id
        WHERE s.class_id = %s {owner_clause}
          AND (lr.leave_no LIKE %s OR lr.reason LIKE %s OR lr.destination LIKE %s)
        ORDER BY lr.created_at DESC, lr.leave_id DESC
        LIMIT %s
        """,
        (class_id, *owner_params, like_param, like_param, like_param, limit),
        tag=tag,
    )
    items: List[Dict[str, Any]] = []
    for r in rows:
        ltype_zh = LEAVE_TYPE_ZH.get(str(r.get("leave_type") or ""), str(r.get("leave_type") or "请假"))
        lst_zh = AUDIT_STATUS_ZH.get(str(r.get("approval_status") or ""), str(r.get("approval_status") or ""))
        dest = truncate_clean(r.get("destination"), 20, mask_phone=True)
        reason_brief = truncate_clean(r.get("reason"), 32, mask_phone=True)
        items.append(
            {
                "id": f"leave-{r['leave_id']}",
                "title": f"{r['leave_no']} · {ltype_zh}",
                "subtitle": f"事由摘要：{reason_brief}" + (f" · 目的地：{dest}" if dest else ""),
                "meta": f"{lst_zh} · 申请人 {mask_real_name(r.get('real_name'))}",
                "target_view": "leaves",
            }
        )
    return items


@router.get("/search", summary="跨 7 表（6 大业务域）实时全局参数化检索")
def global_cross_table_search(
    q: str = Query(..., min_length=1, max_length=60, description="全局检索关键词"),
    limit: int = Query(5, ge=1, le=12, description="每个业务域最多返回条数"),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """跨 7 张业务表执行 RBAC 分级隔离的参数化全局检索。"""
    keyword = q.strip()
    if not keyword:
        return {"query": "", "total_hits": 0, "groups": []}

    class_id = resolve_user_class_id(current_user)
    viewer_role = str(current_user.get("role") or "").upper()
    viewer_sid = current_user.get("student_id")
    like_param = escape_like_pattern(keyword)

    activity_rows = query_all(
        """
        SELECT
            a.activity_id, a.title, a.subtitle, a.location, a.activity_status,
            a.current_participants, a.max_participants, a.reward_points
        FROM activity a
        WHERE a.class_id = %s
          AND (a.title LIKE %s OR a.subtitle LIKE %s OR a.location LIKE %s)
        ORDER BY a.start_time DESC, a.activity_id DESC
        LIMIT %s
        """,
        (class_id, like_param, like_param, like_param, limit),
        tag="GLOBAL_SEARCH_ACTIVITIES",
    )
    activity_items = [
        {
            "id": f"activity-{r['activity_id']}",
            "title": str(r["title"]),
            "subtitle": truncate_clean(" · ".join(str(p) for p in (r.get("location"), r.get("subtitle")) if p), 68),
            "meta": (
                f"{ACTIVITY_STATUS_ZH.get(str(r.get('activity_status') or ''), str(r.get('activity_status') or ''))}"
                f" · {to_int(r.get('current_participants'))}/{to_int(r.get('max_participants'))}人"
                f" · +{to_int(r.get('reward_points'))}分"
            ),
            "target_view": "activities",
            "activity_id": int(r["activity_id"]),
        }
        for r in activity_rows
    ]

    notice_rows = query_all(
        """
        SELECT notice_id, title, content, notice_level, category_tag
        FROM notice
        WHERE class_id = %s
          AND (title LIKE %s OR content LIKE %s OR category_tag LIKE %s)
        ORDER BY is_pinned DESC, published_at DESC, notice_id DESC
        LIMIT %s
        """,
        (class_id, like_param, like_param, like_param, limit),
        tag="GLOBAL_SEARCH_NOTICES",
    )
    notice_items = [
        {
            "id": f"notice-{r['notice_id']}",
            "title": str(r["title"]),
            "subtitle": truncate_clean(r.get("content"), 64, mask_phone=True),
            "meta": f"{NOTICE_LEVEL_ZH.get(str(r.get('notice_level') or ''), str(r.get('notice_level') or ''))} · {r.get('category_tag') or '班级通知'}",
            "target_view": "notices",
        }
        for r in notice_rows
    ]

    announcement_rows = query_all(
        """
        SELECT announcement_id, title, announcement_type, summary_excerpt, content, view_count
        FROM class_announcement
        WHERE class_id = %s
          AND (title LIKE %s OR summary_excerpt LIKE %s OR content LIKE %s)
        ORDER BY is_featured DESC, published_at DESC, announcement_id DESC
        LIMIT %s
        """,
        (class_id, like_param, like_param, like_param, limit),
        tag="GLOBAL_SEARCH_ANNOUNCEMENTS",
    )
    announcement_items = [
        {
            "id": f"announcement-{r['announcement_id']}",
            "title": str(r["title"]),
            "subtitle": truncate_clean(r.get("summary_excerpt") or r.get("content"), 68, mask_phone=True),
            "meta": f"{ANNOUNCEMENT_TYPE_ZH.get(str(r.get('announcement_type') or ''), str(r.get('announcement_type') or ''))} · 浏览 {to_int(r.get('view_count'))}",
            "target_view": "announcements",
        }
        for r in announcement_rows
    ]

    raw_groups = [
        {"key": "students", "label": "同窗名录", "items": _search_students(class_id, like_param, limit, viewer_role, viewer_sid)},
        {"key": "activities", "label": "班团活动", "items": activity_items},
        {"key": "finance", "label": "阳光班费与报销", "items": _search_finance(class_id, like_param, limit, viewer_role, viewer_sid)},
        {"key": "notices", "label": "通知督办", "items": notice_items},
        {"key": "announcements", "label": "班级公示", "items": announcement_items},
        {"key": "leaves", "label": "请假记录（脱敏）", "items": _search_leaves(class_id, like_param, limit, viewer_role, viewer_sid)},
    ]
    groups = [g for g in raw_groups if g["items"]]
    return {
        "query": keyword,
        "total_hits": sum(len(g["items"]) for g in groups),
        "groups": groups,
    }


@router.get("/cdc-audit", summary="JSON CDC 哈希链实时全量验真")
def verify_cdc_audit_chain(
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    """核验 sys_audit_change_log 全量 SHA-256 链式哈希完整性。"""
    return get_cdc_audit_report()


@router.post("/cdc-tamper-demo", summary="无损沙盒模拟恶意 DBA 暗改历史账目并瞬间揪出破损节点")
def run_cdc_tamper_demo(
    payload: Optional[CdcTamperDemoRequest] = Body(default=None),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    """零污染内存沙盒模拟历史审计记录篡改并执行哈希链验真。"""
    req = payload or CdcTamperDemoRequest()
    return execute_cdc_tamper_demo(audit_id=req.audit_id, delta_amount=req.delta_amount)


def _run_arena_side(
    *,
    mode: str,
    slot_id: int,
    threads: int,
    quota: int,
    window_seconds: float = 0.012,
) -> Dict[str, Any]:
    use_lock = mode == "BLUE"
    barrier = threading.Barrier(threads, timeout=15.0)

    def _worker(thread_id: int) -> Dict[str, Any]:
        conn = open_db_connection(autocommit=not use_lock)
        seen_remaining: Optional[int] = None
        status_label = "ERROR"
        err_msg: Optional[str] = None
        t0 = 0.0
        try:
            barrier.wait()
            t0 = time.perf_counter()
            with conn.cursor() as cur:
                if use_lock:
                    cur.execute("START TRANSACTION")
                lock_suffix = " FOR UPDATE" if use_lock else ""
                cur.execute(
                    f"SELECT remaining FROM `{_ARENA_SLOT_TABLE}` WHERE slot_id = %s{lock_suffix}",
                    (slot_id,),
                )
                row = cur.fetchone()
                seen_remaining = int(row["remaining"]) if row else 0
                if seen_remaining > 0:
                    time.sleep(window_seconds)
                    cur.execute(
                        f"UPDATE `{_ARENA_SLOT_TABLE}` "
                        f"SET remaining = remaining - 1, winners_count = winners_count + 1 "
                        f"WHERE slot_id = %s",
                        (slot_id,),
                    )
                    cur.execute(
                        f"INSERT INTO `{_ARENA_LOG_TABLE}` "
                        f"(arena_mode, thread_id, remaining_before, remaining_after) "
                        f"VALUES (%s, %s, %s, %s)",
                        (mode, thread_id, seen_remaining, seen_remaining - 1),
                    )
                    if use_lock:
                        conn.commit()
                    status_label = "WIN"
                else:
                    if use_lock:
                        conn.rollback()
                    status_label = "BLOCKED" if use_lock else "REJECTED"
        except Exception as exc:
            err_msg = str(exc)
            if use_lock and getattr(conn, "open", False):
                with contextlib.suppress(Exception):
                    conn.rollback()
        finally:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2) if t0 > 0 else 0.0
            with contextlib.suppress(Exception):
                conn.close()

        return {
            "thread_id": thread_id,
            "status": status_label,
            "latency_ms": elapsed_ms,
            "seen_remaining": seen_remaining,
            "error": err_msg,
        }

    t_side_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=threads) as executor:
        futures = [executor.submit(_worker, tid) for tid in range(1, threads + 1)]
        thread_results = [fut.result() for fut in as_completed(futures)]
    total_ms = round((time.perf_counter() - t_side_start) * 1000.0, 2)
    thread_results.sort(key=lambda r: r["thread_id"])

    verify_conn = open_db_connection(autocommit=True)
    try:
        with verify_conn.cursor() as cur:
            cur.execute(f"SELECT remaining, winners_count FROM `{_ARENA_SLOT_TABLE}` WHERE slot_id = %s", (slot_id,))
            slot_row = cur.fetchone() or {"remaining": 0, "winners_count": 0}
            cur.execute(f"SELECT COUNT(*) AS cnt FROM `{_ARENA_LOG_TABLE}` WHERE arena_mode = %s", (mode,))
            log_row = cur.fetchone() or {"cnt": 0}
    finally:
        with contextlib.suppress(Exception):
            verify_conn.close()

    winners = sum(1 for r in thread_results if r["status"] == "WIN")
    blocked_or_rejected = sum(1 for r in thread_results if r["status"] in ("BLOCKED", "REJECTED"))
    oversell_count = max(0, winners - quota)
    final_remaining = int(slot_row["remaining"])
    avg_latency_ms = round(sum(float(r["latency_ms"]) for r in thread_results) / max(len(thread_results), 1), 2)

    return {
        "mode": mode,
        "name": (
            "红方 · 无锁 Read-Then-Write（对照组）"
            if mode == "RED"
            else "蓝方 · START TRANSACTION + FOR UPDATE 悲观行锁（实验组）"
        ),
        "strategy": (
            "AUTOCOMMIT + 无锁 SELECT 判余位 + 12ms 业务窗口 + 并发 UPDATE 扣减"
            if mode == "RED"
            else "START TRANSACTION + SELECT ... FOR UPDATE 行级排他锁 + 原子扣减 COMMIT"
        ),
        "threads": threads,
        "quota": quota,
        "winners": winners,
        "blocked": blocked_or_rejected,
        "rejected": blocked_or_rejected,
        "oversell_count": oversell_count,
        "final_remaining": final_remaining,
        "log_rows_inserted": int(log_row["cnt"]),
        "is_oversold": oversell_count > 0 or final_remaining < 0,
        "total_ms": total_ms,
        "avg_latency_ms": avg_latency_ms,
        "thread_results": thread_results,
    }


@router.post("/concurrency-arena", summary="真实多线程 MySQL 并发抢座「红蓝对抗」实验室")
def run_concurrency_arena(
    payload: Optional[ConcurrencyArenaRequest] = Body(default=None),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    """在独立临时 InnoDB 沙盒表上并发对比无锁超卖与 FOR UPDATE 悲观行锁，结束后彻底清理。"""
    req = payload or ConcurrencyArenaRequest()
    threads, quota = req.threads, req.quota

    with _ARENA_LOCK:
        admin_conn = open_db_connection(autocommit=True)
        cleanup_verified = False
        try:
            with admin_conn.cursor() as cur:
                cur.execute(f"DROP TABLE IF EXISTS `{_ARENA_LOG_TABLE}`")
                cur.execute(f"DROP TABLE IF EXISTS `{_ARENA_SLOT_TABLE}`")
                cur.execute(
                    f"""
                    CREATE TABLE `{_ARENA_SLOT_TABLE}` (
                        slot_id INT NOT NULL PRIMARY KEY,
                        arena_mode VARCHAR(16) NOT NULL,
                        quota INT NOT NULL,
                        remaining INT NOT NULL,
                        winners_count INT NOT NULL DEFAULT 0
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    """
                )
                cur.execute(
                    f"""
                    CREATE TABLE `{_ARENA_LOG_TABLE}` (
                        log_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                        arena_mode VARCHAR(16) NOT NULL,
                        thread_id INT NOT NULL,
                        remaining_before INT NOT NULL,
                        remaining_after INT NOT NULL,
                        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                    """
                )
                cur.execute(
                    f"""
                    INSERT INTO `{_ARENA_SLOT_TABLE}` (slot_id, arena_mode, quota, remaining, winners_count)
                    VALUES (1, 'RED', %s, %s, 0), (2, 'BLUE', %s, %s, 0)
                    """,
                    (quota, quota, quota, quota),
                )

            red_report = _run_arena_side(mode="RED", slot_id=1, threads=threads, quota=quota)
            blue_report = _run_arena_side(mode="BLUE", slot_id=2, threads=threads, quota=quota)
        finally:
            try:
                with admin_conn.cursor() as cur:
                    cur.execute(f"DROP TABLE IF EXISTS `{_ARENA_LOG_TABLE}`")
                    cur.execute(f"DROP TABLE IF EXISTS `{_ARENA_SLOT_TABLE}`")
                    cur.execute("SHOW TABLES LIKE '_tmp_arena%'")
                    cleanup_verified = len(cur.fetchall()) == 0
            except Exception:
                cleanup_verified = False
            finally:
                with contextlib.suppress(Exception):
                    admin_conn.close()

    record_sql_trace(
        sql=(
            f"/* {threads} 线程 Barrier 并发红蓝对抗 (quota={quota}) */ "
            f"RED: SELECT remaining -> UPDATE remaining=remaining-1 (oversell={red_report['oversell_count']}); "
            f"BLUE: START TRANSACTION -> SELECT remaining FOR UPDATE -> COMMIT (oversell={blue_report['oversell_count']}); "
            f"DROP TABLE IF EXISTS {_ARENA_SLOT_TABLE}"
        ),
        duration_ms=round(red_report["total_ms"] + blue_report["total_ms"], 2),
        status="OK",
        row_count=threads * 2,
        tag=f"并发抢座红蓝对抗 ({threads} 真实连接 · 名额 {quota})",
    )

    conclusion = (
        f"在 {threads} 条真实 PyMySQL 并发连接同瞬抢占 {quota} 个名额的极限压测中："
        f"红方无锁方案发生严重 TOCTOU 竞态超卖，共 {red_report['winners']} 人抢票成功"
        f"（超卖 {red_report['oversell_count']} 人，余额被击穿至 {red_report['final_remaining']}）；"
        f"蓝方采用与存储过程 sp_register_activity_safe 同源的 START TRANSACTION + SELECT ... FOR UPDATE 悲观行锁，"
        f"严格放行 {blue_report['winners']} 人、精准阻断 {blue_report['blocked']} 人，"
        f"超卖数严格为 {blue_report['oversell_count']}、最终余位为 {blue_report['final_remaining']}。"
    )

    return {
        "threads": threads,
        "quota": quota,
        "sandbox_table": _ARENA_SLOT_TABLE,
        "cleanup_verified": cleanup_verified,
        "red_team": red_report,
        "blue_team": blue_report,
        "conclusion": conclusion,
    }


@router.post("/explain-ab", summary="MySQL 8.0 EXPLAIN ANALYZE + IGNORE INDEX 真实耗时 A/B 对比")
def run_explain_ab_benchmark(
    payload: Optional[ExplainABRequest] = Body(default=None),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    """对比白名单复合索引预设在 IGNORE INDEX 与命中索引下的 EXPLAIN ANALYZE 实测指标。"""
    req = payload or ExplainABRequest()
    preset_id = req.preset_id.strip()
    ab_spec = _require_preset(
        preset_id,
        EXPLAIN_AB_SPECS,
        f"preset_id='{preset_id}' 不支持 IGNORE INDEX A/B 对比（仅支持复合索引预设）",
    )
    preset = _require_preset(
        preset_id,
        EXPLAIN_PRESET_MAP,
        f"preset_id='{preset_id}' 不支持 IGNORE INDEX A/B 对比（仅支持复合索引预设）",
    )

    opt_sql: str = preset["sql"]
    base_sql: str = ab_spec["baseline_sql"]
    params: Tuple[Any, ...] = preset["params"]

    warmup_explain_analyze(base_sql, params)
    warmup_explain_analyze(opt_sql, params)

    base_row = query_one(
        f"EXPLAIN ANALYZE {base_sql}",
        params,
        tag=f"EXPLAIN ANALYZE A组基线 IGNORE INDEX [{preset_id}]",
    )
    opt_row = query_one(
        f"EXPLAIN ANALYZE {opt_sql}",
        params,
        tag=f"EXPLAIN ANALYZE B组优化 命中索引 [{preset_id}]",
    )

    base_tree = _require_explain_value(base_row, "MySQL 8.0 未返回有效的 EXPLAIN ANALYZE 执行树")
    opt_tree = _require_explain_value(opt_row, "MySQL 8.0 未返回有效的 EXPLAIN ANALYZE 执行树")

    baseline = parse_explain_analyze(str(base_tree))
    optimized = parse_explain_analyze(str(opt_tree))

    base_ms = to_float(baseline.get("actual_time_ms"))
    opt_ms = to_float(optimized.get("actual_time_ms"))
    speedup_ratio = round(base_ms / max(opt_ms, 0.0001), 2) if base_ms > 0 else 1.0

    base_scanned = to_int(baseline.get("rows_scanned"))
    opt_scanned = to_int(optimized.get("rows_scanned"))
    rows_reduction_pct = (
        round(max(0.0, (base_scanned - opt_scanned) / base_scanned) * 100.0, 1)
        if base_scanned > 0
        else 0.0
    )

    return {
        "preset_id": preset_id,
        "title": preset["title"],
        "target_table": preset["target_table"],
        "target_index": ab_spec["target_index"],
        "ignored_indexes": list(ab_spec["ignore_indexes"]),
        "allowed_presets": list(EXPLAIN_AB_SPECS.keys()),
        "baseline": {
            "label": ab_spec.get("baseline_label", "A 组 · 基线态（IGNORE INDEX 禁用复合索引）"),
            "sql_preview": ab_spec["baseline_sql_preview"],
            **baseline,
        },
        "optimized": {
            "label": ab_spec.get("optimized_label", f"B 组 · 优化态（命中 {ab_spec['target_index']}）"),
            "sql_preview": f"EXPLAIN ANALYZE\n{preset['sql_preview']}",
            **optimized,
        },
        "comparison": {
            "baseline_actual_ms": base_ms,
            "optimized_actual_ms": opt_ms,
            "speedup_ratio": speedup_ratio,
            "baseline_rows_scanned": base_scanned,
            "optimized_rows_scanned": opt_scanned,
            "rows_reduction_pct": rows_reduction_pct,
            "eliminated_table_scan": bool(baseline["has_table_scan"] and not optimized["has_table_scan"]),
            "eliminated_filesort": bool(baseline["has_filesort"] and not optimized["has_filesort"]),
            "enabled_covering_index": bool(optimized["has_covering_index"] and not baseline["has_covering_index"]),
        },
        "speedup_ratio": speedup_ratio,
    }


@router.get("/rbac-grants", summary="实时 SHOW GRANTS 数据库层三角色原生 RBAC 权限矩阵")
def get_rbac_grants_matrix(
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    """解析 MySQL 原生三角色 SHOW GRANTS 权限矩阵。"""
    return get_rbac_grants_report()
