"""班级活动管理、防超卖抢报、口令签到、考勤结算与复盘归档路由。"""

from __future__ import annotations

import hmac
import logging
import math
import random
import re
import threading
import time
from datetime import datetime
from typing import Any, ClassVar, Dict, List, Optional, Tuple, Union

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, ValidationInfo, field_validator

from backend.auth import (
    get_current_user,
    require_committee,
    require_roles,
    require_student_or_committee,
)
from backend.db import call_proc, execute_write, query_all, query_one, transaction
from backend.services.finance_summary import fetch_management_budgets
from backend.utils import (
    auto_close_expired_activities_throttled,
    ensure_same_class,
    escape_like_pattern,
    first_non_empty,
    normalize_datetime_str,
    normalize_filter,
    require_actor_id,
    resolve_user_class_id,
    sql_in_placeholders,
    to_float,
    to_int,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/activities", tags=["Activities & Checkin"])

_CROSS_CLASS_FORBIDDEN_MSG = "无权操作其他年级的班级活动"
_STUDENT_ID_REQUIRED_MSG = "当前账号未绑定学生身份，无法执行该操作"
_COMMITTEE_ID_REQUIRED_MSG = "当前账号未绑定在任班委身份，无法执行该操作"
_VALID_ACTIVITY_STATUSES = frozenset({"OPEN", "FULL", "ENDED", "CANCELLED"})
_FORBIDDEN_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_FT_SAFE_TOKEN_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9]{2,}$")
_INNODB_FT_STOPWORDS = frozenset({
    "a", "about", "an", "are", "as", "at", "be", "by", "com", "de", "en",
    "for", "from", "how", "i", "in", "is", "it", "la", "of", "on", "or",
    "that", "the", "this", "to", "was", "what", "when", "where", "who",
    "will", "with", "und", "www",
})


def _reject_control_chars(value: Optional[str], field_label: str = "查询参数") -> Optional[str]:
    """拦截查询参数中的空字节及非法控制字符，并安全去除首尾空白。"""
    if value is None:
        return None
    if _FORBIDDEN_CONTROL_CHARS_RE.search(value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{field_label}包含非法空字节或控制字符",
        )
    return value.strip()


class _SanitizedBaseModel(BaseModel):
    _ALLOW_BOOL_FIELDS: ClassVar[frozenset[str]] = frozenset({"is_mandatory"})

    @field_validator("*", mode="before")
    @classmethod
    def _sanitize_input_fields(cls, value: Any, info: ValidationInfo) -> Any:
        if isinstance(value, str):
            if _FORBIDDEN_CONTROL_CHARS_RE.search(value):
                raise ValueError("输入内容包含非法空字节或控制字符")
            return value.strip()
        if isinstance(value, bool):
            if info.field_name not in cls._ALLOW_BOOL_FIELDS:
                raise ValueError("数值或文本字段不允许传入布尔值")
            return value
        if isinstance(value, float):
            if not math.isfinite(value):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="数值参数必须为有限实数，禁止 NaN 或 Infinity",
                )
            return value
        return value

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
    "max_participants, current_participants, remaining_slots, waitlist_count, fill_rate_pct, "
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


class CreateActivityRequest(_SanitizedBaseModel):
    category_id: int = Field(default=1, ge=1, le=100000, description="活动分类 ID")
    budget_id: Optional[Union[int, str]] = Field(default=None, description="可选关联专项预算 ID")
    title: str = Field(..., min_length=2, max_length=120, description="活动主标题")
    subtitle: Optional[str] = Field(default=None, max_length=200, description="活动副标题")
    location: str = Field(..., min_length=2, max_length=150, description="举办地点")
    start_time: str = Field(..., max_length=64, description="开始时间")
    end_time: str = Field(..., max_length=64, description="结束时间")
    reg_deadline: Optional[str] = Field(default=None, max_length=64, description="报名截止时间（默认同开始时间）")
    max_participants: int = Field(default=32, ge=1, le=500, description="最大报名名额")
    reward_points: Optional[int] = Field(default=None, ge=0, le=50, description="奖励积分")
    is_mandatory: Union[int, bool] = Field(default=0, description="是否必修：1必修/0选修")
    cover_tag: Optional[str] = Field(default=None, max_length=40, description="卡片角标")
    description: Optional[str] = Field(default=None, max_length=10000, description="策划方案与议程")


class UpdateActivityRequest(_SanitizedBaseModel):
    category_id: Optional[int] = Field(default=None, ge=1, le=100000, description="活动分类 ID")
    budget_id: Optional[Union[int, str]] = Field(default=None, description="关联专项预算 ID（空值解除）")
    title: Optional[str] = Field(default=None, max_length=120, description="活动主标题")
    subtitle: Optional[str] = Field(default=None, max_length=200, description="活动副标题")
    location: Optional[str] = Field(default=None, max_length=150, description="举办地点")
    start_time: Optional[str] = Field(default=None, max_length=64, description="开始时间")
    end_time: Optional[str] = Field(default=None, max_length=64, description="结束时间")
    reg_deadline: Optional[str] = Field(default=None, max_length=64, description="报名截止时间")
    max_participants: Optional[int] = Field(default=None, ge=1, le=500, description="最大报名名额")
    reward_points: Optional[int] = Field(default=None, ge=0, le=50, description="奖励积分")
    is_mandatory: Optional[Union[int, bool]] = Field(default=None, description="是否必修")
    cover_tag: Optional[str] = Field(default=None, max_length=40, description="卡片角标")
    description: Optional[str] = Field(default=None, max_length=10000, description="策划方案与议程")


class UpdateActivityStatusRequest(_SanitizedBaseModel):
    activity_status: Optional[str] = Field(default=None, max_length=32, description="目标状态：ENDED / CANCELLED")
    status: Optional[str] = Field(default=None, max_length=32, description="兼容字段：ENDED / CANCELLED")
    target_status: Optional[str] = Field(default=None, max_length=32, description="兼容字段：ENDED / CANCELLED")
    remark: Optional[str] = Field(default=None, max_length=200, description="状态变更说明")


class RegisterActivityRequest(_SanitizedBaseModel):
    remark: Optional[str] = Field(default="", max_length=200, description="报名附言")
    apply_remark: Optional[str] = Field(default=None, max_length=200, description="兼容字段：报名附言")


class CreateCheckinSessionRequest(_SanitizedBaseModel):
    session_title: Optional[str] = Field(default=None, max_length=100, description="签到场次标题")
    checkin_code: Optional[str] = Field(default=None, max_length=20, description="自定义 6 位口令码（留空自动生成）")
    duration_minutes: int = Field(default=45, ge=1, le=10080, description="有效时长（分钟）")
    checkin_method: Optional[str] = Field(default="CODE", max_length=20, description="核验方式：CODE / QR / MANUAL")


