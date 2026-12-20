"""班级活动管理、防超卖抢报、口令签到、考勤结算与复盘归档路由。"""

from __future__ import annotations

import hmac
import random
import threading
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from backend.auth import (
    get_current_user,
    require_committee,
    require_roles,
    require_student_or_committee,
)
from backend.db import call_proc, execute_write, query_all, query_one, transaction
from backend.services.finance_summary import fetch_management_budgets
from backend.utils import (
    ensure_same_class,
    escape_like_pattern,
    first_non_empty,
    normalize_datetime_str,
    normalize_filter,
    require_actor_id,
    resolve_user_class_id,
    to_float,
    to_int,
)

router = APIRouter(prefix="/api/activities", tags=["Activities & Checkin"])

_CROSS_CLASS_FORBIDDEN_MSG = "无权操作其他年级的班级活动"
_STUDENT_ID_REQUIRED_MSG = "当前账号未绑定学生身份，无法执行该操作"
_COMMITTEE_ID_REQUIRED_MSG = "当前账号未绑定在任班委身份，无法执行该操作"

_ACTIVITY_TABLE_COLUMNS = (
    "activity_id, class_id, category_id, publisher_id, budget_id, "
    "title, subtitle, location, start_time, end_time, reg_deadline, "
    "max_participants, current_participants, reward_points, is_mandatory, "
    "activity_status, cover_tag, description, created_at"
)

_ACTIVITY_OVERVIEW_COLUMNS = (
    "activity_id, class_id, class_code, class_name, title, subtitle, cover_tag, description, "
    "category_id, category_name, category_code, badge_color, "
    "publisher_committee_id, publisher_student_id, publisher_name, publisher_position, "
    "budget_id, budget_title, location, start_time, end_time, reg_deadline, "
    "max_participants, current_participants, remaining_slots, fill_rate_pct, "
    "reward_points, is_mandatory, activity_status, has_summary, satisfaction_score, created_at"
)

_SESSION_TABLE_COLUMNS = (
    "session_id, activity_id, creator_id, session_title, checkin_code, "
    "valid_from, valid_until, checkin_method, session_status, created_at"
)

_SUMMARY_SELECT_BASE = """
    SELECT
        asum.summary_id, asum.activity_id, asum.author_id,
        asum.actual_participants, asum.attendance_rate, asum.actual_expense,
        asum.satisfaction_score, asum.highlights, asum.summary_content,
        asum.attachment_name, asum.published_at,
        stu.real_name AS author_name,
        cm.position_name AS author_position
    FROM activity_summary asum
    JOIN committee_member cm ON cm.committee_id = asum.author_id
    JOIN student stu ON stu.student_id = cm.student_id
""".strip()

_APPROVED_BUDGET_KEYS: Tuple[str, ...] = (
    "budget_id",
    "budget_title",
    "budget_category",
    "planned_amount",
    "used_amount",
    "remaining_budget",
    "fn_remaining_quota",
)


class CreateActivityRequest(BaseModel):
    category_id: int = Field(default=1, ge=1, description="活动分类 ID")
    budget_id: Optional[Union[int, str]] = Field(default=None, description="可选关联专项预算 ID")
    title: str = Field(..., min_length=2, max_length=120, description="活动主标题")
    subtitle: Optional[str] = Field(default=None, max_length=200, description="活动副标题")
    location: str = Field(..., min_length=2, max_length=150, description="举办地点")
    start_time: str = Field(..., description="开始时间")
    end_time: str = Field(..., description="结束时间")
    reg_deadline: Optional[str] = Field(default=None, description="报名截止时间（默认同开始时间）")
    max_participants: int = Field(default=32, ge=1, le=500, description="最大报名名额")
    reward_points: Optional[int] = Field(default=None, ge=0, le=50, description="奖励积分")
    is_mandatory: Union[int, bool] = Field(default=0, description="是否必修：1必修/0选修")
    cover_tag: Optional[str] = Field(default=None, max_length=40, description="卡片角标")
    description: Optional[str] = Field(default=None, description="策划方案与议程")


class UpdateActivityRequest(BaseModel):
    category_id: Optional[int] = Field(default=None, ge=1, description="活动分类 ID")
    budget_id: Optional[Union[int, str]] = Field(default=None, description="关联专项预算 ID（空值解除）")
    title: Optional[str] = Field(default=None, max_length=120, description="活动主标题")
    subtitle: Optional[str] = Field(default=None, max_length=200, description="活动副标题")
    location: Optional[str] = Field(default=None, max_length=150, description="举办地点")
    start_time: Optional[str] = Field(default=None, description="开始时间")
    end_time: Optional[str] = Field(default=None, description="结束时间")
    reg_deadline: Optional[str] = Field(default=None, description="报名截止时间")
    max_participants: Optional[int] = Field(default=None, le=500, description="最大报名名额")
    reward_points: Optional[int] = Field(default=None, ge=0, le=50, description="奖励积分")
    is_mandatory: Optional[Union[int, bool]] = Field(default=None, description="是否必修")
    cover_tag: Optional[str] = Field(default=None, max_length=40, description="卡片角标")
    description: Optional[str] = Field(default=None, description="策划方案与议程")


class UpdateActivityStatusRequest(BaseModel):
    activity_status: Optional[str] = Field(default=None, description="目标状态：ENDED / CANCELLED")
    status: Optional[str] = Field(default=None, description="兼容字段：ENDED / CANCELLED")
    target_status: Optional[str] = Field(default=None, description="兼容字段：ENDED / CANCELLED")
    remark: Optional[str] = Field(default=None, max_length=200, description="状态变更说明")


class RegisterActivityRequest(BaseModel):
    remark: Optional[str] = Field(default="", max_length=200, description="报名附言")
    apply_remark: Optional[str] = Field(default=None, max_length=200, description="兼容字段：报名附言")


class CreateCheckinSessionRequest(BaseModel):
    session_title: Optional[str] = Field(default=None, max_length=100, description="签到场次标题")
    checkin_code: Optional[str] = Field(default=None, description="自定义 6 位口令码（留空自动生成）")
    duration_minutes: int = Field(default=45, ge=1, le=10080, description="有效时长（分钟）")
    checkin_method: Optional[str] = Field(default="CODE", description="核验方式：CODE / QR / MANUAL")


class StudentCheckinRequest(BaseModel):
    checkin_code: Optional[str] = Field(default=None, description="6 位现场签到口令码")
    code: Optional[str] = Field(default=None, description="兼容字段：6 位口令码")


class SaveActivitySummaryRequest(BaseModel):
    actual_participants: Optional[int] = Field(default=None, ge=0, description="实际到场人数")
    attendance_rate: Optional[float] = Field(default=None, ge=0.0, le=100.0, description="实际出勤率（%）")
    actual_expense: float = Field(default=0.0, ge=0.0, description="实际决算支出（元）")
    satisfaction_score: float = Field(default=4.9, ge=0.0, le=5.0, description="满意度均分（5.0制）")
    highlights: str = Field(..., min_length=2, max_length=255, description="核心亮点摘要")
    summary_content: str = Field(..., min_length=2, description="复盘纪要正文")
    attachment_name: Optional[str] = Field(default=None, max_length=150, description="归档附件名")


_AUTO_CLOSE_TTL_SECONDS = 60.0
_auto_close_lock = threading.Lock()
_auto_close_last_run_at: Optional[float] = None


def _auto_close_expired_activities_safely(*, force: bool = False) -> bool:
    """进程内 60 秒单调时钟 TTL 节流，避免高频只读列表请求每次触发写事务争抢行锁。"""
    global _auto_close_last_run_at
    now = time.monotonic()
    with _auto_close_lock:
        prev_run_at = _auto_close_last_run_at
        if (
            not force
            and prev_run_at is not None
            and (now - prev_run_at) < _AUTO_CLOSE_TTL_SECONDS
        ):
            return False
        _auto_close_last_run_at = now

    try:
        call_proc(
            "sp_auto_close_expired_activities",
            (),
            out_count=2,
            tag="惰性巡检归档已过期活动（60s 节流）",
        )
        return True
    except Exception:
        with _auto_close_lock:
            if _auto_close_last_run_at == now:
                _auto_close_last_run_at = prev_run_at
        return False


def _get_activity_for_class(
    activity_id: int,
    user: Dict[str, Any],
    *,
    tag: str = "查询班级活动并核验年级归属",
) -> Dict[str, Any]:
    act = query_one(
        f"SELECT {_ACTIVITY_TABLE_COLUMNS} FROM activity WHERE activity_id = %s",
        (activity_id,),
        tag=tag,
    )
    if not act:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到班级活动 (activity_id={activity_id})",
        )
    ensure_same_class(act.get("class_id"), user, _CROSS_CLASS_FORBIDDEN_MSG)
    return act


def _validate_activity_times(
    start_str: Optional[str],
    end_str: Optional[str],
    reg_deadline_str: Optional[str],
) -> Tuple[str, str, str]:
    if not start_str or not end_str or not reg_deadline_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="活动开始时间、结束时间与报名截止时间不能为空",
        )
    if end_str <= start_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="活动结束时间必须晚于活动开始时间（chk_act_time_order）",
        )
    if reg_deadline_str > end_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="报名截止时间不能晚于活动结束时间",
        )
    return start_str, end_str, reg_deadline_str


def _validate_and_resolve_budget_id(
    raw_budget_id: Optional[Union[int, str]],
    class_id: int,
) -> Optional[int]:
    if raw_budget_id in (None, "", 0, "0"):
        return None
    try:
        budget_id_val = int(raw_budget_id)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="关联预算 ID 必须为整数",
        ) from exc

    bgt_row = query_one(
        """
        SELECT fb.budget_id, cfa.class_id
        FROM fund_budget fb
        JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
        WHERE fb.budget_id = %s
        """,
        (budget_id_val,),
        tag="核验关联专项预算是否存在及班级归属",
    )
    if not bgt_row:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"关联的专项预算不存在 (budget_id={budget_id_val})",
        )
    if int(bgt_row["class_id"]) != int(class_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权关联其他年级的专项预算",
        )
    return budget_id_val


def _is_open_session(sess: Optional[Dict[str, Any]]) -> bool:
    return bool(sess) and str(sess.get("session_status") or "").upper() in {"ACTIVE", "OPEN"}


def _extract_active_session_countdown(
    active_sess: Optional[Dict[str, Any]],
) -> Tuple[Optional[str], Optional[int]]:
    if not active_sess:
        return None, None

    raw_until = active_sess.get("valid_until")
    expires_dt: Optional[datetime] = None
    expires_at_iso: Optional[str] = None

    if isinstance(raw_until, datetime):
        expires_dt = raw_until
        expires_at_iso = raw_until.isoformat()
    elif raw_until is not None:
        text = str(raw_until).strip()
        if text:
            try:
                expires_dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
                expires_at_iso = expires_dt.isoformat()
            except ValueError:
                expires_at_iso = text

    raw_rem = active_sess.get("remaining_seconds")
    remaining_seconds: Optional[int] = None
    if raw_rem is not None:
        try:
            remaining_seconds = max(0, int(raw_rem))
        except (TypeError, ValueError):
            remaining_seconds = None
    elif expires_dt is not None:
        now_dt = datetime.now(expires_dt.tzinfo) if expires_dt.tzinfo else datetime.now()
        remaining_seconds = max(0, int((expires_dt - now_dt).total_seconds()))

    return expires_at_iso, remaining_seconds


def _fetch_activity_slot_snapshot(activity_id: int, tag: str) -> Optional[Dict[str, Any]]:
    return query_one(
        """
        SELECT activity_id, title, max_participants, current_participants,
               remaining_slots, fill_rate_pct, activity_status
        FROM v_activity_overview
        WHERE activity_id = %s
        """,
        (activity_id,),
        tag=tag,
    )


def _decorate_session_for_user(
    sess: Optional[Dict[str, Any]],
    my_chk_map: Dict[int, Dict[str, Any]],
    *,
    mask_code: bool = False,
) -> Optional[Dict[str, Any]]:
    """附加当前学生打卡态；普通学生视角必须脱敏置空 checkin_code 防口令泄露。"""
    if not sess:
        return None
    copied = dict(sess)
    my_rec = my_chk_map.get(int(copied["session_id"]))
    copied["my_attendance_status"] = my_rec["attendance_status"] if my_rec else None
    copied["my_checkin_time"] = my_rec["checkin_time"] if my_rec else None
    copied["my_points_awarded"] = my_rec["points_awarded"] if my_rec else 0
    if mask_code:
        copied["checkin_code"] = None
        copied["demo_code_hint"] = None
    elif copied.get("checkin_code"):
        copied["demo_code_hint"] = f"现场大屏签到口令：{copied['checkin_code']}"
    return copied


def _apply_student_budget_mask(item: Dict[str, Any], is_student_only: bool) -> Dict[str, Any]:
    if is_student_only:
        item["budget_id"] = None
        item["budget_title"] = None
        item["planned_amount"] = None
    return item