class StudentCheckinRequest(_SanitizedBaseModel):
    checkin_code: Optional[str] = Field(default=None, max_length=20, description="6 位现场签到口令码")
    code: Optional[str] = Field(default=None, max_length=20, description="兼容字段：6 位口令码")


class SaveActivitySummaryRequest(_SanitizedBaseModel):
    actual_participants: Optional[int] = Field(default=None, ge=0, le=5000, description="实际到场人数")
    attendance_rate: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=100.0,
        allow_inf_nan=False,
        description="实际出勤率（%）",
    )
    actual_expense: float = Field(
        default=0.0,
        ge=0.0,
        le=1000000.0,
        allow_inf_nan=False,
        description="实际决算支出（元）",
    )
    satisfaction_score: float = Field(
        default=4.9,
        ge=0.0,
        le=5.0,
        allow_inf_nan=False,
        description="满意度均分（5.0制）",
    )
    highlights: str = Field(..., min_length=2, max_length=255, description="核心亮点摘要")
    summary_content: str = Field(..., min_length=2, max_length=20000, description="复盘纪要正文")
    attachment_name: Optional[str] = Field(default=None, max_length=150, description="归档附件名")


class JoinWaitlistRequest(_SanitizedBaseModel):
    queue_note: Optional[str] = Field(default=None, max_length=200, description="候补排队备注")
    note: Optional[str] = Field(default=None, max_length=200, description="兼容字段：候补备注")
    remark: Optional[str] = Field(default=None, max_length=200, description="兼容字段：候补备注")


class ManualAttendanceAdjustRequest(_SanitizedBaseModel):
    attendance_status: str = Field(..., max_length=20, description="考勤状态：PRESENT / LATE / LEAVE / ABSENT")
    remark: Optional[str] = Field(default=None, max_length=180, description="手动补录或结算纠偏原因（不少于 2 字）")
    operator_note: Optional[str] = Field(default=None, max_length=180, description="兼容字段：操作说明")


class ExtendCheckinSessionRequest(_SanitizedBaseModel):
    minutes: int = Field(default=15, ge=5, le=60, description="延长签到有效时长（5~60 分钟，默认 15）")


_ACTIVITY_CATEGORY_CACHE_TTL_SECONDS = 120.0
_activity_category_cache_lock = threading.Lock()
_activity_category_cache_at: Optional[float] = None
_activity_category_cache_rows: Optional[List[Dict[str, Any]]] = None


def _get_cached_activity_categories() -> List[Dict[str, Any]]:
    """进程内 120 秒线程安全缓存活动分类字典表（仅 5 行静态配置），避免列表高频重复查询。"""
    global _activity_category_cache_at, _activity_category_cache_rows
    now = time.monotonic()
    with _activity_category_cache_lock:
        if (
            _activity_category_cache_rows is not None
            and _activity_category_cache_at is not None
            and (now - _activity_category_cache_at) < _ACTIVITY_CATEGORY_CACHE_TTL_SECONDS
        ):
            return [dict(row) for row in _activity_category_cache_rows]

    rows = query_all(
        """
        SELECT category_id, category_name, category_code, default_points, badge_color, sort_order
        FROM activity_category
        ORDER BY sort_order ASC, category_id ASC
        """,
        tag="查询活动分类字典列表（120s 缓存回填）",
    )
    with _activity_category_cache_lock:
        _activity_category_cache_rows = [dict(row) for row in rows]
        _activity_category_cache_at = time.monotonic()
    return [dict(row) for row in rows]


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
    if isinstance(raw_budget_id, bool):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="关联预算 ID 必须为正整数",
        )
    try:
        budget_id_val = int(raw_budget_id)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="关联预算 ID 必须为整数",
        ) from exc
    if budget_id_val <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="关联预算 ID 必须为正整数",
        )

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
    copied["my_checkin_note"] = my_rec.get("operator_note") if my_rec else None
    if mask_code:
        copied["checkin_code"] = None
        copied["demo_code_hint"] = None
    elif copied.get("checkin_code"):
        copied["demo_code_hint"] = f"现场大屏签到口令：{copied['checkin_code']}"
    return copied


def _extract_my_checkin_note(
    act_sessions: List[Dict[str, Any]],
    my_chk_map: Dict[int, Dict[str, Any]],
    active_raw: Optional[Dict[str, Any]],
    latest_raw: Optional[Dict[str, Any]],
) -> Optional[str]:
    for candidate in (active_raw, latest_raw):
        if candidate and int(candidate["session_id"]) in my_chk_map:
            return my_chk_map[int(candidate["session_id"])].get("operator_note")
    for s_row in act_sessions:
        sid_key = int(s_row["session_id"])
        if sid_key in my_chk_map:
            return my_chk_map[sid_key].get("operator_note")
    return None