@router.get("", summary="获取本班活动列表与分类字典")
def list_activities(
    status_filter: Optional[str] = Query(default=None, alias="status", description="OPEN/FULL/ENDED/CANCELLED"),
    category_id: Optional[int] = Query(default=None, ge=1, description="活动分类 ID"),
    keyword: Optional[str] = Query(default=None, description="标题/地点/副标题模糊搜索"),
    limit: int = Query(default=200, ge=1, le=500, description="单页返回条数上限（默认 200 兼容全量视图）"),
    offset: int = Query(default=0, ge=0, description="分页偏移量"),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    _auto_close_expired_activities_safely()

    class_id = resolve_user_class_id(user)
    student_id = user.get("student_id")
    is_student_only = str(user.get("role") or "").upper() == "STUDENT"

    categories = query_all(
        """
        SELECT category_id, category_name, category_code, default_points, badge_color, sort_order
        FROM activity_category
        ORDER BY sort_order ASC, category_id ASC
        """,
        tag="查询活动分类字典列表",
    )

    where_clauses = ["class_id = %s"]
    params: List[Any] = [class_id]

    status_norm = normalize_filter(status_filter)
    if status_norm:
        where_clauses.append("activity_status = %s")
        params.append(status_norm)

    if category_id is not None:
        where_clauses.append("category_id = %s")
        params.append(category_id)

    kw_clean = first_non_empty(keyword)
    if kw_clean:
        kw = escape_like_pattern(kw_clean)
        where_clauses.append(
            "(title LIKE %s OR COALESCE(subtitle, '') LIKE %s OR location LIKE %s OR COALESCE(cover_tag, '') LIKE %s)"
        )
        params.extend([kw, kw, kw, kw])

    where_sql = " AND ".join(where_clauses)
    activities = query_all(
        f"""
        SELECT {_ACTIVITY_OVERVIEW_COLUMNS}
        FROM v_activity_overview
        WHERE {where_sql}
        ORDER BY
            CASE activity_status
                WHEN 'OPEN' THEN 1
                WHEN 'FULL' THEN 2
                WHEN 'ENDED' THEN 3
                ELSE 4
            END,
            start_time DESC,
            activity_id DESC
        LIMIT %s OFFSET %s
        """,
        (*params, limit, offset),
        tag="查询视图 v_activity_overview 获取本班活动分页列表",
    )

    if offset == 0 and len(activities) < limit:
        total_count = len(activities)
    else:
        count_row = query_one(
            f"SELECT COUNT(*) AS total FROM activity WHERE {where_sql}",
            tuple(params),
            tag="统计符合筛选条件的本班活动总数",
        )
        total_count = to_int(count_row.get("total")) if count_row else len(activities)

    hit_activity_ids: List[int] = [int(a["activity_id"]) for a in activities]
    my_reg_map: Dict[int, Dict[str, Any]] = {}
    my_chk_map: Dict[int, Dict[str, Any]] = {}
    sessions_by_act: Dict[int, List[Dict[str, Any]]] = {}
    summary_by_act: Dict[int, Dict[str, Any]] = {}

    if hit_activity_ids:
        in_placeholders = ", ".join(["%s"] * len(hit_activity_ids))
        hit_ids_tuple = tuple(hit_activity_ids)

        # 单次 CTE 仅按当前页命中活动集合裁剪签到场次及考勤统计，避免全班全量拉取
        all_sessions = query_all(
            f"""
            WITH class_sessions AS (
                SELECT
                    cs.session_id, cs.activity_id, cs.creator_id, cs.session_title,
                    cs.checkin_code, cs.valid_from, cs.valid_until, cs.checkin_method,
                    cs.session_status, cs.created_at
                FROM checkin_session cs
                WHERE cs.activity_id IN ({in_placeholders})
            ),
            session_stats AS (
                SELECT
                    cr.session_id,
                    SUM(CASE WHEN cr.attendance_status IN ('PRESENT', 'LATE') THEN 1 ELSE 0 END) AS checked_in_count,
                    SUM(CASE WHEN cr.attendance_status = 'LEAVE' THEN 1 ELSE 0 END) AS leave_count,
                    SUM(CASE WHEN cr.attendance_status = 'ABSENT' THEN 1 ELSE 0 END) AS absent_count
                FROM checkin_record cr
                JOIN class_sessions cs ON cs.session_id = cr.session_id
                GROUP BY cr.session_id
            )
            SELECT
                cs.session_id, cs.activity_id, cs.creator_id, cs.session_title,
                cs.checkin_code, cs.valid_from, cs.valid_until, cs.checkin_method,
                cs.session_status, cs.created_at,
                GREATEST(TIMESTAMPDIFF(SECOND, NOW(), cs.valid_until), 0) AS remaining_seconds,
                stu.real_name AS creator_name,
                cm.position_name AS creator_position,
                COALESCE(st.checked_in_count, 0) AS checked_in_count,
                COALESCE(st.leave_count, 0) AS leave_count,
                COALESCE(st.absent_count, 0) AS absent_count
            FROM class_sessions cs
            JOIN committee_member cm ON cm.committee_id = cs.creator_id
            JOIN student stu ON stu.student_id = cm.student_id
            LEFT JOIN session_stats st ON st.session_id = cs.session_id
            ORDER BY cs.session_id DESC
            """,
            hit_ids_tuple,
            tag="CTE 按命中活动集合批量加载签到场次及考勤统计",
        )
        for s_row in all_sessions:
            sessions_by_act.setdefault(int(s_row["activity_id"]), []).append(s_row)

        all_summaries = query_all(
            f"""
            {_SUMMARY_SELECT_BASE}
            WHERE asum.activity_id IN ({in_placeholders})
            """,
            hit_ids_tuple,
            tag="按命中活动集合批量加载已归档复盘总结详情",
        )
        summary_by_act = {int(sm["activity_id"]): sm for sm in all_summaries}

        if student_id:
            my_regs = query_all(
                f"""
                SELECT activity_id, reg_status, apply_remark, registered_at
                FROM activity_registration
                WHERE student_id = %s
                  AND activity_id IN ({in_placeholders})
                """,
                (student_id, *hit_activity_ids),
                tag="按命中活动集合查询当前登录学生的报名状态映射",
            )
            my_reg_map = {int(r["activity_id"]): r for r in my_regs}

            if all_sessions:
                my_chks = query_all(
                    f"""
                    SELECT cr.session_id, cr.attendance_status, cr.checkin_time, cr.points_awarded
                    FROM checkin_record cr
                    JOIN checkin_session cs ON cs.session_id = cr.session_id
                    WHERE cr.student_id = %s
                      AND cs.activity_id IN ({in_placeholders})
                    """,
                    (student_id, *hit_activity_ids),
                    tag="按命中活动集合查询当前登录学生的考勤签到记录映射",
                )
                my_chk_map = {int(c["session_id"]): c for c in my_chks}

    # 隐私不变量：普通学生隐藏全部班费预算元数据；管理角色单次复用 fetch_management_budgets 避免二次查表
    if is_student_only:
        approved_budgets: List[Dict[str, Any]] = []
        budget_planned_map: Dict[int, Any] = {}
    else:
        all_budgets = fetch_management_budgets(class_id)
        approved_budgets = sorted(
            (
                {key: b.get(key) for key in _APPROVED_BUDGET_KEYS}
                for b in all_budgets
                if str(b.get("approval_status") or "").upper() == "APPROVED"
            ),
            key=lambda item: int(item["budget_id"]),
        )
        budget_planned_map = {int(b["budget_id"]): b.get("planned_amount") for b in all_budgets}

    enriched_activities: List[Dict[str, Any]] = []
    for act in activities:
        aid = int(act["activity_id"])
        my_reg = my_reg_map.get(aid)
        act_sessions = sessions_by_act.get(aid, [])

        active_raw = next((s for s in act_sessions if _is_open_session(s)), None)
        latest_raw = act_sessions[0] if act_sessions else None
        active_session = _decorate_session_for_user(active_raw, my_chk_map, mask_code=is_student_only)
        active_expires_at, active_remaining_seconds = _extract_active_session_countdown(active_session)

        raw_bgt_id = act.get("budget_id")
        planned_amt = (
            budget_planned_map.get(int(raw_bgt_id))
            if (not is_student_only and raw_bgt_id is not None)
            else None
        )

        item: Dict[str, Any] = {
            **act,
            "planned_amount": planned_amt,
            "my_reg_status": my_reg["reg_status"] if my_reg else None,
            "my_reg_remark": my_reg["apply_remark"] if my_reg else None,
            "my_registered_at": my_reg["registered_at"] if my_reg else None,
            "active_session": active_session,
            "active_session_expires_at": active_expires_at,
            "active_session_remaining_seconds": active_remaining_seconds,
            "latest_session": _decorate_session_for_user(latest_raw, my_chk_map, mask_code=is_student_only),
            "session_count": len(act_sessions),
            "summary_detail": summary_by_act.get(aid),
        }
        enriched_activities.append(_apply_student_budget_mask(item, is_student_only))

    return {
        "categories": categories,
        "activities": enriched_activities,
        "approved_budgets": approved_budgets,
        "pagination": {
            "total": total_count,
            "limit": limit,
            "offset": offset,
            "returned": len(enriched_activities),
            "has_more": (offset + len(enriched_activities)) < total_count,
        },
    }


# 固定路由置于 /{activity_id} 之前，防止路径参数冲突
@router.get("/summaries/list", summary="获取本班 1:1 活动总结归档与待撰写列表")
def list_activity_summaries(
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    _auto_close_expired_activities_safely()

    class_id = resolve_user_class_id(user)
    is_student_only = str(user.get("role") or "").upper() == "STUDENT"

    summaries = query_all(
        """
        SELECT
            asum.summary_id, asum.activity_id, asum.author_id,
            asum.actual_participants, asum.attendance_rate, asum.actual_expense,
            asum.satisfaction_score, asum.highlights, asum.summary_content,
            asum.attachment_name, asum.published_at,
            a.class_id, a.title, a.title AS activity_title, a.subtitle, a.cover_tag,
            a.location, a.start_time, a.end_time, a.category_id,
            ac.category_name, ac.category_code, ac.badge_color,
            a.max_participants, a.current_participants, a.reward_points,
            a.is_mandatory, a.activity_status,
            stu.student_id AS author_student_id, stu.student_no AS author_student_no,
            stu.real_name AS author_name, cm.position_name AS author_position
        FROM activity_summary asum
        JOIN activity a ON a.activity_id = asum.activity_id
        JOIN activity_category ac ON ac.category_id = a.category_id
        JOIN committee_member cm ON cm.committee_id = asum.author_id
        JOIN student stu ON stu.student_id = cm.student_id
        WHERE a.class_id = %s
        ORDER BY asum.published_at DESC, asum.summary_id DESC
        """,
        (class_id,),
        tag="联表查询本班 1:1 活动总结归档列表",
    )

    if is_student_only:
        pending_summary_activities: List[Dict[str, Any]] = []
    else:
        pending_summary_activities = query_all(
            """
            SELECT
                a.activity_id, a.class_id, a.title, a.subtitle, a.cover_tag,
                a.location, a.start_time, a.end_time, a.category_id,
                ac.category_name, ac.category_code, ac.badge_color,
                a.max_participants, a.current_participants, a.reward_points,
                a.is_mandatory, a.activity_status,
                stu.real_name AS publisher_name, cm.position_name AS publisher_position
            FROM activity a
            JOIN activity_category ac ON ac.category_id = a.category_id
            JOIN committee_member cm ON cm.committee_id = a.publisher_id
            JOIN student stu ON stu.student_id = cm.student_id
            LEFT JOIN activity_summary asum ON asum.activity_id = a.activity_id
            WHERE a.class_id = %s
              AND a.activity_status = 'ENDED'
              AND asum.summary_id IS NULL
            ORDER BY a.end_time DESC, a.activity_id DESC
            """,
            (class_id,),
            tag="查询已结束但尚未归档复盘总结的本班活动列表",
        )

    return {
        "class_id": class_id,
        "summaries": summaries,
        "pending_summary_activities": pending_summary_activities,
        "summary_count": len(summaries),
        "pending_count": len(pending_summary_activities),
    }


@router.get("/{activity_id}/detail", summary="获取单场活动详情、花名册、签到场次与总结")
@router.get("/{activity_id}", summary="获取单场活动详情、花名册、签到场次与总结")
def get_activity_detail(
    activity_id: int,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    student_id = user.get("student_id")
    is_student_only = str(user.get("role") or "").upper() == "STUDENT"

    activity = query_one(
        f"SELECT {_ACTIVITY_OVERVIEW_COLUMNS} FROM v_activity_overview WHERE activity_id = %s",
        (activity_id,),
        tag="查询视图 v_activity_overview 获取单场活动概况",
    )
    if not activity:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到班级活动记录 (activity_id={activity_id})",
        )
    ensure_same_class(activity.get("class_id"), user, _CROSS_CLASS_FORBIDDEN_MSG)

    planned_amount: Any = None
    if not is_student_only and activity.get("budget_id") is not None:
        bgt_row = query_one(
            "SELECT planned_amount FROM fund_budget WHERE budget_id = %s",
            (int(activity["budget_id"]),),
            tag="查询活动挂靠专项预算核定额度",
        )
        if bgt_row:
            planned_amount = bgt_row.get("planned_amount")

    # 隐私下推至 SQL：普通学生仅查询本人报名与考勤行，不拉取全班同学联系方式
    if is_student_only:
        my_sid = int(student_id) if student_id is not None else -1
        reg_filter_sql = "AND ar.student_id = %s"
        reg_params: Tuple[Any, ...] = (activity_id, my_sid)
        chk_filter_sql = "AND cr.student_id = %s"
        chk_params: Tuple[Any, ...] = (activity_id, my_sid)
    else:
        reg_filter_sql = ""
        reg_params = (activity_id,)
        chk_filter_sql = ""
        chk_params = (activity_id,)

    registrations = query_all(
        f"""
        SELECT
            ar.reg_id, ar.activity_id, ar.student_id, ar.reg_status,
            ar.apply_remark, ar.registered_at, ar.cancelled_at,
            s.student_no, s.real_name, s.real_name AS student_name,
            s.gender, s.dorm_room, s.phone, s.avatar_color, cm.position_name
        FROM activity_registration ar
        JOIN student s ON s.student_id = ar.student_id
        LEFT JOIN committee_member cm
            ON cm.student_id = s.student_id AND cm.is_active = 1
        WHERE ar.activity_id = %s {reg_filter_sql}
        ORDER BY
            CASE ar.reg_status WHEN 'REGISTERED' THEN 0 ELSE 1 END,
            ar.registered_at ASC,
            ar.reg_id ASC
        """,
        reg_params,
        tag="联表查询活动报名学生花名册",
    )

    sessions_raw = query_all(
        """
        WITH act_sessions AS (
            SELECT
                session_id, activity_id, creator_id, session_title, checkin_code,
                valid_from, valid_until, checkin_method, session_status, created_at
            FROM checkin_session
            WHERE activity_id = %s
        ),
        session_stats AS (
            SELECT
                cr.session_id,
                SUM(CASE WHEN cr.attendance_status IN ('PRESENT', 'LATE') THEN 1 ELSE 0 END) AS checked_in_count,
                SUM(CASE WHEN cr.attendance_status = 'LEAVE' THEN 1 ELSE 0 END) AS leave_count,
                SUM(CASE WHEN cr.attendance_status = 'ABSENT' THEN 1 ELSE 0 END) AS absent_count
            FROM checkin_record cr
            JOIN act_sessions cs ON cs.session_id = cr.session_id
            GROUP BY cr.session_id
        )
        SELECT
            cs.session_id, cs.activity_id, cs.creator_id, cs.session_title,
            cs.checkin_code, cs.valid_from, cs.valid_until, cs.checkin_method,
            cs.session_status, cs.created_at,
            GREATEST(TIMESTAMPDIFF(SECOND, NOW(), cs.valid_until), 0) AS remaining_seconds,
            stu.real_name AS creator_name,
            cm.position_name AS creator_position,
            COALESCE(st.checked_in_count, 0) AS checked_in_count,
            COALESCE(st.leave_count, 0) AS leave_count,
            COALESCE(st.absent_count, 0) AS absent_count
        FROM act_sessions cs
        JOIN committee_member cm ON cm.committee_id = cs.creator_id
        JOIN student stu ON stu.student_id = cm.student_id
        LEFT JOIN session_stats st ON st.session_id = cs.session_id
        ORDER BY cs.session_id DESC
        """,
        (activity_id,),
        tag="CTE 查询活动关联签到场次及考勤统计",
    )

    checkin_records = query_all(
        f"""
        SELECT
            cr.checkin_id, cr.session_id, cs.session_title, cr.student_id,
            cr.attendance_status, cr.checkin_time, cr.points_awarded, cr.operator_note,
            s.student_no, s.real_name, s.real_name AS student_name,
            s.dorm_room, s.avatar_color, cm.position_name
        FROM checkin_record cr
        JOIN checkin_session cs ON cs.session_id = cr.session_id
        JOIN student s ON s.student_id = cr.student_id
        LEFT JOIN committee_member cm
            ON cm.student_id = s.student_id AND cm.is_active = 1
        WHERE cs.activity_id = %s {chk_filter_sql}
        ORDER BY
            cr.session_id DESC,
            CASE cr.attendance_status
                WHEN 'PRESENT' THEN 1
                WHEN 'LATE' THEN 2
                WHEN 'LEAVE' THEN 3
                ELSE 4
            END,
            cr.checkin_time ASC,
            s.student_no ASC
        """,
        chk_params,
        tag="联表查询活动实名签到与考勤结算明细",
    )

    summary = query_one(
        f"""
        {_SUMMARY_SELECT_BASE}
        WHERE asum.activity_id = %s
        LIMIT 1
        """,
        (activity_id,),
        tag="查询活动 1:1 复盘总结归档",
    )

    my_reg_status: Optional[str] = None
    my_chk_map: Dict[int, Dict[str, Any]] = {}
    if student_id:
        sid_int = int(student_id)
        for reg in registrations:
            if int(reg["student_id"]) == sid_int:
                my_reg_status = reg["reg_status"]
                break
        for chk in checkin_records:
            if int(chk["student_id"]) == sid_int:
                my_chk_map[int(chk["session_id"])] = chk

    sessions = [
        _decorate_session_for_user(s, my_chk_map, mask_code=is_student_only)
        for s in sessions_raw
    ]
    active_sess = next((s for s in sessions if _is_open_session(s)), None)
    active_expires_at, active_remaining_seconds = _extract_active_session_countdown(active_sess)

    activity_enriched = _apply_student_budget_mask(
        {
            **activity,
            "planned_amount": planned_amount,
            "my_reg_status": my_reg_status,
            "active_session": active_sess,
            "active_session_expires_at": active_expires_at,
            "active_session_remaining_seconds": active_remaining_seconds,
            "latest_session": sessions[0] if sessions else None,
            "summary_detail": summary,
        },
        is_student_only,
    )

    return {
        "activity": activity_enriched,
        "registrations": registrations,
        "sessions": sessions,
        "checkin_records": checkin_records,
        "summary": summary,
        "can_view_full_roster": not is_student_only,
    }


@router.post("", summary="班委发布新班级活动")
def create_activity(
    body: CreateActivityRequest,
    user: Dict[str, Any] = Depends(require_committee),
) -> Dict[str, Any]:
    class_id = resolve_user_class_id(user)
    publisher_id = require_actor_id(user, "committee_id", _COMMITTEE_ID_REQUIRED_MSG)

    title = body.title.strip()
    location = body.location.strip()
    if not title or not location:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="活动标题与举办地点不能为空",
        )

    start_str, end_str, reg_deadline_str = _validate_activity_times(
        normalize_datetime_str(body.start_time, "活动开始时间"),
        normalize_datetime_str(body.end_time, "活动结束时间"),
        normalize_datetime_str(body.reg_deadline or body.start_time, "报名截止时间"),
    )

    cat_row = query_one(
        "SELECT category_id, default_points FROM activity_category WHERE category_id = %s",
        (body.category_id,),
        tag="校验活动分类有效性",
    )
    if not cat_row:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的活动分类 ID: {body.category_id}",
        )

    budget_id_val = _validate_and_resolve_budget_id(body.budget_id, class_id)
    reward_pts = (
        int(body.reward_points)
        if body.reward_points is not None
        else to_int(cat_row.get("default_points"), 2)
    )
    desc_text = first_non_empty(body.description, default=f"{title} —— 欢迎本班同学积极报名参与。")

    new_id = execute_write(
        """
        INSERT INTO activity (
            class_id, category_id, publisher_id, budget_id,
            title, subtitle, location, start_time, end_time, reg_deadline,
            max_participants, current_participants, reward_points, is_mandatory,
            activity_status, cover_tag, description
        ) VALUES (
            %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s,
            %s, 0, %s, %s,
            'OPEN', %s, %s
        )
        """,
        (
            class_id,
            body.category_id,
            publisher_id,
            budget_id_val,
            title,
            first_non_empty(body.subtitle) or None,
            location,
            start_str,
            end_str,
            reg_deadline_str,
            body.max_participants,
            reward_pts,
            1 if body.is_mandatory else 0,
            first_non_empty(body.cover_tag) or None,
            desc_text,
        ),
        tag="INSERT_NEW_ACTIVITY",
    )

    return {"activity_id": new_id, "message": "班级活动发布成功"}


@router.put("/{activity_id}", summary="班委编辑本班活动基础信息")
def update_activity(
    activity_id: int,
    body: UpdateActivityRequest,
    user: Dict[str, Any] = Depends(require_committee),
) -> Dict[str, Any]:
    require_actor_id(user, "committee_id", _COMMITTEE_ID_REQUIRED_MSG)
    class_id = resolve_user_class_id(user)
    act = _get_activity_for_class(activity_id, user, tag="查询待编辑班级活动并校验年级归属")

    fields_set = getattr(body, "model_fields_set", getattr(body, "__fields_set__", set()))

    if "title" in fields_set:
        title = (body.title or "").strip()
        if len(title) < 2:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="活动标题长度不能少于 2 个字符")
    else:
        title = str(act["title"])

    if "location" in fields_set:
        location = (body.location or "").strip()
        if len(location) < 2:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="活动举办地点长度不能少于 2 个字符")
    else:
        location = str(act["location"])

    subtitle_val = (first_non_empty(body.subtitle) or None) if "subtitle" in fields_set else act.get("subtitle")
    cover_tag_val = (first_non_empty(body.cover_tag) or None) if "cover_tag" in fields_set else act.get("cover_tag")

    if "category_id" in fields_set and body.category_id is not None:
        category_id_val = int(body.category_id)
        if not query_one(
            "SELECT category_id FROM activity_category WHERE category_id = %s",
            (category_id_val,),
            tag="校验更新后的活动分类有效性",
        ):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"无效的活动分类 ID: {category_id_val}")
    else:
        category_id_val = int(act["category_id"])

    if "budget_id" in fields_set:
        budget_id_val = _validate_and_resolve_budget_id(body.budget_id, class_id)
    else:
        budget_id_val = int(act["budget_id"]) if act.get("budget_id") is not None else None

    raw_start = body.start_time if ("start_time" in fields_set and body.start_time is not None) else act["start_time"]
    raw_end = body.end_time if ("end_time" in fields_set and body.end_time is not None) else act["end_time"]
    start_norm = normalize_datetime_str(raw_start, "活动开始时间")
    end_norm = normalize_datetime_str(raw_end, "活动结束时间")
    reg_norm = (
        normalize_datetime_str(body.reg_deadline or start_norm, "报名截止时间")
        if "reg_deadline" in fields_set
        else normalize_datetime_str(act["reg_deadline"], "报名截止时间")
    )
    start_str, end_str, reg_deadline_str = _validate_activity_times(start_norm, end_norm, reg_norm)

    curr_participants = to_int(act.get("current_participants"))
    max_participants_val = (
        int(body.max_participants)
        if ("max_participants" in fields_set and body.max_participants is not None)
        else int(act["max_participants"])
    )
    if max_participants_val < 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="最大允许报名名额必须大于 0")
    if max_participants_val < curr_participants:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"最大报名名额（{max_participants_val}）不能小于当前已报名人数（{curr_participants}）",
        )

    reward_pts = (
        int(body.reward_points)
        if ("reward_points" in fields_set and body.reward_points is not None)
        else to_int(act.get("reward_points"))
    )
    is_mandatory_flag = (
        (1 if body.is_mandatory else 0)
        if ("is_mandatory" in fields_set and body.is_mandatory is not None)
        else to_int(act.get("is_mandatory"))
    )
    desc_text = (
        first_non_empty(body.description, default=f"{title} —— 欢迎本班同学积极报名参与。")
        if "description" in fields_set
        else str(act.get("description") or "")
    )

    curr_status = str(act.get("activity_status") or "OPEN").upper()
    if curr_status in {"OPEN", "FULL"}:
        new_status = "FULL" if curr_participants >= max_participants_val else "OPEN"
    else:
        new_status = curr_status

    execute_write(
        """
        UPDATE activity
        SET category_id = %s, budget_id = %s, title = %s, subtitle = %s,
            location = %s, start_time = %s, end_time = %s, reg_deadline = %s,
            max_participants = %s, reward_points = %s, is_mandatory = %s,
            activity_status = %s, cover_tag = %s, description = %s
        WHERE activity_id = %s
        """,
        (
            category_id_val,
            budget_id_val,
            title,
            subtitle_val,
            location,
            start_str,
            end_str,
            reg_deadline_str,
            max_participants_val,
            reward_pts,
            is_mandatory_flag,
            new_status,
            cover_tag_val,
            desc_text,
            activity_id,
        ),
        tag="UPDATE_ACTIVITY",
    )

    updated = query_one(
        f"SELECT {_ACTIVITY_OVERVIEW_COLUMNS} FROM v_activity_overview WHERE activity_id = %s",
        (activity_id,),
        tag="回读编辑后的班级活动概况",
    )

    return {
        "activity_id": activity_id,
        "activity_status": new_status,
        "activity": updated,
        "message": f"班级活动《{title}》信息已更新",
    }