def _calc_attendance_points(attendance_status: str, reward_points: int) -> int:
    """与 sp_settle_activity_attendance 保持 100% 一致的考勤积分核算规则。"""
    pts = max(0, int(reward_points or 0))
    if pts <= 0:
        return 0
    st = (attendance_status or "").strip().upper()
    if st == "PRESENT":
        return pts
    if st == "LATE":
        return max(pts // 2, 1)
    return 0


def _fetch_waitlist_summary_for_activities(
    activity_ids: List[int],
    student_id: Optional[int],
) -> Tuple[Dict[int, int], Dict[int, Dict[str, Any]]]:
    """单条 SQL 批量查询命中活动的 WAITING 候补人数及当前学生的候补状态与队列排位。"""
    if not activity_ids:
        return {}, {}
    in_placeholders = sql_in_placeholders(len(activity_ids))
    ids_tuple = tuple(activity_ids)
    count_map: Dict[int, int] = {}
    my_wl_map: Dict[int, Dict[str, Any]] = {}
    try:
        if student_id:
            sid_int = int(student_id)
            rows = query_all(
                f"""
                SELECT
                    activity_id,
                    waitlist_id,
                    student_id,
                    waitlist_status,
                    joined_at
                FROM activity_waitlist
                WHERE activity_id IN ({in_placeholders})
                  AND (waitlist_status = 'WAITING' OR student_id = %s)
                ORDER BY activity_id ASC, joined_at ASC, waitlist_id ASC
                """,
                (*ids_tuple, sid_int),
                tag="单次查询命中活动的候补队列并内存聚合人数与本人排位",
            )
            fallback_self_rows: Dict[int, Dict[str, Any]] = {}
            for r in rows:
                aid = int(r["activity_id"])
                st_upper = str(r.get("waitlist_status") or "").upper()
                row_sid = int(r["student_id"])
                if st_upper == "WAITING":
                    pos = count_map.get(aid, 0) + 1
                    count_map[aid] = pos
                    if row_sid == sid_int and aid not in my_wl_map:
                        my_wl_map[aid] = {
                            "waitlist_status": r.get("waitlist_status"),
                            "queue_pos": pos,
                        }
                elif row_sid == sid_int:
                    prev = fallback_self_rows.get(aid)
                    if prev is None or to_int(r.get("waitlist_id")) > to_int(prev.get("waitlist_id")):
                        fallback_self_rows[aid] = r
            for aid, r in fallback_self_rows.items():
                if aid not in my_wl_map:
                    my_wl_map[aid] = {
                        "waitlist_status": r.get("waitlist_status"),
                        "queue_pos": None,
                    }
        else:
            cnt_rows = query_all(
                f"""
                SELECT activity_id, COUNT(*) AS waitlist_count
                FROM activity_waitlist
                WHERE activity_id IN ({in_placeholders})
                  AND waitlist_status = 'WAITING'
                GROUP BY activity_id
                """,
                ids_tuple,
                tag="按命中活动集合统计当前 WAITING 候补队列人数",
            )
            count_map = {int(r["activity_id"]): to_int(r.get("waitlist_count")) for r in cnt_rows}
    except Exception as exc:
        logger.warning("批量查询活动候补队列统计失败，降级为空映射: %s", exc)
        return {}, {}
    return count_map, my_wl_map


def _fetch_waitlist_roster_and_self(
    activity_id: int,
    student_id: Optional[int] = None,
) -> Tuple[List[Dict[str, Any]], Optional[str], Optional[int]]:
    """仅管理角色（班委/教师）可读：单次查询同时返回候补排位名册与本人候补态，省去重复查表。"""
    try:
        if student_id:
            sid_int: Optional[int] = int(student_id)
            rows = query_all(
                """
                SELECT
                    aw.waitlist_id,
                    aw.student_id,
                    aw.waitlist_status,
                    s.student_no,
                    s.real_name,
                    s.real_name AS student_name,
                    s.dorm_room,
                    s.avatar_color,
                    aw.queue_note,
                    aw.joined_at
                FROM activity_waitlist aw
                JOIN student s ON s.student_id = aw.student_id
                WHERE aw.activity_id = %s
                  AND (aw.waitlist_status = 'WAITING' OR aw.student_id = %s)
                ORDER BY aw.joined_at ASC, aw.waitlist_id ASC
                """,
                (activity_id, sid_int),
                tag="管理视角单次查询活动候补排位名册并复用计算本人候补态",
            )
        else:
            sid_int = None
            rows = query_all(
                """
                SELECT
                    aw.waitlist_id,
                    aw.student_id,
                    aw.waitlist_status,
                    s.student_no,
                    s.real_name,
                    s.real_name AS student_name,
                    s.dorm_room,
                    s.avatar_color,
                    aw.queue_note,
                    aw.joined_at
                FROM activity_waitlist aw
                JOIN student s ON s.student_id = aw.student_id
                WHERE aw.activity_id = %s
                  AND aw.waitlist_status = 'WAITING'
                ORDER BY aw.joined_at ASC, aw.waitlist_id ASC
                """,
                (activity_id,),
                tag="管理视角查询活动满员候补排位名册",
            )

        roster: List[Dict[str, Any]] = []
        my_status: Optional[str] = None
        my_pos: Optional[int] = None
        fallback_self_row: Optional[Dict[str, Any]] = None

        for r in rows:
            st_upper = str(r.get("waitlist_status") or "").upper()
            row_sid = int(r["student_id"])
            if st_upper == "WAITING":
                pos = len(roster) + 1
                entry = {
                    "queue_pos": pos,
                    "waitlist_id": r["waitlist_id"],
                    "student_id": r["student_id"],
                    "student_no": r["student_no"],
                    "real_name": r["real_name"],
                    "student_name": r["student_name"],
                    "dorm_room": r["dorm_room"],
                    "avatar_color": r["avatar_color"],
                    "queue_note": r["queue_note"],
                    "joined_at": r["joined_at"],
                }
                roster.append(entry)
                if sid_int is not None and row_sid == sid_int and my_status is None:
                    my_status = r.get("waitlist_status")
                    my_pos = pos
            elif sid_int is not None and row_sid == sid_int:
                if fallback_self_row is None or to_int(r.get("waitlist_id")) > to_int(fallback_self_row.get("waitlist_id")):
                    fallback_self_row = r

        if my_status is None and fallback_self_row is not None:
            my_status = fallback_self_row.get("waitlist_status")
            my_pos = None

        return roster, my_status, my_pos
    except Exception as exc:
        logger.warning("查询活动候补排位名册失败 (activity_id=%s)，降级为空列表: %s", activity_id, exc)
        return [], None, None


def _fetch_waitlist_roster_for_activity(activity_id: int) -> List[Dict[str, Any]]:
    """兼容封装：仅返回 WAITING 候补排位名册。"""
    roster, _, _ = _fetch_waitlist_roster_and_self(activity_id, student_id=None)
    return roster


def _try_promote_waitlist_in_tx(tx: Any, activity_id: int) -> Tuple[Optional[int], Optional[int]]:
    """在同一事务内安全调用 sp_promote_waitlist_safe，遇未安装或异常通过 SAVEPOINT 优雅降级。"""
    sp_name = "sp_waitlist_promote_guard"
    try:
        with tx.cursor() as cur:
            cur.execute(f"SAVEPOINT {sp_name}")
        proc_res = tx.call_proc(
            "sp_promote_waitlist_safe",
            (activity_id,),
            out_count=2,
            tag="SP_PROMOTE_WAITLIST",
        )
        try:
            with tx.cursor() as cur:
                cur.execute(f"RELEASE SAVEPOINT {sp_name}")
        except Exception as exc:
            logger.warning("释放候补递补保存点 %s 失败 (activity_id=%s): %s", sp_name, activity_id, exc)
        out_vals = proc_res.get("out", [None, None]) if isinstance(proc_res, dict) else [None, None]
        promoted_stu = to_int(out_vals[0]) if (len(out_vals) > 0 and out_vals[0] is not None) else None
        promoted_wl = to_int(out_vals[1]) if (len(out_vals) > 1 and out_vals[1] is not None) else None
        return promoted_stu, promoted_wl
    except Exception as exc:
        logger.warning("事务内候补顺位递补失败 (activity_id=%s)，回滚至保存点降级: %s", activity_id, exc)
        try:
            with tx.cursor() as cur:
                cur.execute(f"ROLLBACK TO SAVEPOINT {sp_name}")
                cur.execute(f"RELEASE SAVEPOINT {sp_name}")
        except Exception as rb_exc:
            logger.warning("回滚或释放候补递补保存点 %s 失败 (activity_id=%s): %s", sp_name, activity_id, rb_exc)
        return None, None


def _apply_student_budget_mask(item: Dict[str, Any], is_student_only: bool) -> Dict[str, Any]:
    if is_student_only:
        item["budget_id"] = None
        item["budget_title"] = None
        item["planned_amount"] = None
    return item


@router.get("", summary="获取本班活动列表与分类字典")
def list_activities(
    status_filter: Optional[str] = Query(default=None, alias="status", max_length=32, description="OPEN/FULL/ENDED/CANCELLED"),
    category_id: Optional[int] = Query(default=None, ge=1, le=100000, description="活动分类 ID"),
    keyword: Optional[str] = Query(default=None, max_length=120, description="标题/地点/副标题模糊搜索"),
    limit: int = Query(default=200, ge=1, le=500, description="单页返回条数上限（默认 200 兼容全量视图）"),
    offset: int = Query(default=0, ge=0, le=100000, description="分页偏移量"),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    auto_close_expired_activities_throttled()

    class_id = resolve_user_class_id(user)
    student_id = user.get("student_id")
    is_student_only = str(user.get("role") or "").upper() == "STUDENT"

    categories = _get_cached_activity_categories()

    where_clauses = ["class_id = %s"]
    params: List[Any] = [class_id]

    status_clean = _reject_control_chars(status_filter, "活动状态筛选")
    status_norm = normalize_filter(status_clean)
    if status_norm:
        if status_norm not in _VALID_ACTIVITY_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="活动状态筛选参数不合法，可选值：OPEN / FULL / ENDED / CANCELLED",
            )
        where_clauses.append("activity_status = %s")
        params.append(status_norm)

    if category_id is not None:
        where_clauses.append("category_id = %s")
        params.append(category_id)

    kw_clean = first_non_empty(_reject_control_chars(keyword, "搜索关键词"))
    if kw_clean:
        kw = escape_like_pattern(kw_clean)
        # 2 字符以上安全关键词优先命中 ngram 全文索引 ft_activity_search 再用 LIKE 精筛；单字或特殊符号自动回退 LIKE
        use_fulltext = (
            len(kw_clean) >= 2
            and bool(_FT_SAFE_TOKEN_RE.fullmatch(kw_clean))
            and kw_clean.lower() not in _INNODB_FT_STOPWORDS
        )
        if use_fulltext:
            where_clauses.append(
                "MATCH(title, subtitle, location, description) AGAINST (%s IN BOOLEAN MODE) "
                "AND (title LIKE %s OR COALESCE(subtitle, '') LIKE %s OR location LIKE %s OR COALESCE(cover_tag, '') LIKE %s)"
            )
            params.extend([f'"{kw_clean}"', kw, kw, kw, kw])
        else:
            where_clauses.append(
                "(title LIKE %s OR COALESCE(subtitle, '') LIKE %s OR location LIKE %s OR COALESCE(cover_tag, '') LIKE %s)"
            )
            params.extend([kw, kw, kw, kw])

    where_sql = " AND ".join(where_clauses)
    activities_raw = query_all(
        f"""
        SELECT {_ACTIVITY_OVERVIEW_COLUMNS}, COUNT(*) OVER() AS _total_count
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
        tag="窗口函数查询视图 v_activity_overview 获取本班活动分页列表与总数",
    )

    if activities_raw:
        total_count = to_int(activities_raw[0].get("_total_count"))
        activities = [{k: v for k, v in row.items() if k != "_total_count"} for row in activities_raw]
    elif offset == 0:
        total_count = 0
        activities = []
    else:
        count_row = query_one(
            f"SELECT COUNT(*) AS total FROM activity WHERE {where_sql}",
            tuple(params),
            tag="统计越界分页下符合筛选条件的本班活动总数",
        )
        total_count = to_int(count_row.get("total")) if count_row else 0
        activities = []

    hit_activity_ids: List[int] = [int(a["activity_id"]) for a in activities]
    my_reg_map: Dict[int, Dict[str, Any]] = {}
    my_chk_map: Dict[int, Dict[str, Any]] = {}
    sessions_by_act: Dict[int, List[Dict[str, Any]]] = {}
    summary_by_act: Dict[int, Dict[str, Any]] = {}
    waitlist_count_map: Dict[int, int] = {}
    my_waitlist_map: Dict[int, Dict[str, Any]] = {}

    if hit_activity_ids:
        in_placeholders = sql_in_placeholders(len(hit_activity_ids))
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

        # 教师视角无个人候补状态需求，直接复用 v_activity_overview.waitlist_count 省去 1 次 DB 往返
        if student_id:
            waitlist_count_map, my_waitlist_map = _fetch_waitlist_summary_for_activities(
                hit_activity_ids,
                int(student_id),
            )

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

            session_ids = [int(s["session_id"]) for s in all_sessions]
            if session_ids:
                sess_placeholders = sql_in_placeholders(len(session_ids))
                my_chks = query_all(
                    f"""
                    SELECT session_id, attendance_status, checkin_time,
                           points_awarded, operator_note
                    FROM checkin_record
                    WHERE student_id = %s
                      AND session_id IN ({sess_placeholders})
                    """,
                    (student_id, *session_ids),
                    tag="按命中场次集合单表查询当前登录学生的考勤签到记录映射",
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
        my_wl = my_waitlist_map.get(aid)
        act_sessions = sessions_by_act.get(aid, [])

        active_raw = next((s for s in act_sessions if _is_open_session(s)), None)
        latest_raw = act_sessions[0] if act_sessions else None
        active_session = _decorate_session_for_user(active_raw, my_chk_map, mask_code=is_student_only)
        active_expires_at, active_remaining_seconds = _extract_active_session_countdown(active_session)
        my_checkin_note = _extract_my_checkin_note(act_sessions, my_chk_map, active_raw, latest_raw)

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
            "my_checkin_note": my_checkin_note,
            "waitlist_count": (
                waitlist_count_map.get(aid, 0)
                if student_id
                else to_int(act.get("waitlist_count"), 0)
            ),
            "my_waitlist_status": my_wl["waitlist_status"] if my_wl else None,
            "my_waitlist_position": my_wl["queue_pos"] if my_wl else None,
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
    auto_close_expired_activities_throttled()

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
        f"SELECT {_ACTIVITY_OVERVIEW_COLUMNS}, budget_planned_amount FROM v_activity_overview WHERE activity_id = %s",
        (activity_id,),
        tag="查询视图 v_activity_overview 获取单场活动概况",
    )
    if not activity:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到班级活动记录 (activity_id={activity_id})",
        )
    ensure_same_class(activity.get("class_id"), user, _CROSS_CLASS_FORBIDDEN_MSG)

    view_budget_planned = activity.pop("budget_planned_amount", None)
    planned_amount: Any = None
    if not is_student_only and activity.get("budget_id") is not None:
        if view_budget_planned is not None:
            planned_amount = view_budget_planned
        else:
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
    active_raw = next((s for s in sessions_raw if _is_open_session(s)), None)
    latest_raw = sessions_raw[0] if sessions_raw else None
    active_sess = next((s for s in sessions if _is_open_session(s)), None)
    active_expires_at, active_remaining_seconds = _extract_active_session_countdown(active_sess)
    my_checkin_note = _extract_my_checkin_note(sessions_raw, my_chk_map, active_raw, latest_raw)

    # 隐私不变量：仅 COMMITTEE/TEACHER 可查看全班候补排位名册，且单次查询直接复用计算 waitlist_count 与本人候补态
    if is_student_only:
        wl_count_map, my_wl_map = _fetch_waitlist_summary_for_activities(
            [activity_id],
            int(student_id) if student_id else None,
        )
        waitlist_count = wl_count_map.get(activity_id, 0)
        my_wl = my_wl_map.get(activity_id)
        my_waitlist_status = my_wl["waitlist_status"] if my_wl else None
        my_waitlist_position = my_wl["queue_pos"] if my_wl else None
        waitlist_roster: List[Dict[str, Any]] = []
    else:
        waitlist_roster, my_waitlist_status, my_waitlist_position = _fetch_waitlist_roster_and_self(
            activity_id,
            int(student_id) if student_id else None,
        )
        waitlist_count = len(waitlist_roster)

    activity_enriched = _apply_student_budget_mask(
        {
            **activity,
            "planned_amount": planned_amount,
            "my_reg_status": my_reg_status,
            "my_checkin_note": my_checkin_note,
            "waitlist_count": waitlist_count,
            "my_waitlist_status": my_waitlist_status,
            "my_waitlist_position": my_waitlist_position,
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
        "waitlist_count": waitlist_count,
        "my_waitlist_status": my_waitlist_status,
        "my_waitlist_position": my_waitlist_position,
        "waitlist_roster": waitlist_roster,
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

    promoted_count = 0
    with transaction(tag="TX_UPDATE_ACTIVITY") as tx:
        locked_act = tx.query_one(
            """
            SELECT activity_id, class_id, max_participants, current_participants, activity_status
            FROM activity
            WHERE activity_id = %s
            FOR UPDATE
            """,
            (activity_id,),
            tag="LOCK_ACTIVITY_FOR_UPDATE",
        )
        if not locked_act:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到班级活动 (activity_id={activity_id})",
            )
        ensure_same_class(locked_act.get("class_id"), user, _CROSS_CLASS_FORBIDDEN_MSG)

        old_max_participants = to_int(locked_act.get("max_participants"))
        locked_curr_participants = to_int(locked_act.get("current_participants"))
        if max_participants_val < locked_curr_participants:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"最大报名名额（{max_participants_val}）不能小于当前已报名人数（{locked_curr_participants}）",
            )

        locked_status = str(locked_act.get("activity_status") or "OPEN").upper()
        if locked_status in {"OPEN", "FULL"}:
            new_status = "FULL" if locked_curr_participants >= max_participants_val else "OPEN"
        else:
            new_status = locked_status

        tx.execute_write(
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

        # 活动名额扩容且处于 OPEN/FULL 状态时，按扩容空位数自动顺位递补候补队列
        delta = max_participants_val - old_max_participants
        if delta > 0 and locked_status in {"OPEN", "FULL"}:
            for _ in range(delta):
                promoted_stu, _ = _try_promote_waitlist_in_tx(tx, activity_id)
                if promoted_stu is None:
                    break
                promoted_count += 1

    updated = query_one(
        f"SELECT {_ACTIVITY_OVERVIEW_COLUMNS} FROM v_activity_overview WHERE activity_id = %s",
        (activity_id,),
        tag="回读编辑后的班级活动概况",
    )
    final_status = str(updated.get("activity_status") or new_status) if updated else new_status

    return {
        "activity_id": activity_id,
        "activity_status": final_status,
        "promoted_count": promoted_count,
        "activity": updated,
        "message": (
            f"班级活动《{title}》信息已更新，扩容名额已自动递补 {promoted_count} 位候补同学"
            if promoted_count > 0
            else f"班级活动《{title}》信息已更新"
        ),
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


@router.post("/{activity_id}/cancel", summary="学生取消活动报名并释放名额（满员候补自动递补）")
def cancel_activity_registration(
    activity_id: int,
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    student_id = require_actor_id(user, "student_id", _STUDENT_ID_REQUIRED_MSG)

    waitlist_promoted = False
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

        # 同一事务内安全触发满员候补首位自动递补（严禁对外泄露被递补同学姓名或学号）
        promoted_stu, _ = _try_promote_waitlist_in_tx(tx, activity_id)
        waitlist_promoted = promoted_stu is not None

    updated = _fetch_activity_slot_snapshot(activity_id, "退报后回读活动名额释放结果")
    return {
        "activity_id": activity_id,
        "student_id": student_id,
        "reg_status": "CANCELLED",
        "waitlist_promoted": waitlist_promoted,
        "activity": updated,
        "message": (
            "已取消活动报名，空出名额已自动顺位递补"
            if waitlist_promoted
            else "已取消活动报名，名额已自动释放"
        ),
    }


@router.post("/{activity_id}/waitlist", summary="活动满员时学生加入候补队列")
def join_activity_waitlist(
    activity_id: int,
    body: Optional[JoinWaitlistRequest] = Body(default=None),
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    student_id = require_actor_id(user, "student_id", _STUDENT_ID_REQUIRED_MSG)
    queue_note = (
        first_non_empty(body.queue_note, body.note, body.remark)
        if body is not None
        else ""
    ) or None

    # 锁序不变量：先锁 activity 再锁 activity_waitlist，防止与退报/扩容递补交叉死锁
    with transaction(tag="TX_JOIN_ACTIVITY_WAITLIST") as tx:
        locked_act = tx.query_one(
            """
            SELECT activity_id, class_id, title, activity_status, reg_deadline,
                   max_participants, current_participants,
                   CASE WHEN NOW() > reg_deadline THEN 1 ELSE 0 END AS is_reg_closed
            FROM activity
            WHERE activity_id = %s
            FOR UPDATE
            """,
            (activity_id,),
            tag="LOCK_ACTIVITY_FOR_WAITLIST",
        )
        if not locked_act:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到班级活动 (activity_id={activity_id})",
            )
        ensure_same_class(locked_act.get("class_id"), user, _CROSS_CLASS_FORBIDDEN_MSG)

        act_status = str(locked_act.get("activity_status") or "").upper()
        if act_status == "OPEN":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"活动《{locked_act['title']}》仍有剩余名额，请直接报名而无需候补",
            )
        if act_status != "FULL":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"活动《{locked_act['title']}》当前状态为 {act_status}，不可加入候补队列",
            )
        if to_int(locked_act.get("is_reg_closed")) == 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"活动《{locked_act['title']}》已过报名截止时间，无法加入候补队列",
            )

        existing_reg = tx.query_one(
            """
            SELECT reg_id, reg_status
            FROM activity_registration
            WHERE activity_id = %s AND student_id = %s
            LIMIT 1
            """,
            (activity_id, student_id),
            tag="校验候补学生是否已正式报名该活动",
        )
        if existing_reg and str(existing_reg.get("reg_status") or "").upper() == "REGISTERED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"您已正式报名活动《{locked_act['title']}》，无需重复加入候补队列",
            )

        existing_wl = tx.query_one(
            """
            SELECT waitlist_id, waitlist_status
            FROM activity_waitlist
            WHERE activity_id = %s AND student_id = %s
            LIMIT 1
            FOR UPDATE
            """,
            (activity_id, student_id),
            tag="检查学生是否已有当前活动候补记录",
        )
        if existing_wl:
            curr_wl_status = str(existing_wl.get("waitlist_status") or "").upper()
            if curr_wl_status == "WAITING":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="您已在当前活动的候补队列中，请勿重复提交",
                )
            waitlist_id = int(existing_wl["waitlist_id"])
            tx.execute_write(
                """
                UPDATE activity_waitlist
                SET waitlist_status = 'WAITING',
                    queue_note = %s,
                    joined_at = NOW(),
                    promoted_at = NULL,
                    cancelled_at = NULL
                WHERE waitlist_id = %s
                """,
                (queue_note, waitlist_id),
                tag="REVIVE_ACTIVITY_WAITLIST_RECORD",
            )
        else:
            waitlist_id = tx.execute_write(
                """
                INSERT INTO activity_waitlist (
                    activity_id, student_id, waitlist_status, queue_note, joined_at
                ) VALUES (
                    %s, %s, 'WAITING', %s, NOW()
                )
                """,
                (activity_id, student_id, queue_note),
                tag="INSERT_ACTIVITY_WAITLIST_RECORD",
            )

        pos_row = tx.query_one(
            """
            WITH ranked AS (
                SELECT
                    waitlist_id,
                    ROW_NUMBER() OVER (ORDER BY joined_at ASC, waitlist_id ASC) AS queue_pos,
                    COUNT(*) OVER () AS waitlist_count
                FROM activity_waitlist
                WHERE activity_id = %s
                  AND waitlist_status = 'WAITING'
            )
            SELECT queue_pos, waitlist_count
            FROM ranked
            WHERE waitlist_id = %s
            """,
            (activity_id, waitlist_id),
            tag="计算新入队候补学生的实时排位与队列总人数",
        ) or {}
        queue_position = max(1, to_int(pos_row.get("queue_pos"), 1))
        waitlist_count = max(1, to_int(pos_row.get("waitlist_count"), 1))

    return {
        "waitlist_id": waitlist_id,
        "activity_id": activity_id,
        "student_id": student_id,
        "waitlist_status": "WAITING",
        "queue_position": queue_position,
        "my_waitlist_position": queue_position,
        "waitlist_count": waitlist_count,
        "message": f"已加入《{locked_act['title']}》候补队列，当前排位第 {queue_position} 位",
    }


@router.delete("/{activity_id}/waitlist", summary="学生主动退出活动候补队列")
def leave_activity_waitlist(
    activity_id: int,
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    student_id = require_actor_id(user, "student_id", _STUDENT_ID_REQUIRED_MSG)

    with transaction(tag="TX_LEAVE_ACTIVITY_WAITLIST") as tx:
        locked_act = tx.query_one(
            "SELECT activity_id, class_id, title FROM activity WHERE activity_id = %s FOR UPDATE",
            (activity_id,),
            tag="LOCK_ACTIVITY_FOR_WAITLIST_LEAVE",
        )
        if not locked_act:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到班级活动 (activity_id={activity_id})",
            )
        ensure_same_class(locked_act.get("class_id"), user, _CROSS_CLASS_FORBIDDEN_MSG)

        affected = tx.execute_write(
            """
            UPDATE activity_waitlist
            SET waitlist_status = 'CANCELLED', cancelled_at = NOW()
            WHERE activity_id = %s AND student_id = %s AND waitlist_status = 'WAITING'
            """,
            (activity_id, student_id),
            tag="CANCEL_ACTIVITY_WAITLIST_RECORD",
        )
        if affected == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="未找到您在该活动下排队中的候补记录",
            )

        cnt_row = tx.query_one(
            """
            SELECT COUNT(*) AS cnt
            FROM activity_waitlist
            WHERE activity_id = %s AND waitlist_status = 'WAITING'
            """,
            (activity_id,),
            tag="回读退出候补后的队列剩余人数",
        ) or {}
        waitlist_count = to_int(cnt_row.get("cnt"))

    return {
        "activity_id": activity_id,
        "student_id": student_id,
        "waitlist_status": "CANCELLED",
        "waitlist_count": waitlist_count,
        "message": f"已退出《{locked_act['title']}》的候补队列",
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


@router.patch(
    "/sessions/{session_id}/records/{student_id}",
    summary="班委/教师现场手动点名补录与结算后考勤纠偏",
)
def adjust_session_attendance_record(
    session_id: int,
    student_id: int,
    body: ManualAttendanceAdjustRequest,
    user: Dict[str, Any] = Depends(require_roles("COMMITTEE", "TEACHER")),
) -> Dict[str, Any]:
    new_status = (body.attendance_status or "").strip().upper()
    if new_status not in {"PRESENT", "LATE", "LEAVE", "ABSENT"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="考勤状态必须为 PRESENT（出席）、LATE（迟到）、LEAVE（请假）或 ABSENT（缺勤）",
        )

    raw_reason = first_non_empty(body.remark, body.operator_note)
    if len(raw_reason) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请填写不少于 2 个字的手动点名或考勤纠偏原因",
        )

    operator_label = str(user.get("real_name") or user.get("name") or user.get("role") or "管理员")
    note_text = f"[MANUAL·{operator_label}] {raw_reason}"[:200]

    # 并发锁序不变量：严格按 activity -> checkin_session -> student -> checkin_record 顺序加排他锁
    with transaction(tag="TX_MANUAL_ATTENDANCE_ADJUST") as tx:
        sess_lookup = tx.query_one(
            "SELECT session_id, activity_id FROM checkin_session WHERE session_id = %s",
            (session_id,),
            tag="定位待补录纠偏签到场次所属活动",
        )
        if not sess_lookup:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"签到场次不存在 (session_id={session_id})",
            )
        act_id = int(sess_lookup["activity_id"])

        locked_act = tx.query_one(
            """
            SELECT activity_id, class_id, title, reward_points, activity_status
            FROM activity
            WHERE activity_id = %s
            FOR UPDATE
            """,
            (act_id,),
            tag="LOCK_ACTIVITY_FOR_ATTENDANCE_ADJUST",
        )
        if not locked_act:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"关联班级活动不存在 (activity_id={act_id})",
            )
        ensure_same_class(locked_act.get("class_id"), user, _CROSS_CLASS_FORBIDDEN_MSG)

        locked_sess = tx.query_one(
            """
            SELECT session_id, activity_id, session_title, session_status, checkin_method
            FROM checkin_session
            WHERE session_id = %s
            FOR UPDATE
            """,
            (session_id,),
            tag="LOCK_SESSION_FOR_ATTENDANCE_ADJUST",
        )
        if not locked_sess:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"签到场次不存在 (session_id={session_id})",
            )

        locked_stu = tx.query_one(
            """
            SELECT student_id, class_id, student_no, real_name, activity_points, account_status
            FROM student
            WHERE student_id = %s
            FOR UPDATE
            """,
            (student_id,),
            tag="LOCK_STUDENT_FOR_ATTENDANCE_ADJUST",
        )
        if not locked_stu:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"目标学生不存在 (student_id={student_id})",
            )
        if int(locked_stu["class_id"]) != int(locked_act["class_id"]):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="目标学生不属于该活动所在班级，无法录入或纠偏考勤",
            )

        existing_rec = tx.query_one(
            """
            SELECT checkin_id, attendance_status, checkin_time, points_awarded, operator_note
            FROM checkin_record
            WHERE session_id = %s AND student_id = %s
            FOR UPDATE
            """,
            (session_id, student_id),
            tag="LOCK_CHECKIN_RECORD_FOR_ADJUST",
        )

        is_settled = str(locked_sess.get("session_status") or "").upper() in {"SETTLED", "CLOSED"}
        reward_points = max(0, to_int(locked_act.get("reward_points"), 0))
        old_status = existing_rec["attendance_status"] if existing_rec else None
        old_awarded = to_int(existing_rec.get("points_awarded"), 0) if existing_rec else 0
        old_stu_points = to_int(locked_stu.get("activity_points"), 0)

        if is_settled:
            new_awarded = _calc_attendance_points(new_status, reward_points)
            points_delta = new_awarded - old_awarded
            new_stu_points = max(0, old_stu_points + points_delta)
            actual_delta = new_stu_points - old_stu_points
            if points_delta != 0:
                tx.execute_write(
                    "UPDATE student SET activity_points = %s WHERE student_id = %s",
                    (new_stu_points, student_id),
                    tag="ADJUST_STUDENT_POINTS_ON_SETTLED_CHECKIN",
                )
        else:
            new_awarded = 0
            actual_delta = 0
            new_stu_points = old_stu_points

        is_present_like = new_status in {"PRESENT", "LATE"}
        if existing_rec:
            checkin_id = int(existing_rec["checkin_id"])
            if is_present_like:
                tx.execute_write(
                    """
                    UPDATE checkin_record
                    SET attendance_status = %s,
                        checkin_time = COALESCE(checkin_time, NOW()),
                        points_awarded = %s,
                        operator_note = %s
                    WHERE checkin_id = %s
                    """,
                    (new_status, new_awarded, note_text, checkin_id),
                    tag="MANUAL_UPDATE_CHECKIN_RECORD",
                )
            else:
                tx.execute_write(
                    """
                    UPDATE checkin_record
                    SET attendance_status = %s,
                        checkin_time = NULL,
                        points_awarded = %s,
                        operator_note = %s
                    WHERE checkin_id = %s
                    """,
                    (new_status, new_awarded, note_text, checkin_id),
                    tag="MANUAL_UPDATE_CHECKIN_RECORD",
                )
        else:
            if is_present_like:
                checkin_id = tx.execute_write(
                    """
                    INSERT INTO checkin_record (
                        session_id, student_id, attendance_status,
                        checkin_time, points_awarded, operator_note
                    ) VALUES (
                        %s, %s, %s, NOW(), %s, %s
                    )
                    """,
                    (session_id, student_id, new_status, new_awarded, note_text),
                    tag="MANUAL_INSERT_CHECKIN_RECORD",
                )
            else:
                checkin_id = tx.execute_write(
                    """
                    INSERT INTO checkin_record (
                        session_id, student_id, attendance_status,
                        checkin_time, points_awarded, operator_note
                    ) VALUES (
                        %s, %s, %s, NULL, %s, %s
                    )
                    """,
                    (session_id, student_id, new_status, new_awarded, note_text),
                    tag="MANUAL_INSERT_CHECKIN_RECORD",
                )

    return {
        "checkin_id": checkin_id,
        "session_id": session_id,
        "activity_id": act_id,
        "student_id": student_id,
        "student_no": locked_stu["student_no"],
        "real_name": locked_stu["real_name"],
        "previous_status": old_status,
        "attendance_status": new_status,
        "checkin_method": "MANUAL",
        "points_awarded": new_awarded,
        "points_delta": actual_delta,
        "student_activity_points": new_stu_points,
        "session_status": locked_sess["session_status"],
        "operator_note": note_text,
        "remark": raw_reason,
        "action": "UPDATED" if existing_rec else "INSERTED",
        "message": (
            f"已完成 {locked_stu['real_name']} 的结算后考勤纠偏（{new_status}），积分变动 {actual_delta:+d}"
            if is_settled
            else f"已完成 {locked_stu['real_name']} 的现场手动点名补录（{new_status}）"
        ),
    }


@router.get(
    "/sessions/{session_id}/live-board",
    summary="获取现场签到投屏实时大屏看板数据（仅班委/教师）",
)
def get_session_live_board(
    session_id: int,
    user: Dict[str, Any] = Depends(require_roles("COMMITTEE", "TEACHER")),
) -> Dict[str, Any]:
    sess = query_one(
        """
        SELECT
            cs.session_id,
            cs.activity_id,
            cs.session_title,
            cs.checkin_code,
            cs.session_status,
            cs.valid_from AS opened_at,
            cs.valid_until,
            NOW() AS server_now,
            GREATEST(TIMESTAMPDIFF(SECOND, NOW(), cs.valid_until), 0) AS remaining_seconds,
            a.class_id,
            a.title AS activity_title,
            a.location
        FROM checkin_session cs
        JOIN activity a ON a.activity_id = cs.activity_id
        WHERE cs.session_id = %s
        """,
        (session_id,),
        tag="查询现场签到投屏大屏基础场次信息",
    )
    if not sess:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"签到场次不存在 (session_id={session_id})",
        )
    ensure_same_class(sess.get("class_id"), user, _CROSS_CLASS_FORBIDDEN_MSG)

    act_id = int(sess["activity_id"])
    stats = query_one(
        """
        SELECT
            (SELECT COUNT(*)
               FROM activity_registration
              WHERE activity_id = %s AND reg_status = 'REGISTERED') AS expected_count,
            COALESCE(SUM(CASE WHEN attendance_status = 'PRESENT' THEN 1 ELSE 0 END), 0) AS present_count,
            COALESCE(SUM(CASE WHEN attendance_status = 'LATE' THEN 1 ELSE 0 END), 0) AS late_count,
            COALESCE(SUM(CASE WHEN attendance_status = 'LEAVE' THEN 1 ELSE 0 END), 0) AS leave_count,
            COALESCE(SUM(CASE WHEN attendance_status = 'ABSENT' THEN 1 ELSE 0 END), 0) AS absent_count
        FROM checkin_record
        WHERE session_id = %s
        """,
        (act_id, session_id),
        tag="统计现场签到投屏大屏出勤汇总指标",
    ) or {}

    recent_rows = query_all(
        """
        SELECT
            cr.checkin_id,
            cr.student_id,
            s.real_name,
            RIGHT(s.student_no, 4) AS student_no_last4,
            cr.attendance_status,
            cr.checkin_time
        FROM checkin_record cr
        JOIN student s ON s.student_id = cr.student_id
        WHERE cr.session_id = %s
          AND cr.attendance_status IN ('PRESENT', 'LATE')
        ORDER BY cr.checkin_time DESC, cr.checkin_id DESC
        LIMIT 10
        """,
        (session_id,),
        tag="查询现场签到投屏大屏最近 10 条签到流水",
    )

    expected_count = to_int(stats.get("expected_count"))
    present_count = to_int(stats.get("present_count"))
    late_count = to_int(stats.get("late_count"))
    checked_in_count = present_count + late_count
    checkin_rate = (
        round(min(100.0, checked_in_count * 100.0 / expected_count), 2)
        if expected_count > 0
        else 0.0
    )
    is_active = str(sess.get("session_status") or "").upper() == "ACTIVE"
    remaining_seconds = to_int(sess.get("remaining_seconds")) if is_active else 0

    recent_checkins = [
        {
            "checkin_id": int(r["checkin_id"]),
            "student_id": int(r["student_id"]),
            "real_name": r["real_name"],
            "student_name": r["real_name"],
            "student_no_last4": str(r.get("student_no_last4") or ""),
            "student_no_tail": str(r.get("student_no_last4") or ""),
            "attendance_status": r["attendance_status"],
            "checkin_time": r["checkin_time"],
        }
        for r in recent_rows
    ]

    return {
        "session_id": int(sess["session_id"]),
        "session_title": sess["session_title"],
        "activity_id": act_id,
        "activity_title": sess["activity_title"],
        "location": sess["location"],
        "checkin_code": sess["checkin_code"],
        "session_status": sess["session_status"],
        "opened_at": sess["opened_at"],
        "valid_until": sess["valid_until"],
        "server_now": sess["server_now"],
        "remaining_seconds": remaining_seconds,
        "expected_count": expected_count,
        "present_count": present_count,
        "late_count": late_count,
        "leave_count": to_int(stats.get("leave_count")),
        "absent_count": to_int(stats.get("absent_count")),
        "checked_in_count": checked_in_count,
        "checkin_rate": checkin_rate,
        "recent_checkins": recent_checkins,
    }


@router.patch(
    "/sessions/{session_id}/extend",
    summary="延长进行中签到场次的有效截止时间（仅班委/教师）",
)
def extend_checkin_session(
    session_id: int,
    body: Optional[ExtendCheckinSessionRequest] = Body(default=None),
    user: Dict[str, Any] = Depends(require_roles("COMMITTEE", "TEACHER")),
) -> Dict[str, Any]:
    minutes = int(body.minutes) if body is not None else 15
    if minutes < 5 or minutes > 60:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="签到延长时长必须在 5 至 60 分钟之间",
        )

    with transaction(tag="TX_EXTEND_CHECKIN_SESSION") as tx:
        sess = tx.query_one(
            """
            SELECT cs.session_id, cs.activity_id, cs.session_title,
                   cs.session_status, cs.valid_from, cs.valid_until, a.class_id
            FROM checkin_session cs
            JOIN activity a ON a.activity_id = cs.activity_id
            WHERE cs.session_id = %s
            FOR UPDATE
            """,
            (session_id,),
            tag="LOCK_SESSION_FOR_EXTEND",
        )
        if not sess:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"签到场次不存在 (session_id={session_id})",
            )
        ensure_same_class(sess.get("class_id"), user, _CROSS_CLASS_FORBIDDEN_MSG)

        if str(sess.get("session_status") or "").upper() != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"签到场次「{sess['session_title']}」当前状态为 {sess['session_status']}，仅进行中场次可延时",
            )

        tx.execute_write(
            """
            UPDATE checkin_session
            SET valid_until = DATE_ADD(GREATEST(valid_until, NOW()), INTERVAL %s MINUTE)
            WHERE session_id = %s AND session_status = 'ACTIVE'
            """,
            (minutes, session_id),
            tag="EXTEND_ACTIVE_CHECKIN_SESSION",
        )

        updated = tx.query_one(
            """
            SELECT
                session_id, activity_id, session_title, checkin_code,
                valid_from, valid_until, session_status,
                NOW() AS server_now,
                GREATEST(TIMESTAMPDIFF(SECOND, NOW(), valid_until), 0) AS remaining_seconds
            FROM checkin_session
            WHERE session_id = %s
            """,
            (session_id,),
            tag="回读延时后的签到场次截止时间",
        ) or {}

    return {
        "session_id": session_id,
        "activity_id": to_int(updated.get("activity_id"), to_int(sess.get("activity_id"))),
        "extended_minutes": minutes,
        "valid_until": updated.get("valid_until"),
        "server_now": updated.get("server_now"),
        "remaining_seconds": to_int(updated.get("remaining_seconds")),
        "session_status": updated.get("session_status") or "ACTIVE",
        "session": updated,
        "message": f"签到场次「{sess['session_title']}」有效时长已顺延 {minutes} 分钟",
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