@router.patch("/{activity_id}/status", summary="班委将活动标记为已结束或已取消")
def update_activity_status(
    activity_id: int,
    body: UpdateActivityStatusRequest,
    user: Dict[str, Any] = Depends(require_committee),
) -> Dict[str, Any]:
    require_actor_id(user, "committee_id", _COMMITTEE_ID_REQUIRED_MSG)
    act = _get_activity_for_class(activity_id, user, tag="查询待变更状态的班级活动并校验年级归属")

    target_status = first_non_empty(body.activity_status, body.status, body.target_status).upper()
    if target_status not in {"CANCELLED", "ENDED"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="目标活动状态必须为 ENDED（已结束）或 CANCELLED（已取消）",
        )

    with transaction(tag="TX_PATCH_ACTIVITY_STATUS"):
        closed_sessions = execute_write(
            """
            UPDATE checkin_session
            SET session_status = 'SETTLED'
            WHERE activity_id = %s AND session_status = 'ACTIVE'
            """,
            (activity_id,),
            tag="CLOSE_ACTIVE_CHECKIN_SESSIONS_WITHOUT_POINTS",
        )
        execute_write(
            "UPDATE activity SET activity_status = %s WHERE activity_id = %s",
            (target_status, activity_id),
            tag="UPDATE_ACTIVITY_STATUS",
        )

    updated = query_one(
        f"SELECT {_ACTIVITY_OVERVIEW_COLUMNS} FROM v_activity_overview WHERE activity_id = %s",
        (activity_id,),
        tag="回读状态变更后的班级活动概况",
    )
    status_label = "已取消" if target_status == "CANCELLED" else "已结束"

    return {
        "activity_id": activity_id,
        "activity_status": target_status,
        "closed_active_sessions": closed_sessions,
        "activity": updated,
        "message": f"活动《{act['title']}》已标记为{status_label}",
    }


@router.delete("/{activity_id}", summary="班委删除未结算草稿活动")
def delete_activity(
    activity_id: int,
    user: Dict[str, Any] = Depends(require_committee),
) -> Dict[str, Any]:
    require_actor_id(user, "committee_id", _COMMITTEE_ID_REQUIRED_MSG)
    act = _get_activity_for_class(activity_id, user, tag="查询待删除班级活动并校验年级归属")

    # 存在已结算签到场次时由数据库触发器 trg_before_activity_delete 抛出 SQLSTATE 45000 拦截
    execute_write(
        "DELETE FROM activity WHERE activity_id = %s /* trg_before_activity_delete */",
        (activity_id,),
        tag="DELETE_ACTIVITY",
    )

    return {
        "activity_id": activity_id,
        "deleted": True,
        "title": act["title"],
        "message": f"班级活动《{act['title']}》已删除",
    }


@router.post("/{activity_id}/register", summary="防超卖行锁报名本班活动")
def register_activity(
    activity_id: int,
    body: Optional[RegisterActivityRequest] = Body(default=None),
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    student_id = require_actor_id(user, "student_id", _STUDENT_ID_REQUIRED_MSG)
    _get_activity_for_class(activity_id, user, tag="校验待报名活动的班级归属")
    remark = first_non_empty(body.apply_remark, body.remark) if body is not None else ""

    call_proc(
        "sp_register_activity_safe",
        (activity_id, student_id, remark or None),
        tag="SP_SAFE_REGISTER",
    )

    updated = _fetch_activity_slot_snapshot(activity_id, "报名成功后回读活动最新剩余名额状态")
    return {
        "activity_id": activity_id,
        "student_id": student_id,
        "reg_status": "REGISTERED",
        "activity": updated,
        "message": "活动报名成功，名额已实时锁定",
    }


@router.post("/{activity_id}/cancel", summary="学生取消活动报名并释放名额")
def cancel_activity_registration(
    activity_id: int,
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    student_id = require_actor_id(user, "student_id", _STUDENT_ID_REQUIRED_MSG)

    # 并发锁序不变量：与 sp_register_activity_safe 严格一致，先锁 activity 再更新 activity_registration 防死锁
    with transaction(tag="TX_CANCEL_ACTIVITY_REG") as tx:
        locked_act = tx.query_one(
            "SELECT activity_id, class_id FROM activity WHERE activity_id = %s FOR UPDATE",
            (activity_id,),
            tag="LOCK_ACTIVITY_FOR_CANCEL",
        )
        if not locked_act:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到班级活动 (activity_id={activity_id})",
            )
        ensure_same_class(locked_act.get("class_id"), user, _CROSS_CLASS_FORBIDDEN_MSG)

        affected = tx.execute_write(
            """
            UPDATE activity_registration
            SET reg_status = 'CANCELLED', cancelled_at = NOW()
            WHERE activity_id = %s AND student_id = %s AND reg_status = 'REGISTERED'
            """,
            (activity_id, student_id),
            tag="CANCEL_ACTIVITY_REGISTRATION",
        )
        if affected == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="未找到您在该活动下的有效报名记录（可能尚未报名或已取消）",
            )

    updated = _fetch_activity_slot_snapshot(activity_id, "退报后回读活动名额释放结果")
    return {
        "activity_id": activity_id,
        "student_id": student_id,
        "reg_status": "CANCELLED",
        "activity": updated,
        "message": "已取消活动报名，名额已自动释放",
    }


@router.post("/{activity_id}/sessions", summary="班委开启限时 6 位口令签到场次")
def create_checkin_session(
    activity_id: int,
    body: CreateCheckinSessionRequest,
    user: Dict[str, Any] = Depends(require_committee),
) -> Dict[str, Any]:
    creator_id = require_actor_id(user, "committee_id", _COMMITTEE_ID_REQUIRED_MSG)
    act = _get_activity_for_class(activity_id, user, tag="校验待开启签到活动的班级归属与状态")

    if act["activity_status"] == "CANCELLED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="已取消的活动无法开启签到场次",
        )

    raw_code = first_non_empty(body.checkin_code)
    if raw_code:
        if len(raw_code) != 6:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="自定义签到口令码必须恰好为 6 位数字或字母",
            )
        code = raw_code
    else:
        code = f"{random.randint(100000, 999999)}"

    session_title = first_non_empty(body.session_title, default=f"{act['title']} 现场口令签到")
    method = first_non_empty(body.checkin_method, default="CODE").upper()
    if method not in {"CODE", "QR", "MANUAL"}:
        method = "CODE"
    duration_mins = max(1, to_int(body.duration_minutes, 45))

    new_session_id = execute_write(
        """
        INSERT INTO checkin_session (
            activity_id, creator_id, session_title, checkin_code,
            valid_from, valid_until, checkin_method, session_status
        ) VALUES (
            %s, %s, %s, %s,
            NOW(), DATE_ADD(NOW(), INTERVAL %s MINUTE), %s, 'ACTIVE'
        )
        """,
        (activity_id, creator_id, session_title, code, duration_mins, method),
        tag="CREATE_CHECKIN_SESSION",
    )

    session_row = query_one(
        f"SELECT {_SESSION_TABLE_COLUMNS} FROM checkin_session WHERE session_id = %s",
        (new_session_id,),
        tag="查询新建签到场次详情",
    )

    return {
        "session_id": new_session_id,
        "activity_id": activity_id,
        "checkin_code": code,
        "session": session_row,
        "message": f"口令签到通道已开启，6 位现场口令码：{code}",
    }


@router.post("/sessions/{session_id}/checkin", summary="学生输入 6 位口令自助签到")
def submit_student_checkin(
    session_id: int,
    body: Optional[StudentCheckinRequest] = Body(default=None),
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    student_id = require_actor_id(user, "student_id", _STUDENT_ID_REQUIRED_MSG)
    input_code = first_non_empty(body.checkin_code, body.code) if body is not None else ""
    if not input_code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请输入 6 位现场签到口令码",
        )

    # 并发锁序不变量：先锁 checkin_session/activity，再锁 checkin_record，避免与结算并发冲突
    with transaction(tag="TX_STUDENT_CHECKIN") as tx:
        sess = tx.query_one(
            """
            SELECT
                cs.session_id, cs.activity_id, cs.session_title, cs.checkin_code,
                cs.valid_from, cs.valid_until, cs.session_status,
                a.class_id, a.title AS activity_title, a.reward_points,
                CASE WHEN NOW() > cs.valid_until THEN 1 ELSE 0 END AS is_expired
            FROM checkin_session cs
            JOIN activity a ON a.activity_id = cs.activity_id
            WHERE cs.session_id = %s
            FOR UPDATE
            """,
            (session_id,),
            tag="LOCK_CHECKIN_SESSION_FOR_CHECKIN",
        )
        if not sess:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"签到场次不存在 (session_id={session_id})",
            )
        ensure_same_class(sess.get("class_id"), user, _CROSS_CLASS_FORBIDDEN_MSG)

        if sess["session_status"] != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"签到场次「{sess['session_title']}」已结束，无法继续打卡",
            )
        if to_int(sess.get("is_expired")) == 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"签到通道已于 {sess['valid_until']} 截止，请联系组织班委核实",
            )

        expected_code = str(sess.get("checkin_code") or "").strip()
        if not expected_code:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="当前签到场次未配置口令码，无法通过口令自助签到",
            )
        if not hmac.compare_digest(input_code.upper(), expected_code.upper()):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="6 位签到口令码核验不匹配，请核对现场口令后重试",
            )

        reg_row = tx.query_one(
            """
            SELECT reg_id, reg_status
            FROM activity_registration
            WHERE activity_id = %s AND student_id = %s AND reg_status = 'REGISTERED'
            """,
            (sess["activity_id"], student_id),
            tag="核验签到学生是否已有效报名该活动",
        )
        if not reg_row:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"您尚未报名活动《{sess['activity_title']}》（或已退报），请先报名后再签到",
            )

        existing_chk = tx.query_one(
            """
            SELECT checkin_id, attendance_status, checkin_time
            FROM checkin_record
            WHERE session_id = %s AND student_id = %s
            FOR UPDATE
            """,
            (session_id, student_id),
            tag="检查学生是否已存在本场次签到记录",
        )
        if existing_chk:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"您已完成本场次考勤打卡（状态：{existing_chk['attendance_status']}），请勿重复提交",
            )

        note = f"现场输入口令{expected_code}自助核验通过"
        checkin_id = tx.execute_write(
            """
            INSERT INTO checkin_record (
                session_id, student_id, attendance_status, checkin_time, points_awarded, operator_note
            ) VALUES (
                %s, %s, 'PRESENT', NOW(), 0, %s
            )
            """,
            (session_id, student_id, note),
            tag="INSERT_STUDENT_CHECKIN_RECORD",
        )

    return {
        "checkin_id": checkin_id,
        "session_id": session_id,
        "activity_id": sess["activity_id"],
        "attendance_status": "PRESENT",
        "message": f"口令核验通过，《{sess['activity_title']}》现场签到成功，待结算后发放 {sess['reward_points']} 积分",
    }


@router.post("/sessions/{session_id}/settle", summary="结算活动考勤、联动公假免签并发放积分")
def settle_checkin_session(
    session_id: int,
    user: Dict[str, Any] = Depends(require_roles("COMMITTEE", "TEACHER")),
) -> Dict[str, Any]:
    sess_meta = query_one(
        """
        SELECT cs.session_id, a.class_id
        FROM checkin_session cs
        JOIN activity a ON a.activity_id = cs.activity_id
        WHERE cs.session_id = %s
        """,
        (session_id,),
        tag="校验待结算签到场次所属班级",
    )
    if sess_meta:
        ensure_same_class(sess_meta.get("class_id"), user, _CROSS_CLASS_FORBIDDEN_MSG)

    proc_result = call_proc(
        "sp_settle_activity_attendance",
        (session_id,),
        out_count=3,
        tag="SP_SETTLE_ATTENDANCE",
    )

    out_vals = proc_result.get("out", [0, 0, 0]) if isinstance(proc_result, dict) else [0, 0, 0]
    present_count = to_int(out_vals[0]) if len(out_vals) > 0 else 0
    leave_count = to_int(out_vals[1]) if len(out_vals) > 1 else 0
    absent_count = to_int(out_vals[2]) if len(out_vals) > 2 else 0

    return {
        "session_id": session_id,
        "present_count": present_count,
        "leave_count": leave_count,
        "absent_count": absent_count,
        "message": "考勤结算与积分发放完成",
    }


@router.post("/{activity_id}/summary", summary="班委新增或更新 1:1 活动复盘总结归档")
def save_activity_summary(
    activity_id: int,
    body: SaveActivitySummaryRequest,
    user: Dict[str, Any] = Depends(require_committee),
) -> Dict[str, Any]:
    author_id = require_actor_id(user, "committee_id", _COMMITTEE_ID_REQUIRED_MSG)
    act = _get_activity_for_class(activity_id, user, tag="校验待归档复盘总结活动的班级归属")

    actual_participants = body.actual_participants
    attendance_rate = body.attendance_rate

    if actual_participants is None or attendance_rate is None:
        chk_stats = query_one(
            """
            SELECT
                COUNT(*) AS total_records,
                COALESCE(SUM(CASE WHEN cr.attendance_status IN ('PRESENT', 'LATE') THEN 1 ELSE 0 END), 0) AS attended_cnt
            FROM checkin_record cr
            JOIN checkin_session cs ON cs.session_id = cr.session_id
            WHERE cs.activity_id = %s
            """,
            (activity_id,),
            tag="自动统计活动实际出席人数与出勤率",
        ) or {}
        attended_cnt = to_int(chk_stats.get("attended_cnt"))
        total_rec = to_int(chk_stats.get("total_records"))
        reg_cnt = to_int(act.get("current_participants"))

        if actual_participants is None:
            actual_participants = attended_cnt if total_rec > 0 else reg_cnt
        if attendance_rate is None:
            denom = total_rec if total_rec > 0 else reg_cnt
            attendance_rate = round(actual_participants * 100.0 / denom, 2) if denom > 0 else 100.0

    actual_participants = max(0, to_int(actual_participants))
    attendance_rate = round(min(100.0, max(0.0, to_float(attendance_rate))), 2)
    actual_expense = round(max(0.0, to_float(body.actual_expense)), 2)
    satisfaction_score = round(min(5.0, max(0.0, to_float(body.satisfaction_score, 4.9))), 1)
    highlights = body.highlights.strip()
    summary_content = body.summary_content.strip()
    if len(highlights) < 2 or len(summary_content) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="活动亮点摘要与复盘纪要正文不能为空",
        )
    attachment_name = first_non_empty(body.attachment_name) or None

    existing = query_one(
        "SELECT summary_id FROM activity_summary WHERE activity_id = %s",
        (activity_id,),
        tag="检查活动是否已存在 1:1 复盘总结",
    )

    if existing:
        summary_id = int(existing["summary_id"])
        execute_write(
            """
            UPDATE activity_summary
            SET author_id = %s, actual_participants = %s, attendance_rate = %s,
                actual_expense = %s, satisfaction_score = %s, highlights = %s,
                summary_content = %s, attachment_name = %s, published_at = NOW()
            WHERE activity_id = %s
            """,
            (
                author_id,
                actual_participants,
                attendance_rate,
                actual_expense,
                satisfaction_score,
                highlights,
                summary_content,
                attachment_name,
                activity_id,
            ),
            tag="UPDATE_ACTIVITY_SUMMARY",
        )
        msg = "活动复盘总结归档已更新"
    else:
        summary_id = execute_write(
            """
            INSERT INTO activity_summary (
                activity_id, author_id, actual_participants, attendance_rate,
                actual_expense, satisfaction_score, highlights, summary_content, attachment_name
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
            """,
            (
                activity_id,
                author_id,
                actual_participants,
                attendance_rate,
                actual_expense,
                satisfaction_score,
                highlights,
                summary_content,
                attachment_name,
            ),
            tag="INSERT_ACTIVITY_SUMMARY",
        )
        msg = "活动复盘总结归档发布成功"

    saved_row = query_one(
        f"""
        {_SUMMARY_SELECT_BASE}
        WHERE asum.summary_id = %s
        """,
        (summary_id,),
        tag="回读最新保存的活动复盘总结",
    )

    return {
        "summary_id": summary_id,
        "activity_id": activity_id,
        "summary": saved_row,
        "message": msg,
    }
