"""班级日常治理域路由：分级通知督办、请假销假、民主评优投票与班级公告栏。"""

from __future__ import annotations

import hashlib
import math
import random
import re
from datetime import datetime
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple, Union

import pymysql
from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from backend.auth import (
    get_current_user,
    get_optional_user,
    require_committee,
    require_roles,
    require_student_or_committee,
    require_teacher,
)
from backend.db import (
    DatabaseTriggerError,
    execute_write,
    query_all,
    query_one,
    query_scalar,
    sql_trace_list,
    transaction,
)
from backend.utils import (
    ensure_same_class,
    escape_like_pattern,
    first_non_empty,
    normalize_datetime_str,
    normalize_filter,
    parse_approval_decision,
    require_actor_id,
    resolve_user_class_id,
    sql_in_placeholders,
    to_float,
    to_int,
)

require_committee_or_teacher = require_roles("COMMITTEE", "TEACHER")

router = APIRouter(
    prefix="/api/governance",
    tags=["Notices, Leave, Voting & Announcements"],
)

_DEFAULT_TERM_NAME = "2026-2027学年第一学期"
_VALID_NOTICE_LEVELS = frozenset({"NORMAL", "IMPORTANT", "URGENT"})
_VALID_LEAVE_TYPES = frozenset({"SICK", "PERSONAL", "COMPETITION"})
_VALID_LEAVE_STATUSES = frozenset({"PENDING", "APPROVED", "REJECTED", "REPORTED_BACK"})
_VALID_ANNOUNCEMENT_TYPES = frozenset({"RULE", "HONOR", "PUBLICITY", "SUMMARY_BULLETIN"})
_FORBIDDEN_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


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
    _ALLOW_BOOL_FIELDS: ClassVar[frozenset[str]] = frozenset(
        {"require_confirm", "is_pinned", "is_anonymous", "is_featured"}
    )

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

_BALLOT_RECEIPT_SALT = "IEEE202401_BALLOT_SALT_2026"
_BALLOT_RECEIPT_PREFIX = "IEEE-VOTE-"
_QUORUM_THRESHOLD_PCT = 66.7
_FT_SAFE_TOKEN_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9]{2,}$")
_INNODB_FT_STOPWORDS = frozenset({
    "a", "about", "an", "are", "as", "at", "be", "by", "com", "de", "en",
    "for", "from", "how", "i", "in", "is", "it", "la", "of", "on", "or",
    "that", "the", "this", "to", "was", "what", "when", "where", "who",
    "will", "with", "und", "www",
})

_NOTICE_COLUMNS = (
    "notice_id, class_id, publisher_committee_id, publisher_teacher_id, "
    "notice_level, category_tag, title, content, require_confirm, "
    "confirm_deadline, is_pinned, published_at"
)
_NOTICE_SELECT_COLS = ", ".join(f"n.{col.strip()}" for col in _NOTICE_COLUMNS.split(","))

_LEAVE_COLUMNS = (
    "leave_id, student_id, activity_id, reviewer_teacher_id, leave_no, "
    "leave_type, start_time, end_time, destination, emergency_contact, "
    "reason, proof_file_name, approval_status, review_comment, reviewed_at, "
    "report_back_time, return_confirm_by, return_channel, return_note, "
    "leave_hours, created_at"
)
_LEAVE_SELECT_COLS = ", ".join(f"lr.{col.strip()}" for col in _LEAVE_COLUMNS.split(","))

_POLL_COLUMNS = (
    "poll_id, class_id, creator_id, supervisor_teacher_id, poll_title, "
    "term_name, poll_category, award_quota, max_votes_per_student, "
    "is_anonymous, description, start_time, end_time, poll_status"
)
_POLL_SELECT_COLS = ", ".join(f"ap.{col.strip()}" for col in _POLL_COLUMNS.split(","))

_LEADERBOARD_COLUMNS = (
    "poll_id, poll_title, term_name, poll_category, poll_status, "
    "award_quota, max_votes_per_student, start_time, end_time, candidate_id, "
    "student_id, student_no, real_name, political_status, activity_points, "
    "milestone_count, honor_tags, achievement_statement, qualify_status, "
    "review_remark, vote_count, vote_rank, is_within_quota"
)
_LEADERBOARD_SELECT_COLS = ", ".join(f"v.{col.strip()}" for col in _LEADERBOARD_COLUMNS.split(","))

_ANNOUNCEMENT_COLUMNS = (
    "announcement_id, class_id, author_committee_id, announcement_type, "
    "title, summary_excerpt, content, is_featured, view_count, published_at"
)
_ANNOUNCEMENT_SELECT_COLS = ", ".join(f"ca.{col.strip()}" for col in _ANNOUNCEMENT_COLUMNS.split(","))

_ANNOUNCEMENT_SELECT_SQL = f"""
    SELECT
        {_ANNOUNCEMENT_SELECT_COLS},
        stu.real_name AS author_name,
        stu.student_no AS author_student_no,
        stu.avatar_color AS author_avatar_color,
        cm.position_name AS author_position
    FROM class_announcement ca
    JOIN committee_member cm ON cm.committee_id = ca.author_committee_id
    JOIN student stu ON stu.student_id = cm.student_id
"""


def _parse_dt_for_overlap(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(text[:19], fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", ""))
    except ValueError:
        return None


def _load_notice_in_class(
    notice_id: int,
    user: Dict[str, Any],
    *,
    forbidden_detail: str,
    columns: str = "notice_id, class_id, title",
    tag: str = "查询班级通知及归属校验",
) -> Dict[str, Any]:
    row = query_one(f"SELECT {columns} FROM notice WHERE notice_id = %s", (notice_id,), tag=tag)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到班级通知 (notice_id={notice_id})",
        )
    ensure_same_class(row["class_id"], user, forbidden_detail)
    return row


def _load_poll_in_class(
    poll_id: int,
    user: Dict[str, Any],
    *,
    forbidden_detail: str,
    tag: str = "查询评优投票项目及归属校验",
) -> Dict[str, Any]:
    row = query_one(
        "SELECT poll_id, class_id, poll_title, poll_status FROM award_poll WHERE poll_id = %s",
        (poll_id,),
        tag=tag,
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到评优投票项目 (poll_id={poll_id})",
        )
    ensure_same_class(row["class_id"], user, forbidden_detail)
    return row


def _load_announcement_in_class(
    announcement_id: int,
    user: Dict[str, Any],
    *,
    forbidden_detail: str,
    columns: str = "announcement_id, class_id, title",
    tag: str = "查询班级专栏公告及归属校验",
) -> Dict[str, Any]:
    row = query_one(
        f"SELECT {columns} FROM class_announcement WHERE announcement_id = %s",
        (announcement_id,),
        tag=tag,
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到班级公告文章 (announcement_id={announcement_id})",
        )
    ensure_same_class(row["class_id"], user, forbidden_detail)
    return row


class CreateNoticeRequest(_SanitizedBaseModel):
    notice_level: str = Field(default="NORMAL", max_length=20, description="紧急等级：NORMAL / IMPORTANT / URGENT")
    category_tag: str = Field(default="班级事务", max_length=40, description="业务标签")
    title: str = Field(..., min_length=2, max_length=150, description="通知标题")
    content: str = Field(..., min_length=2, max_length=20000, description="通知详细正文内容")
    require_confirm: Union[int, bool] = Field(default=1, description="是否开启必读回执确认：1必读/0普通")
    confirm_deadline: Optional[str] = Field(default=None, max_length=64, description="必读确认截止时间")
    is_pinned: Union[int, bool] = Field(default=0, description="是否置顶展示：1置顶/0常规")


class UpdateNoticeRequest(_SanitizedBaseModel):
    model_config = ConfigDict(extra="ignore")

    notice_level: Optional[str] = Field(default=None, max_length=20, description="紧急等级：NORMAL / IMPORTANT / URGENT")
    category_tag: Optional[str] = Field(default=None, max_length=40, description="业务标签")
    title: Optional[str] = Field(default=None, max_length=150, description="通知标题")
    content: Optional[str] = Field(default=None, max_length=20000, description="通知详细正文内容")
    require_confirm: Optional[Union[int, bool]] = Field(default=None, description="是否开启必读回执确认")
    confirm_deadline: Optional[str] = Field(default=None, max_length=64, description="必读确认截止时间（传空可清除）")
    is_pinned: Optional[Union[int, bool]] = Field(default=None, description="是否置顶展示")


class ConfirmNoticeRequest(_SanitizedBaseModel):
    confirm_remark: Optional[str] = Field(default=None, max_length=150, description="学生回执附言")
    remark: Optional[str] = Field(default=None, max_length=150, description="兼容字段：回执附言")
    device_info: Optional[str] = Field(default="Web端-现代浏览器", max_length=80, description="客户端标识")


class CreateLeaveRequest(_SanitizedBaseModel):
    activity_id: Optional[Union[int, str]] = Field(default=None, description="可选关联免签班级活动 ID")
    leave_type: str = Field(default="PERSONAL", max_length=20, description="请假类别：SICK / PERSONAL / COMPETITION")
    start_time: str = Field(..., max_length=64, description="请假开始时间")
    end_time: str = Field(..., max_length=64, description="请假结束时间")
    destination: str = Field(..., min_length=2, max_length=100, description="请假期间去向地点")
    emergency_contact: str = Field(..., min_length=2, max_length=60, description="紧急联系人及电话")
    reason: str = Field(..., min_length=2, max_length=5000, description="详细请假事由说明")
    proof_file_name: Optional[str] = Field(default=None, max_length=150, description="佐证材料附件名称")


class ReviewLeaveRequest(_SanitizedBaseModel):
    decision: Optional[str] = Field(default=None, max_length=20, description="审批决定：APPROVED / REJECTED")
    approval_status: Optional[str] = Field(default=None, max_length=20, description="兼容字段：APPROVED / REJECTED")
    status: Optional[str] = Field(default=None, max_length=20, description="兼容字段：APPROVED / REJECTED")
    comment: Optional[str] = Field(default="", max_length=255, description="审批教师批注意见")
    review_comment: Optional[str] = Field(default=None, max_length=255, description="兼容字段：批注意见")
    opinion: Optional[str] = Field(default=None, max_length=255, description="兼容字段：批注意见")


class LeaveReportBackPayload(_SanitizedBaseModel):
    model_config = ConfigDict(extra="ignore")

    return_note: Optional[str] = Field(
        default=None,
        max_length=200,
        description="返校销假定位与核验说明（可选）",
    )


class CreatePollRequest(_SanitizedBaseModel):
    poll_title: str = Field(..., min_length=2, max_length=120, description="评优评先项目名称")
    term_name: str = Field(default=_DEFAULT_TERM_NAME, max_length=40, description="所属学年学期")
    poll_category: str = Field(default="校级社会工作标兵", max_length=50, description="奖项类别")
    award_quota: int = Field(default=3, ge=1, le=100, description="本班拟推荐差额当选名额数")
    max_votes_per_student: int = Field(default=3, ge=1, le=100, description="每名学生最多可投选票上限")
    is_anonymous: Union[int, bool] = Field(default=1, description="是否无记名投票：1匿名/0实名")
    description: str = Field(..., min_length=2, max_length=10000, description="评选标准与民主评议说明")
    start_time: Optional[str] = Field(default=None, max_length=64, description="投票开启时间（默认立即开启）")
    end_time: str = Field(..., max_length=64, description="投票截止时间")
    supervisor_teacher_id: Optional[int] = Field(default=1, ge=1, description="全程监督指导教师 ID")


class ApplyCandidateRequest(_SanitizedBaseModel):
    model_config = ConfigDict(extra="ignore")

    milestone_count: int = Field(default=3, ge=0, le=20, description="代表性科研竞赛与班务服务实绩项数（0~20项）")
    honor_tags: str = Field(..., min_length=2, max_length=200, description="代表性竞赛科研与社会工作荣誉标签")
    achievement_statement: str = Field(..., min_length=5, max_length=10000, description="个人竞选陈述与主要先进事迹")


class ReviewCandidateRequest(_SanitizedBaseModel):
    qualify_status: Optional[str] = Field(default=None, max_length=20, description="资格审查结果：QUALIFIED / REJECTED")
    decision: Optional[str] = Field(default=None, max_length=20, description="兼容字段：QUALIFIED / REJECTED")
    status: Optional[str] = Field(default=None, max_length=20, description="兼容字段：QUALIFIED / REJECTED")
    review_remark: Optional[str] = Field(default="", max_length=200, description="资格审查意见")
    comment: Optional[str] = Field(default=None, max_length=200, description="兼容字段：审查意见")
    remark: Optional[str] = Field(default=None, max_length=200, description="兼容字段：审查意见")


class CastVoteRequest(_SanitizedBaseModel):
    voter_comment: Optional[str] = Field(default="", max_length=200, description="匿名民主评议推荐语")
    comment: Optional[str] = Field(default=None, max_length=200, description="兼容字段：推荐语")


class CreateAnnouncementRequest(_SanitizedBaseModel):
    announcement_type: str = Field(
        default="SUMMARY_BULLETIN",
        max_length=32,
        description="公告栏目：RULE / HONOR / PUBLICITY / SUMMARY_BULLETIN",
    )
    title: str = Field(..., min_length=2, max_length=150, description="公告文章正式标题")
    summary_excerpt: Optional[str] = Field(default=None, max_length=300, description="公告卡片导读摘要")
    content: str = Field(..., min_length=5, max_length=50000, description="公告完整正文内容（Markdown 格式）")
    is_featured: Union[int, bool] = Field(default=0, description="是否精选头条展示：1精选/0常规")


class UpdateAnnouncementRequest(_SanitizedBaseModel):
    model_config = ConfigDict(extra="ignore")

    announcement_type: Optional[str] = Field(
        default=None,
        max_length=32,
        description="公告栏目：RULE / HONOR / PUBLICITY / SUMMARY_BULLETIN",
    )
    title: Optional[str] = Field(default=None, max_length=150, description="公告文章正式标题")
    summary_excerpt: Optional[str] = Field(default=None, max_length=300, description="公告卡片导读摘要")
    content: Optional[str] = Field(default=None, max_length=50000, description="公告完整正文内容（Markdown 格式）")
    is_featured: Optional[Union[int, bool]] = Field(default=None, description="是否精选头条展示")


@router.get("/notices")
def list_notices(
    notice_level: Optional[str] = Query(default=None, max_length=32, description="按紧急等级筛选：NORMAL/IMPORTANT/URGENT"),
    level: Optional[str] = Query(default=None, max_length=32, description="兼容参数：按紧急等级筛选"),
    category_tag: Optional[str] = Query(default=None, max_length=60, description="按分类标签筛选"),
    category: Optional[str] = Query(default=None, max_length=60, description="兼容参数：按分类标签筛选"),
    keyword: Optional[str] = Query(default=None, max_length=120, description="按标题、正文或标签关键词搜索"),
    limit: Optional[int] = Query(default=None, ge=1, le=200, description="可选分页每页条数"),
    offset: int = Query(default=0, ge=0, le=100000, description="可选分页偏移量"),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    class_id = resolve_user_class_id(user)
    is_student_viewer = str(user.get("role") or "").upper() == "STUDENT"
    student_id = user.get("student_id")

    level_raw = first_non_empty(
        _reject_control_chars(notice_level, "通知等级筛选"),
        _reject_control_chars(level, "通知等级筛选"),
    )
    level_val = normalize_filter(level_raw, uppercase=True)
    if level_val and level_val not in _VALID_NOTICE_LEVELS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="通知紧急等级筛选参数不合法，可选值：NORMAL / IMPORTANT / URGENT",
        )
    tag_val = normalize_filter(
        first_non_empty(
            _reject_control_chars(category_tag, "通知分类标签"),
            _reject_control_chars(category, "通知分类标签"),
        ),
        uppercase=False,
    )
    kw_val = first_non_empty(_reject_control_chars(keyword, "通知搜索关键词"))
    kw_like = escape_like_pattern(kw_val) if kw_val else None

    cte_where_clauses = ["n.class_id = %s"]
    cte_where_params: List[Any] = [class_id]
    if level_val:
        cte_where_clauses.append("n.notice_level = %s")
        cte_where_params.append(level_val)
    if tag_val:
        cte_where_clauses.append("n.category_tag = %s")
        cte_where_params.append(tag_val)
    if kw_val and kw_like:
        # 2 字符以上安全关键词优先命中 ngram 全文索引 ft_notice_search 再用 LIKE 精筛；单字或特殊符号自动回退 LIKE
        use_fulltext = (
            len(kw_val) >= 2
            and bool(_FT_SAFE_TOKEN_RE.fullmatch(kw_val))
            and kw_val.lower() not in _INNODB_FT_STOPWORDS
        )
        if use_fulltext:
            cte_where_clauses.append(
                "MATCH(n.title, n.content, n.category_tag) AGAINST (%s IN BOOLEAN MODE) "
                "AND (n.title LIKE %s OR n.content LIKE %s OR n.category_tag LIKE %s)"
            )
            cte_where_params.extend([f'"{kw_val}"', kw_like, kw_like, kw_like])
        else:
            cte_where_clauses.append("(n.title LIKE %s OR n.content LIKE %s OR n.category_tag LIKE %s)")
            cte_where_params.extend([kw_like, kw_like, kw_like])

    where_sql = " AND ".join(cte_where_clauses)
    pagination_sql = ""
    params: List[Any] = list(cte_where_params)
    if limit is not None:
        pagination_sql = "LIMIT %s OFFSET %s"
        params.extend([limit, offset])

    params.append(student_id or 0)

    total_students: Optional[int] = None
    # RBAC 隔离：普通学生视角完全跳过全班已读聚合，仅联表查询本人回执；管理端通过 paged_notices CTE 先分页再统计
    if is_student_viewer:
        stats_select_sql = ""
        stats_join_sql = ""
    else:
        total_students = to_int(
            query_scalar(
                "SELECT COUNT(*) AS cnt FROM student WHERE class_id = %s AND account_status = 'ACTIVE'",
                (class_id,),
                default=32,
                tag="统计全班应读在籍学生总人数",
            ),
            32,
        )
        stats_select_sql = """
            COALESCE(nr_agg.read_count, 0) AS read_count,
            COALESCE(nr_agg.active_read_count, 0) AS active_read_count,
        """
        stats_join_sql = """
            LEFT JOIN (
                SELECT
                    nr.notice_id,
                    COUNT(*) AS read_count,
                    COUNT(CASE WHEN s.class_id = %s AND s.account_status = 'ACTIVE' THEN 1 END) AS active_read_count
                FROM paged_notices pn
                JOIN notice_read nr ON nr.notice_id = pn.notice_id
                JOIN student s ON s.student_id = nr.student_id
                GROUP BY nr.notice_id
            ) nr_agg ON nr_agg.notice_id = n.notice_id
        """
        params.append(class_id)

    rows = query_all(
        f"""
        WITH paged_notices AS (
            SELECT
                {_NOTICE_SELECT_COLS}
            FROM notice n
            WHERE {where_sql}
            ORDER BY n.is_pinned DESC, n.published_at DESC, n.notice_id DESC
            {pagination_sql}
        )
        SELECT
            {_NOTICE_SELECT_COLS},
            COALESCE(t.real_name, cstu.real_name) AS publisher_name,
            COALESCE(t.title_name, cm.position_name) AS publisher_role,
            COALESCE(
                CONCAT(t.real_name, '（', t.title_name, '）'),
                CONCAT(cstu.real_name, '（', cm.position_name, '）')
            ) AS publisher_display_name,
            CASE WHEN n.publisher_teacher_id IS NOT NULL THEN 'TEACHER' ELSE 'COMMITTEE' END AS publisher_type,
            {stats_select_sql}
            my_nr.read_time AS my_read_time,
            my_nr.confirm_remark AS my_confirm_remark,
            CASE
                WHEN n.confirm_deadline IS NOT NULL AND NOW() > n.confirm_deadline THEN 1
                ELSE 0
            END AS is_overdue
        FROM paged_notices n
        LEFT JOIN committee_member cm ON cm.committee_id = n.publisher_committee_id
        LEFT JOIN student cstu ON cstu.student_id = cm.student_id
        LEFT JOIN teacher t ON t.teacher_id = n.publisher_teacher_id
        LEFT JOIN notice_read my_nr
            ON my_nr.notice_id = n.notice_id AND my_nr.student_id = %s
        {stats_join_sql}
        ORDER BY n.is_pinned DESC, n.published_at DESC, n.notice_id DESC
        """,
        tuple(params),
        tag=(
            "CTE 分页查询分级通知主列表及个人阅读回执状态"
            if is_student_viewer
            else "CTE 先分页再聚合查询分级通知主列表及全班回执确认率"
        ),
    )

    notices: List[Dict[str, Any]] = []
    base_total = to_int(total_students, 0)
    for r in rows:
        item = dict(r)
        active_read_cnt = to_int(item.pop("active_read_count", 0), 0)
        is_confirmed = bool(item.get("my_read_time"))
        if is_student_viewer:
            notices.append(
                {
                    **item,
                    "total_target_count": None,
                    "read_count": None,
                    "unread_count": None,
                    "read_rate_pct": None,
                    "is_confirmed": is_confirmed,
                }
            )
        else:
            read_cnt = to_int(item.get("read_count"), 0)
            target_cnt = max(base_total, read_cnt)
            rate_pct = min(round(active_read_cnt * 100.0 / base_total, 2), 100.0) if base_total > 0 else 0.0
            notices.append(
                {
                    **item,
                    "total_target_count": target_cnt,
                    "read_count": read_cnt,
                    "unread_count": max(0, target_cnt - read_cnt),
                    "read_rate_pct": rate_pct,
                    "is_confirmed": is_confirmed,
                }
            )

    return {
        "notices": notices,
        "total_target_count": None if is_student_viewer else total_students,
    }


@router.post("/notices")
def create_notice(
    body: CreateNoticeRequest,
    user: Dict[str, Any] = Depends(require_committee_or_teacher),
) -> Dict[str, Any]:
    class_id = resolve_user_class_id(user)
    role = str(user.get("role") or "").upper()

    pub_committee_id: Optional[int] = None
    pub_teacher_id: Optional[int] = None
    if role == "TEACHER":
        pub_teacher_id = require_actor_id(user, "teacher_id", "当前账号未绑定指导教师身份，无法发布通知")
    else:
        pub_committee_id = require_actor_id(user, "committee_id", "当前账号未绑定在任班委身份，无法发布通知")

    title = body.title.strip()
    content = body.content.strip()
    if len(title) < 2 or len(content) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="通知标题与正文内容不能为空")

    level = first_non_empty(body.notice_level, default="NORMAL").upper()
    if level not in _VALID_NOTICE_LEVELS:
        level = "NORMAL"

    deadline_str = (
        normalize_datetime_str(body.confirm_deadline, "必读确认截止时间", default_end_of_day=True)
        if body.confirm_deadline
        else None
    )

    new_id = execute_write(
        """
        INSERT INTO notice (
            class_id, publisher_committee_id, publisher_teacher_id,
            notice_level, category_tag, title, content,
            require_confirm, confirm_deadline, is_pinned
        ) VALUES (
            %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s
        )
        """,
        (
            class_id,
            pub_committee_id,
            pub_teacher_id,
            level,
            first_non_empty(body.category_tag, default="班级事务"),
            title,
            content,
            1 if body.require_confirm else 0,
            deadline_str,
            1 if body.is_pinned else 0,
        ),
        tag="INSERT_CLASS_NOTICE",
    )

    return {"notice_id": new_id, "message": "班级通知发布成功"}


@router.put("/notices/{notice_id}")
def update_notice(
    notice_id: int,
    body: UpdateNoticeRequest,
    user: Dict[str, Any] = Depends(require_committee_or_teacher),
) -> Dict[str, Any]:
    user_class_id = resolve_user_class_id(user)
    notice_row = _load_notice_in_class(
        notice_id,
        user,
        forbidden_detail="RBAC 权限拦截：不可跨班级修改其他年级的班级通知",
        columns=_NOTICE_COLUMNS,
        tag="查询待修改的班级通知",
    )

    new_title = body.title.strip() if body.title is not None else str(notice_row["title"])
    new_content = body.content.strip() if body.content is not None else str(notice_row["content"])
    if len(new_title) < 2 or len(new_content) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="通知标题与正文内容长度不能少于 2 个字符",
        )

    if body.notice_level is not None:
        new_level = first_non_empty(body.notice_level, default="NORMAL").upper()
        if new_level not in _VALID_NOTICE_LEVELS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="通知紧急等级必须为 NORMAL / IMPORTANT / URGENT 之一",
            )
    else:
        new_level = str(notice_row.get("notice_level") or "NORMAL")

    default_tag = str(notice_row.get("category_tag") or "班级事务")
    new_tag = first_non_empty(body.category_tag, default=default_tag) if body.category_tag is not None else default_tag
    new_req_confirm = (1 if body.require_confirm else 0) if body.require_confirm is not None else to_int(notice_row.get("require_confirm"))
    new_is_pinned = (1 if body.is_pinned else 0) if body.is_pinned is not None else to_int(notice_row.get("is_pinned"))

    if "confirm_deadline" in body.model_fields_set:
        raw_dl = first_non_empty(body.confirm_deadline)
        new_deadline = normalize_datetime_str(raw_dl, "必读确认截止时间", default_end_of_day=True) if raw_dl else None
    else:
        new_deadline = notice_row.get("confirm_deadline")

    execute_write(
        """
        UPDATE notice
        SET notice_level = %s,
            category_tag = %s,
            title = %s,
            content = %s,
            require_confirm = %s,
            confirm_deadline = %s,
            is_pinned = %s
        WHERE notice_id = %s AND class_id = %s
        """,
        (
            new_level,
            new_tag,
            new_title,
            new_content,
            new_req_confirm,
            new_deadline,
            new_is_pinned,
            notice_id,
            user_class_id,
        ),
        tag="UPDATE_CLASS_NOTICE",
    )

    updated_notice = query_one(
        f"SELECT {_NOTICE_COLUMNS} FROM notice WHERE notice_id = %s",
        (notice_id,),
        tag="回读已更新的班级通知",
    )
    return {"notice_id": notice_id, "notice": updated_notice, "message": "班级通知已更新"}


@router.delete("/notices/{notice_id}")
def delete_notice(
    notice_id: int,
    user: Dict[str, Any] = Depends(require_committee_or_teacher),
) -> Dict[str, Any]:
    user_class_id = resolve_user_class_id(user)
    notice_row = _load_notice_in_class(
        notice_id,
        user,
        forbidden_detail="RBAC 权限拦截：不可跨班级删除其他年级的班级通知",
        tag="查询待删除的班级通知",
    )
    execute_write(
        "DELETE FROM notice WHERE notice_id = %s AND class_id = %s",
        (notice_id, user_class_id),
        tag="DELETE_CLASS_NOTICE",
    )
    return {
        "notice_id": notice_id,
        "deleted": True,
        "message": f"已删除班级通知《{notice_row['title']}》",
    }


@router.post("/notices/{notice_id}/confirm")
def confirm_notice_receipt(
    notice_id: int,
    body: Optional[ConfirmNoticeRequest] = Body(default=None),
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    student_id = require_actor_id(user, "student_id")
    notice_row = _load_notice_in_class(
        notice_id,
        user,
        forbidden_detail="RBAC 权限拦截：不可确认其他班级的通知回执",
        tag="校验待确认回执的通知是否存在",
    )

    remark = (
        first_non_empty(body.confirm_remark, body.remark, default="已认真阅读并知悉通知要求")
        if body is not None
        else "已认真阅读并知悉通知要求"
    )
    device = (
        first_non_empty(body.device_info, default="Web端-桌面浏览器")
        if body is not None
        else "Web端-桌面浏览器"
    )

    execute_write(
        """
        INSERT INTO notice_read (notice_id, student_id, read_time, confirm_remark, device_info)
        VALUES (%s, %s, NOW(), %s, %s)
        ON DUPLICATE KEY UPDATE
            confirm_remark = VALUES(confirm_remark),
            device_info = VALUES(device_info)
        """,
        (notice_id, student_id, remark, device),
        tag="CONFIRM_NOTICE_RECEIPT",
    )

    return {
        "notice_id": notice_id,
        "student_id": student_id,
        "confirm_remark": remark,
        "message": f"已确认阅读《{notice_row['title']}》并登记实名回执",
    }


@router.get("/notices/{notice_id}/unread")
def get_notice_unread_and_read_roster(
    notice_id: int,
    user: Dict[str, Any] = Depends(require_committee_or_teacher),
) -> Dict[str, Any]:
    notice_row = _load_notice_in_class(
        notice_id,
        user,
        forbidden_detail="RBAC 权限拦截：不可跨班级查看其他年级的未读督办名单",
        columns=f"{_NOTICE_COLUMNS}, fn_notice_confirm_rate(notice_id) AS read_rate_pct",
        tag="查询通知详情并调用 fn_notice_confirm_rate 核算回执率",
    )

    unread_students = query_all(
        """
        SELECT
            notice_id,
            student_id,
            student_no,
            real_name,
            real_name AS student_name,
            gender,
            dorm_room,
            phone,
            email,
            confirm_deadline,
            is_overdue
        FROM v_notice_unread_tracker
        WHERE notice_id = %s
        ORDER BY student_no ASC
        """,
        (notice_id,),
        tag="查询视图 v_notice_unread_tracker 精准追踪未读学生名单",
    )

    read_records = query_all(
        """
        SELECT
            nr.notice_id,
            nr.student_id,
            nr.read_time,
            nr.confirm_remark,
            nr.device_info,
            s.student_no,
            s.real_name,
            s.real_name AS student_name,
            s.dorm_room,
            s.avatar_color,
            cm.position_name
        FROM notice_read nr
        JOIN student s ON s.student_id = nr.student_id
        LEFT JOIN committee_member cm
            ON cm.student_id = s.student_id AND cm.is_active = 1
        WHERE nr.notice_id = %s
        ORDER BY nr.read_time DESC, s.student_no ASC
        """,
        (notice_id,),
        tag="联表查询已完成通知确认的回执名单",
    )

    return {
        "notice": notice_row,
        "unread_students": unread_students,
        "read_records": read_records,
        "unread_count": len(unread_students),
        "read_count": len(read_records),
    }


@router.get("/followup-digest")
def get_followup_digest(
    user: Dict[str, Any] = Depends(require_committee_or_teacher),
) -> Dict[str, Any]:
    class_id = resolve_user_class_id(user)

    latest_batch = query_one(
        """
        SELECT fcb.batch_id, fcb.batch_title, fcb.amount_per_student
        FROM fee_collection_batch fcb
        JOIN class_fund_account cfa ON cfa.account_id = fcb.account_id
        WHERE cfa.class_id = %s AND fcb.batch_status = 'COLLECTING'
        ORDER BY fcb.created_at DESC, fcb.batch_id DESC
        LIMIT 1
        """,
        (class_id,),
        tag="查询本班最新进行中的班费收缴批次",
    )

    unpaid_fees: List[Dict[str, Any]] = []
    if latest_batch:
        batch_id = to_int(latest_batch["batch_id"])
        batch_title = latest_batch["batch_title"]
        batch_amount = to_float(latest_batch.get("amount_per_student"), 0.0, 2)
        unpaid_rows = query_all(
            """
            SELECT
                s.student_id,
                s.student_no,
                s.real_name AS student_name,
                s.dorm_room,
                GREATEST(%s - COALESCE(fp.paid_amount, 0), 0) AS amount_due
            FROM fee_payment fp
            JOIN student s ON s.student_id = fp.student_id
            WHERE fp.batch_id = %s
              AND fp.pay_status = 'UNPAID'
              AND s.account_status = 'ACTIVE'
            ORDER BY s.student_no ASC
            """,
            (batch_amount, batch_id),
            tag="查询最新班费收缴批次未缴学生督办名单",
        )
        unpaid_fees = [
            {
                "student_id": to_int(r["student_id"]),
                "student_no": r["student_no"],
                "student_name": r["student_name"],
                "dorm_room": r.get("dorm_room"),
                "amount_due": to_float(r.get("amount_due"), 0.0),
                "batch_id": batch_id,
                "batch_title": batch_title,
            }
            for r in unpaid_rows
        ]

    unread_rows = query_all(
        """
        SELECT
            notice_id,
            title,
            confirm_deadline,
            student_id,
            student_no,
            real_name AS student_name,
            dorm_room
        FROM v_notice_unread_tracker
        WHERE class_id = %s
        ORDER BY published_at DESC, notice_id DESC, student_no ASC
        """,
        (class_id,),
        tag="查询视图 v_notice_unread_tracker 汇总本班必读通知未读督办清单",
    )

    notices_map: Dict[int, Dict[str, Any]] = {}
    for r in unread_rows:
        nid = to_int(r["notice_id"])
        bucket = notices_map.get(nid)
        if bucket is None:
            bucket = {
                "notice_id": nid,
                "title": r["title"],
                "confirm_deadline": r.get("confirm_deadline"),
                "unread_count": 0,
                "unread_students": [],
            }
            notices_map[nid] = bucket
        bucket["unread_students"].append(
            {
                "student_id": to_int(r["student_id"]),
                "student_no": r["student_no"],
                "student_name": r["student_name"],
                "dorm_room": r.get("dorm_room"),
            }
        )
        bucket["unread_count"] = len(bucket["unread_students"])

    return {
        "class_id": class_id,
        "unpaid_fees": unpaid_fees,
        "unread_notices": list(notices_map.values()),
    }


@router.get("/leaves")
def list_leave_requests(
    mine_only: Optional[int] = Query(default=0, ge=0, le=1, description="是否仅看本人请假单：1是/0否"),
    status_filter: Optional[str] = Query(
        default=None,
        alias="status",
        max_length=32,
        description="按状态筛选：PENDING/APPROVED/REJECTED/REPORTED_BACK",
    ),
    overdue_only: bool = Query(default=False, description="是否仅筛选逾期未销假请假单"),
    limit: Optional[int] = Query(default=None, ge=1, le=500, description="可选分页每页条数"),
    offset: int = Query(default=0, ge=0, le=100000, description="可选分页偏移量"),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    class_id = resolve_user_class_id(user)
    role = str(user.get("role") or "").upper()
    teacher_role_type = str(user.get("role_type") or "").upper()
    is_academic_advisor = role == "TEACHER" and teacher_role_type == "ACADEMIC_ADVISOR"

    # RBAC 权限范围：
    # - STUDENT / COMMITTEE：严格限定本人请假单
    # - 学术导师（ACADEMIC_ADVISOR）：按名下跨三届指导学生范围（s.mentor_teacher_id）
    # - 辅导员 / 班主任：按当前班级上下文（s.class_id）
    if role in {"STUDENT", "COMMITTEE"}:
        student_id = require_actor_id(user, "student_id", "当前账号未绑定学生学籍身份，无法查询个人请假单")
        scope_clauses = ["s.class_id = %s", "lr.student_id = %s"]
        scope_params: List[Any] = [class_id, student_id]
    elif role == "TEACHER":
        if is_academic_advisor:
            advisor_tid = require_actor_id(user, "teacher_id", "当前账号未绑定学业导师身份，无法查询请假记录")
            scope_clauses = ["s.mentor_teacher_id = %s"]
            scope_params = [advisor_tid]
        else:
            scope_clauses = ["s.class_id = %s"]
            scope_params = [class_id]
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="RBAC 权限拦截：当前身份无法查询请假记录")

    scope_where_sql = " AND ".join(scope_clauses)
    where_clauses = list(scope_clauses)
    params: List[Any] = list(scope_params)

    status_val = normalize_filter(_reject_control_chars(status_filter, "请假状态筛选"), uppercase=True)
    if status_val:
        if status_val not in _VALID_LEAVE_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="请假状态筛选参数不合法，可选值：PENDING / APPROVED / REJECTED / REPORTED_BACK",
            )
        where_clauses.append("lr.approval_status = %s")
        params.append(status_val)

    if overdue_only:
        where_clauses.append("lr.approval_status = 'APPROVED' AND lr.end_time < NOW()")

    where_sql = " AND ".join(where_clauses)
    pagination_sql = ""
    if limit is not None:
        pagination_sql = "LIMIT %s OFFSET %s"
        params.extend([limit, offset])
    viewer_tid = to_int(user.get("teacher_id")) if user.get("teacher_id") else None
    leaves_raw = query_all(
        f"""
        SELECT
            {_LEAVE_SELECT_COLS},
            s.class_id AS student_class_id,
            s.student_no,
            s.real_name,
            s.real_name AS student_name,
            s.gender,
            s.dorm_room,
            s.phone AS student_phone,
            s.avatar_color,
            s.mentor_teacher_id,
            s.mentor_remark,
            mt.real_name AS mentor_name,
            mt.title_name AS mentor_title,
            cm.position_name AS student_position,
            a.title AS activity_title,
            a.start_time AS activity_start_time,
            a.activity_status,
            t.real_name AS reviewer_name,
            t.real_name AS reviewer_teacher_name,
            t.title_name AS reviewer_title,
            tc.real_name AS return_confirm_teacher_name,
            CASE
                WHEN lr.approval_status = 'APPROVED' AND lr.end_time < NOW() THEN 1
                ELSE 0
            END AS is_overdue_report_back,
            CASE
                WHEN lr.approval_status = 'APPROVED' AND lr.end_time < NOW()
                    THEN ROUND(TIMESTAMPDIFF(SECOND, lr.end_time, NOW()) / 3600.0, 1)
                ELSE 0.0
            END AS overdue_hours
        FROM leave_request lr
        JOIN student s ON s.student_id = lr.student_id
        LEFT JOIN teacher mt ON mt.teacher_id = s.mentor_teacher_id
        LEFT JOIN committee_member cm
            ON cm.student_id = s.student_id AND cm.is_active = 1
        LEFT JOIN activity a ON a.activity_id = lr.activity_id
        LEFT JOIN teacher t ON t.teacher_id = lr.reviewer_teacher_id
        LEFT JOIN teacher tc ON tc.teacher_id = lr.return_confirm_by
        WHERE {where_sql}
        ORDER BY
            CASE lr.approval_status
                WHEN 'PENDING' THEN 0
                WHEN 'APPROVED' THEN 1
                WHEN 'REPORTED_BACK' THEN 2
                ELSE 3
            END,
            lr.created_at DESC,
            lr.leave_id DESC
        {pagination_sql}
        """,
        tuple(params),
        tag="联表查询学生请假与双通道销假工作流列表（含逾期预警与学业导师关联）",
    )

    parsed_leaves: List[Tuple[Dict[str, Any], Optional[datetime], Optional[datetime]]] = []
    min_lv_start: Optional[datetime] = None
    max_lv_end: Optional[datetime] = None
    mentee_class_ids: List[int] = []
    seen_mentee_cids = set()
    for row in leaves_raw:
        lv_start = _parse_dt_for_overlap(row.get("start_time"))
        lv_end = _parse_dt_for_overlap(row.get("end_time"))
        parsed_leaves.append((row, lv_start, lv_end))
        if lv_start is not None and lv_end is not None:
            if min_lv_start is None or lv_start < min_lv_start:
                min_lv_start = lv_start
            if max_lv_end is None or lv_end > max_lv_end:
                max_lv_end = lv_end
        row_cid = row.get("student_class_id")
        if row_cid is not None:
            cid_int = to_int(row_cid)
            if cid_int not in seen_mentee_cids:
                seen_mentee_cids.add(cid_int)
                mentee_class_ids.append(cid_int)

    # 严格走复合索引 idx_activity_class_status_time (class_id, activity_status, start_time DESC)
    # 仅检查与请假时间窗相交的活跃活动（OPEN / FULL），跳过历史 ENDED 活动冗余扫描
    if role == "TEACHER":
        if min_lv_start is not None and max_lv_end is not None:
            if is_academic_advisor and mentee_class_ids:
                cid_placeholders = sql_in_placeholders(len(mentee_class_ids))
                conflict_source_activities = query_all(
                    f"""
                    SELECT
                        activity_id,
                        class_id,
                        title,
                        start_time,
                        end_time,
                        location,
                        activity_status,
                        is_mandatory
                    FROM activity
                    WHERE class_id IN ({cid_placeholders})
                      AND activity_status IN ('OPEN', 'FULL')
                      AND start_time <= %s
                      AND end_time >= %s
                    ORDER BY start_time ASC, activity_id DESC
                    """,
                    (
                        *mentee_class_ids,
                        max_lv_end.strftime("%Y-%m-%d %H:%M:%S"),
                        min_lv_start.strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                    tag="按跨年级导生请假时间窗走复合索引 idx_activity_class_status_time 匹配活跃冲突活动",
                )
            else:
                conflict_source_activities = query_all(
                    """
                    SELECT
                        activity_id,
                        class_id,
                        title,
                        start_time,
                        end_time,
                        location,
                        activity_status,
                        is_mandatory
                    FROM activity
                    WHERE class_id = %s
                      AND activity_status IN ('OPEN', 'FULL')
                      AND start_time <= %s
                      AND end_time >= %s
                    ORDER BY start_time ASC, activity_id DESC
                    """,
                    (
                        class_id,
                        max_lv_end.strftime("%Y-%m-%d %H:%M:%S"),
                        min_lv_start.strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                    tag="按请假时间窗走复合索引 idx_activity_class_status_time 匹配活跃冲突活动",
                )
        else:
            conflict_source_activities = []
        open_activities = conflict_source_activities
    else:
        open_activities = query_all(
            """
            SELECT
                activity_id,
                class_id,
                title,
                start_time,
                end_time,
                location,
                activity_status,
                is_mandatory
            FROM activity
            WHERE class_id = %s
              AND activity_status IN ('OPEN', 'FULL')
            ORDER BY start_time ASC, activity_id DESC
            """,
            (class_id,),
            tag="走复合索引 idx_activity_class_status_time 查询本班活跃活动供免签关联与冲突检测",
        )
        conflict_source_activities = open_activities if (min_lv_start is not None and max_lv_end is not None) else []

    parsed_activities: List[Tuple[Dict[str, Any], int, datetime, datetime]] = []
    if conflict_source_activities and min_lv_start is not None and max_lv_end is not None:
        for act in conflict_source_activities:
            act_start = _parse_dt_for_overlap(act.get("start_time"))
            act_end = _parse_dt_for_overlap(act.get("end_time"))
            if act_start is None or act_end is None:
                continue
            if act_start > max_lv_end or act_end < min_lv_start:
                continue
            parsed_activities.append(
                (
                    {
                        "activity_id": to_int(act["activity_id"]),
                        "title": act["title"],
                        "start_time": act["start_time"],
                        "end_time": act["end_time"],
                        "location": act.get("location"),
                    },
                    to_int(act.get("class_id"), class_id),
                    act_start,
                    act_end,
                )
            )

    leaves: List[Dict[str, Any]] = []
    for row, lv_start, lv_end in parsed_leaves:
        row_class_id = to_int(row.get("student_class_id"), class_id)
        conflicting_activities: List[Dict[str, Any]] = []
        if lv_start is not None and lv_end is not None and parsed_activities:
            for act_brief, act_cid, act_start, act_end in parsed_activities:
                if act_start > lv_end:
                    break
                if act_cid == row_class_id and act_end >= lv_start:
                    conflicting_activities.append(act_brief)
        is_overdue_rb = bool(to_int(row.get("is_overdue_report_back")))
        overdue_hrs = to_float(row.get("overdue_hours"), 0.0, 1) if is_overdue_rb else 0.0
        leaves.append(
            {
                **row,
                "leave_hours": to_float(row.get("leave_hours"), 0.0, 1),
                "is_overdue_report_back": is_overdue_rb,
                "overdue_hours": overdue_hrs,
                "is_my_mentee": bool(
                    viewer_tid is not None
                    and row.get("mentor_teacher_id") is not None
                    and to_int(row["mentor_teacher_id"]) == viewer_tid
                ),
                "conflicting_activities": conflicting_activities,
            }
        )

    if not status_val:
        overdue_count = sum(1 for item in leaves if item["is_overdue_report_back"])
    else:
        overdue_count = to_int(
            query_scalar(
                f"""
                SELECT COUNT(*) AS cnt
                FROM leave_request lr
                JOIN student s ON s.student_id = lr.student_id
                WHERE {scope_where_sql}
                  AND lr.approval_status = 'APPROVED'
                  AND lr.end_time < NOW()
                """,
                tuple(scope_params),
                default=0,
                tag="统计当前角色权限范围内逾期未销假请假单总数",
            ),
            0,
        )

    resp: Dict[str, Any] = {
        "leaves": leaves,
        "open_activities": open_activities,
        "overdue_count": overdue_count,
    }

    if role == "TEACHER":
        trend_rows = query_all(
            f"""
            SELECT
                DATE_FORMAT(lr.start_time, '%%Y-%%m') AS month,
                lr.leave_type,
                COUNT(*) AS leave_count,
                ROUND(COALESCE(SUM(lr.leave_hours), 0), 1) AS total_hours,
                SUM(CASE WHEN lr.approval_status = 'APPROVED' AND lr.end_time < NOW() THEN 1 ELSE 0 END) AS overdue_count
            FROM leave_request lr
            JOIN student s ON s.student_id = lr.student_id
            WHERE {scope_where_sql}
              AND lr.start_time >= DATE_SUB(NOW(), INTERVAL 12 MONTH)
            GROUP BY DATE_FORMAT(lr.start_time, '%%Y-%%m'), lr.leave_type
            ORDER BY month ASC, lr.leave_type ASC
            """,
            tuple(scope_params),
            tag=(
                "按月与请假类别聚合学业导师跨三届名下学生近12个月请假趋势"
                if is_academic_advisor
                else "按月与请假类别聚合本班近12个月请假趋势分析"
            ),
        )
        resp["monthly_type_trend"] = [
            {
                "month": r["month"],
                "leave_type": r["leave_type"],
                "leave_count": to_int(r.get("leave_count")),
                "total_hours": to_float(r.get("total_hours"), 0.0, 1),
                "overdue_count": to_int(r.get("overdue_count")),
            }
            for r in trend_rows
        ]

    return resp


@router.post("/leaves")
def create_leave_request(
    body: CreateLeaveRequest,
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    student_id = require_actor_id(user, "student_id")

    leave_type = first_non_empty(body.leave_type, default="PERSONAL").upper()
    if leave_type not in _VALID_LEAVE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请假类别必须为 SICK（病假）、PERSONAL（事假）或 COMPETITION（竞赛科研公假）",
        )

    start_str = normalize_datetime_str(body.start_time, "请假开始时间", default_end_of_day=True)
    end_str = normalize_datetime_str(body.end_time, "请假结束时间", default_end_of_day=True)
    if not start_str or not end_str or end_str <= start_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请假结束时间必须晚于请假开始时间（chk_leave_time_order）",
        )

    act_id_val: Optional[int] = None
    if body.activity_id not in (None, "", 0, "0"):
        if isinstance(body.activity_id, bool):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="关联活动 ID 格式无效")
        try:
            act_id_val = int(body.activity_id)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="关联活动 ID 格式无效") from exc
        if act_id_val <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="关联活动 ID 必须为正整数")
        act_row = query_one(
            "SELECT activity_id, class_id FROM activity WHERE activity_id = %s",
            (act_id_val,),
            tag="核验请假单关联活动是否存在及班级归属",
        )
        if not act_row:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"关联的班级活动不存在 (activity_id={act_id_val})",
            )
        ensure_same_class(act_row.get("class_id"), user, "无权关联其他年级的班级活动")

    destination = body.destination.strip()
    emergency_contact = body.emergency_contact.strip()
    reason = body.reason.strip()
    if len(destination) < 2 or len(emergency_contact) < 2 or len(reason) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请假去向、紧急联系人及请假事由不能为空",
        )

    leave_no = f"LV{datetime.now().strftime('%Y%m%d%H%M%S')}{random.randint(10, 99)}"

    new_id = execute_write(
        """
        INSERT INTO leave_request (
            student_id, activity_id, leave_no, leave_type,
            start_time, end_time, destination, emergency_contact,
            reason, proof_file_name, approval_status
        ) VALUES (
            %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, 'PENDING'
        )
        """,
        (
            student_id,
            act_id_val,
            leave_no,
            leave_type,
            start_str,
            end_str,
            destination,
            emergency_contact,
            reason,
            first_non_empty(body.proof_file_name) or None,
        ),
        tag="INSERT_LEAVE_REQUEST",
    )

    return {
        "leave_id": new_id,
        "leave_no": leave_no,
        "approval_status": "PENDING",
        "message": f"请假申请（{leave_no}）已提交，待指导教师或辅导员审批",
    }


@router.post("/leaves/{leave_id}/review")
def review_leave_request(
    leave_id: int,
    body: ReviewLeaveRequest,
    user: Dict[str, Any] = Depends(require_teacher),
) -> Dict[str, Any]:
    teacher_id = require_actor_id(user, "teacher_id")
    raw_decision = parse_approval_decision(
        first_non_empty(body.decision, body.approval_status, body.status),
        invalid_detail="请假审批决定必须为 APPROVED（准假）或 REJECTED（驳回）",
    )
    comment = first_non_empty(
        body.comment,
        body.review_comment,
        body.opinion,
        default=(
            "情况属实，予以准假。请注意出行安全并按期返校销假。"
            if raw_decision == "APPROVED"
            else "请假事由或佐证材料不充分，暂缓批准。"
        ),
    )

    with transaction(tag="TX_REVIEW_LEAVE_REQUEST") as tx:
        lv = tx.query_one(
            """
            SELECT lr.leave_id, lr.leave_no, lr.approval_status, lr.activity_id, s.class_id
            FROM leave_request lr
            JOIN student s ON s.student_id = lr.student_id
            WHERE lr.leave_id = %s
            FOR UPDATE OF lr
            """,
            (leave_id,),
            tag="锁定并查询待审批请假单及所属班级",
        )
        if not lv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到请假申请单 (leave_id={leave_id})",
            )
        ensure_same_class(lv["class_id"], user, "无权跨班级审批请假申请")
        if lv["approval_status"] != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"请假单 {lv['leave_no']} 当前状态为 {lv['approval_status']}，已完成审批无需重复操作",
            )

        affected = tx.execute_write(
            """
            UPDATE leave_request
            SET approval_status = %s,
                review_comment = %s,
                reviewer_teacher_id = %s,
                reviewed_at = NOW()
            WHERE leave_id = %s AND approval_status = 'PENDING'
            """,
            (raw_decision, comment, teacher_id, leave_id),
            tag="TEACHER_REVIEW_LEAVE_REQUEST",
        )
        if affected == 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"请假单 {lv['leave_no']} 已完成审批无需重复操作",
            )

    exempt_tip = (
        "（已关联班级活动，考勤结算时将自动补录 LEAVE 免签）"
        if (raw_decision == "APPROVED" and lv.get("activity_id"))
        else ""
    )
    return {
        "leave_id": leave_id,
        "leave_no": lv["leave_no"],
        "approval_status": raw_decision,
        "message": (
            f"请假单（{lv['leave_no']}）已批准{exempt_tip}"
            if raw_decision == "APPROVED"
            else f"请假单（{lv['leave_no']}）已驳回"
        ),
    }


@router.post("/leaves/{leave_id}/report-back")
def report_back_leave(
    leave_id: int,
    body: Optional[LeaveReportBackPayload] = Body(default=None),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    return_note = (first_non_empty(body.return_note) or None) if body is not None else None
    user_role = str(user.get("role") or "").upper()
    is_teacher = user_role == "TEACHER"
    is_academic_advisor = is_teacher and str(user.get("role_type") or "").upper() == "ACADEMIC_ADVISOR"

    with transaction(tag="TX_REPORT_BACK_LEAVE") as tx:
        lv = tx.query_one(
            """
            SELECT
                lr.leave_id,
                lr.leave_no,
                lr.student_id,
                lr.approval_status,
                s.class_id,
                s.mentor_teacher_id
            FROM leave_request lr
            JOIN student s ON s.student_id = lr.student_id
            WHERE lr.leave_id = %s
            FOR UPDATE OF lr
            """,
            (leave_id,),
            tag="锁定并查询待销假请假单及学生归属",
        )
        if not lv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到请假申请单 (leave_id={leave_id})",
            )

        is_owner = user.get("student_id") is not None and to_int(user["student_id"]) == to_int(lv["student_id"])
        if not (is_owner or is_teacher):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="RBAC 权限拦截：仅限请假申请人本人或指导教师办理返校销假",
            )

        if is_teacher:
            actor_role = "TEACHER"
            actor_id = require_actor_id(user, "teacher_id")
            is_mentee = (
                lv.get("mentor_teacher_id") is not None
                and to_int(lv["mentor_teacher_id"]) == actor_id
            )
            is_same_class = (
                lv.get("class_id") is not None
                and to_int(lv["class_id"]) == resolve_user_class_id(user)
            )
            if not (is_mentee or (not is_academic_advisor and is_same_class)):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="RBAC 权限拦截：仅本班指导教师、辅导员或该生学业导师可核验返校销假",
                )
        else:
            actor_role = "STUDENT"
            actor_id = require_actor_id(user, "student_id")
            ensure_same_class(lv["class_id"], user, "RBAC 权限拦截：无权跨班级办理返校销假")

        if lv["approval_status"] == "REPORTED_BACK":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"请假单 {lv['leave_no']} 已完成返校销假，无需重复操作",
            )
        if lv["approval_status"] != "APPROVED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"仅已获批准（APPROVED）的请假单可办理销假（当前状态：{lv['approval_status']}）",
            )

        # 调用 MySQL 8.0 存储过程 sp_report_back_leave_safe 完成双通道销假核销并原生触发 CDC 哈希链写入
        tx.call_proc(
            "sp_report_back_leave_safe",
            (leave_id, actor_role, actor_id, return_note),
            tag="SP_REPORT_BACK_LEAVE_SAFE",
        )

        updated = tx.query_one(
            """
            SELECT
                lr.report_back_time,
                lr.return_confirm_by,
                lr.return_channel,
                lr.return_note,
                tc.real_name AS return_confirm_teacher_name
            FROM leave_request lr
            LEFT JOIN teacher tc ON tc.teacher_id = lr.return_confirm_by
            WHERE lr.leave_id = %s
            """,
            (leave_id,),
            tag="回读双通道返校销假核验结果",
        )

    channel = (updated or {}).get("return_channel") or (
        "TEACHER_CONFIRM" if actor_role == "TEACHER" else "STUDENT_SELF"
    )
    return {
        "leave_id": leave_id,
        "leave_no": lv["leave_no"],
        "approval_status": "REPORTED_BACK",
        "report_back_time": (updated or {}).get("report_back_time"),
        "return_confirm_by": (updated or {}).get("return_confirm_by"),
        "return_confirm_teacher_name": (updated or {}).get("return_confirm_teacher_name"),
        "return_channel": channel,
        "return_note": (updated or {}).get("return_note"),
        "message": (
            f"请假单（{lv['leave_no']}）已由教师核验完成返校销假登记"
            if channel == "TEACHER_CONFIRM"
            else f"请假单（{lv['leave_no']}）已完成返校销假登记"
        ),
    }


@router.delete("/leaves/{leave_id}")
def withdraw_leave_request(
    leave_id: int,
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    student_id = require_actor_id(user, "student_id")

    with transaction(tag="TX_WITHDRAW_LEAVE_REQUEST") as tx:
        lv = tx.query_one(
            """
            SELECT leave_id, leave_no, student_id, approval_status
            FROM leave_request
            WHERE leave_id = %s
            FOR UPDATE
            """,
            (leave_id,),
            tag="锁定并查询待撤回请假单状态",
        )
        if not lv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到请假申请单 (leave_id={leave_id})",
            )
        if to_int(lv["student_id"]) != student_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="RBAC 权限拦截：仅可撤回本人提交的待审请假申请",
            )
        if lv["approval_status"] != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="该请假单已进入审批终态，不可撤回",
            )

        affected = tx.execute_write(
            "DELETE FROM leave_request WHERE leave_id = %s AND student_id = %s AND approval_status = 'PENDING'",
            (leave_id, student_id),
            tag="DELETE_PENDING_LEAVE_REQUEST",
        )
        if affected == 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="该请假单已进入审批终态，不可撤回",
            )

    return {
        "ok": True,
        "leave_id": leave_id,
        "message": "已撤回待审请假申请",
    }


def _compute_vote_receipt_code(poll_id: int, vote_id: int, voted_at: Any) -> str:
    # 匿名凭证仅绑定 poll_id/vote_id/voted_at，严禁纳入 candidate_id 与 voter_student_id
    payload = f"{int(poll_id)}|{int(vote_id)}|{str(voted_at or '').strip()}|{_BALLOT_RECEIPT_SALT}"
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8].upper()
    return f"{_BALLOT_RECEIPT_PREFIX}{digest}"


def _format_elected_winner(w: Dict[str, Any], *, is_teacher: bool) -> Dict[str, Any]:
    return {
        "candidate_id": to_int(w["candidate_id"]),
        "student_id": to_int(w["student_id"]),
        "student_no": w.get("student_no"),
        "real_name": w.get("real_name"),
        "student_name": w.get("student_name") or w.get("real_name"),
        "position_name": w.get("position_name"),
        "avatar_color": w.get("avatar_color"),
        "mentor_teacher_id": w.get("mentor_teacher_id"),
        "mentor_name": w.get("mentor_name"),
        "mentor_title": w.get("mentor_title"),
        "mentor_remark": w.get("mentor_remark"),
        "is_my_mentee": bool(w.get("is_my_mentee")) if is_teacher else False,
        "milestone_count": to_int(w.get("milestone_count")),
        "honor_tags": w.get("honor_tags"),
        "honor_tag_list": w.get("honor_tag_list", []),
        "vote_count": to_int(w.get("vote_count")) if is_teacher else None,
        "vote_rank": to_int(w.get("vote_rank")) if is_teacher else None,
        "is_within_quota": True,
    }


def _fetch_poll_leaderboard_and_votes(
    poll_ids: Sequence[int],
    student_id: Optional[int],
    *,
    viewer_teacher_id: Optional[int] = None,
    include_comments: bool = False,
) -> Tuple[Dict[int, List[Dict[str, Any]]], Dict[int, List[int]]]:
    if not poll_ids:
        return {}, {}

    placeholders = sql_in_placeholders(len(poll_ids))
    poll_params = tuple(poll_ids)

    # 按 v.poll_id IN (...) 触发 MySQL 8.0 Derived Condition Pushdown，避免全库物化窗口视图
    leaderboard_rows = query_all(
        f"""
        SELECT
            {_LEADERBOARD_SELECT_COLS},
            s.avatar_color,
            s.dorm_room,
            s.mentor_teacher_id,
            s.mentor_remark,
            mt.real_name AS mentor_name,
            mt.title_name AS mentor_title,
            cm.position_name,
            ac.applied_at
        FROM v_award_poll_leaderboard v
        JOIN student s ON s.student_id = v.student_id
        JOIN award_candidate ac ON ac.candidate_id = v.candidate_id
        LEFT JOIN teacher mt ON mt.teacher_id = s.mentor_teacher_id
        LEFT JOIN committee_member cm
            ON cm.student_id = v.student_id AND cm.is_active = 1
        WHERE v.poll_id IN ({placeholders})
        ORDER BY
            v.poll_id DESC,
            CASE v.qualify_status
                WHEN 'QUALIFIED' THEN 0
                WHEN 'PENDING' THEN 1
                ELSE 2
            END,
            v.vote_rank ASC,
            v.candidate_id ASC
        """,
        poll_params,
        tag="查询窗口函数视图 v_award_poll_leaderboard 获取评优实时排行榜与学业导师信息",
    )

    comments_by_cand: Dict[int, List[str]] = {}
    if include_comments:
        # 匿名评语仅返回教师端且在 SQL 层用 ROW_NUMBER() 截断每候选人最新 5 条，严禁返回 voter_student_id
        anon_comments = query_all(
            f"""
            SELECT candidate_id, voter_comment
            FROM (
                SELECT
                    av.candidate_id,
                    av.voter_comment,
                    ROW_NUMBER() OVER (PARTITION BY av.candidate_id ORDER BY av.vote_id DESC) AS rn
                FROM award_candidate ac
                STRAIGHT_JOIN award_vote av ON av.candidate_id = ac.candidate_id
                WHERE ac.poll_id IN ({placeholders})
                  AND av.voter_comment IS NOT NULL
                  AND TRIM(av.voter_comment) <> ''
            ) ranked
            WHERE rn <= 5
            ORDER BY candidate_id ASC, rn ASC
            """,
            poll_params,
            tag="STRAIGHT_JOIN 查询候选人匿名民主评议推荐语摘要",
        )
        for c_item in anon_comments:
            comments_by_cand.setdefault(to_int(c_item["candidate_id"]), []).append(str(c_item["voter_comment"]))

    my_voted_by_poll: Dict[int, List[int]] = {}
    if student_id:
        my_votes = query_all(
            f"""
            SELECT ac.poll_id, av.candidate_id
            FROM award_vote av
            JOIN award_candidate ac ON ac.candidate_id = av.candidate_id
            WHERE av.voter_student_id = %s
              AND ac.poll_id IN ({placeholders})
            ORDER BY av.vote_id ASC
            """,
            (student_id, *poll_params),
            tag="查询当前登录学生的个人已投票记录",
        )
        for mv in my_votes:
            my_voted_by_poll.setdefault(to_int(mv["poll_id"]), []).append(to_int(mv["candidate_id"]))

    cands_by_poll: Dict[int, List[Dict[str, Any]]] = {}
    voted_sets = {pid: set(cids) for pid, cids in my_voted_by_poll.items()}
    for cand in leaderboard_rows:
        pid = to_int(cand["poll_id"])
        cid = to_int(cand["candidate_id"])
        mtid = cand.get("mentor_teacher_id")
        honor_list = [
            tag.strip()
            for tag in str(cand.get("honor_tags") or "").replace("，", ",").split(",")
            if tag.strip()
        ]
        cands_by_poll.setdefault(pid, []).append(
            {
                **cand,
                "milestone_count": to_int(cand.get("milestone_count")),
                "student_name": cand.get("real_name"),
                "mentor_teacher_id": to_int(mtid) if mtid is not None else None,
                "mentor_name": cand.get("mentor_name"),
                "mentor_title": cand.get("mentor_title"),
                "mentor_remark": cand.get("mentor_remark"),
                "is_my_mentee": bool(
                    viewer_teacher_id is not None and mtid is not None and to_int(mtid) == viewer_teacher_id
                ),
                "honor_tag_list": honor_list,
                "voted_by_me": cid in voted_sets.get(pid, ()),
                "recent_comments": comments_by_cand.get(cid, []),
            }
        )

    return cands_by_poll, my_voted_by_poll


@router.get("/polls")
def list_award_polls(
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    class_id = resolve_user_class_id(user)
    is_teacher = str(user.get("role") or "").upper() == "TEACHER"
    my_sid = to_int(user["student_id"]) if user.get("student_id") is not None else None

    total_class_students = to_int(
        query_scalar(
            "SELECT COUNT(*) AS cnt FROM student WHERE class_id = %s AND account_status = 'ACTIVE'",
            (class_id,),
            default=32,
            tag="统计班级在读总人数以核算民主评议法定参与率",
        ),
        32,
    )

    # RBAC 隔离：仅 TEACHER 聚合实时总票数与法定参与人数，STUDENT/COMMITTEE 完全跳过选票汇总扫描
    # 驱动小表 award_candidate (uk_poll_stu) STRAIGHT_JOIN award_vote (uk_cand_voter) 覆盖索引，避免全票表扫描
    if is_teacher:
        vote_stats_select = """
            COALESCE(vs.total_votes_cast, 0) AS total_votes_cast,
            COALESCE(vs.unique_voters_count, 0) AS unique_voters_count
        """
        vote_stats_join = """
            LEFT JOIN LATERAL (
                SELECT
                    COUNT(*) AS total_votes_cast,
                    COUNT(DISTINCT av.voter_student_id) AS unique_voters_count
                FROM award_candidate ac
                STRAIGHT_JOIN award_vote av ON av.candidate_id = ac.candidate_id
                WHERE ac.poll_id = ap.poll_id
            ) vs ON TRUE
        """
    else:
        vote_stats_select = "NULL AS total_votes_cast, NULL AS unique_voters_count"
        vote_stats_join = ""

    polls_raw = query_all(
        f"""
        SELECT
            {_POLL_SELECT_COLS},
            cstu.real_name AS creator_name,
            cm.position_name AS creator_position,
            t.real_name AS supervisor_teacher_name,
            t.title_name AS supervisor_teacher_title,
            {vote_stats_select}
        FROM award_poll ap
        JOIN committee_member cm ON cm.committee_id = ap.creator_id
        JOIN student cstu ON cstu.student_id = cm.student_id
        LEFT JOIN teacher t ON t.teacher_id = ap.supervisor_teacher_id
        {vote_stats_join}
        WHERE ap.class_id = %s
        ORDER BY
            CASE ap.poll_status
                WHEN 'VOTING' THEN 0
                WHEN 'UPCOMING' THEN 1
                ELSE 2
            END,
            ap.poll_id DESC
        """,
        (class_id,),
        tag=(
            "STRAIGHT_JOIN 覆盖索引聚合查询评优民主投票项目列表及法定参与率"
            if is_teacher
            else "查询评优评先民主投票项目主列表"
        ),
    )

    if not polls_raw:
        return {"polls": [], "can_view_backend_tally": is_teacher}

    viewer_tid = to_int(user["teacher_id"]) if user.get("teacher_id") else None
    poll_ids = [to_int(p["poll_id"]) for p in polls_raw]
    cands_by_poll, my_voted_by_poll = _fetch_poll_leaderboard_and_votes(
        poll_ids,
        my_sid,
        viewer_teacher_id=viewer_tid,
        include_comments=is_teacher,
    )

    polls: List[Dict[str, Any]] = []
    for p_row in polls_raw:
        pid = to_int(p_row["poll_id"])
        poll_status_upper = str(p_row.get("poll_status") or "").upper()
        award_quota = max(1, to_int(p_row.get("award_quota"), 1))
        max_v = to_int(p_row.get("max_votes_per_student"), 1)
        voted_ids = my_voted_by_poll.get(pid, [])
        used_v = len(voted_ids)
        rem_v = max(0, max_v - used_v) if my_sid is not None else 0
        raw_cands = cands_by_poll.get(pid, [])

        elected_winners: List[Dict[str, Any]] = []
        if poll_status_upper == "ENDED":
            qualified_all = [c for c in raw_cands if c.get("qualify_status") == "QUALIFIED"]
            within_quota_cands = [c for c in qualified_all if bool(to_int(c.get("is_within_quota")))]
            winner_source = (within_quota_cands or qualified_all)[:award_quota]
            ordered_winners = (
                winner_source
                if is_teacher
                else sorted(winner_source, key=lambda item: to_int(item["candidate_id"]))
            )
            elected_winners = [_format_elected_winner(w, is_teacher=is_teacher) for w in ordered_winners]

        if is_teacher:
            visible_cands = raw_cands
            my_cand = None
            total_votes_cast: Optional[int] = to_int(p_row.get("total_votes_cast"))
            unique_voters_count: Optional[int] = to_int(p_row.get("unique_voters_count"))
            quorum_pct: Optional[float] = (
                round(unique_voters_count / total_class_students * 100.0, 1)
                if total_class_students > 0
                else 0.0
            )
            quorum_met: Optional[bool] = quorum_pct >= _QUORUM_THRESHOLD_PCT
            pending_cand_cnt = sum(1 for c in visible_cands if c.get("qualify_status") == "PENDING")
        else:
            filtered_cands = [
                c
                for c in raw_cands
                if c.get("qualify_status") == "QUALIFIED"
                or (my_sid is not None and to_int(c.get("student_id")) == my_sid)
            ]
            filtered_cands.sort(key=lambda c: to_int(c["candidate_id"]))
            visible_cands = [
                {
                    **c,
                    "vote_count": None,
                    "vote_rank": None,
                    "is_within_quota": False,
                    "recent_comments": [],
                }
                for c in filtered_cands
            ]
            my_cand = (
                next((c for c in visible_cands if to_int(c["student_id"]) == my_sid), None)
                if my_sid is not None
                else None
            )
            total_votes_cast = None
            unique_voters_count = None
            quorum_pct = None
            quorum_met = None
            pending_cand_cnt = 0

        polls.append(
            {
                **p_row,
                "can_view_backend_tally": is_teacher,
                "total_votes_cast": total_votes_cast,
                "unique_voters_count": unique_voters_count,
                "total_class_students": total_class_students,
                "quorum_pct": quorum_pct,
                "quorum_threshold_pct": _QUORUM_THRESHOLD_PCT,
                "quorum_met": quorum_met,
                "candidates": visible_cands,
                "elected_winners": elected_winners,
                "qualified_candidate_count": sum(
                    1 for c in visible_cands if c.get("qualify_status") == "QUALIFIED"
                ),
                "pending_candidate_count": pending_cand_cnt,
                "my_vote_count": used_v,
                "my_remaining_votes": rem_v,
                "my_voted_candidate_ids": voted_ids,
                "my_application": my_cand,
            }
        )

    return {"polls": polls, "can_view_backend_tally": is_teacher}


@router.post("/polls")
def create_award_poll(
    body: CreatePollRequest,
    user: Dict[str, Any] = Depends(require_committee),
) -> Dict[str, Any]:
    class_id = resolve_user_class_id(user)
    creator_id = require_actor_id(user, "committee_id")

    start_str = (
        normalize_datetime_str(body.start_time, "投票开启时间", default_end_of_day=True)
        if body.start_time
        else datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )
    end_str = normalize_datetime_str(body.end_time, "投票截止时间", default_end_of_day=True)
    if not start_str or not end_str or end_str <= start_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="民主投票截止时间必须晚于开启时间（chk_poll_time_order）",
        )

    new_id = execute_write(
        """
        INSERT INTO award_poll (
            class_id, creator_id, supervisor_teacher_id,
            poll_title, term_name, poll_category, award_quota,
            max_votes_per_student, is_anonymous, description,
            start_time, end_time, poll_status
        ) VALUES (
            %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s,
            %s, %s, 'VOTING'
        )
        """,
        (
            class_id,
            creator_id,
            body.supervisor_teacher_id,
            body.poll_title.strip(),
            first_non_empty(body.term_name, default=_DEFAULT_TERM_NAME),
            first_non_empty(body.poll_category, default="校级社会工作标兵"),
            body.award_quota,
            body.max_votes_per_student,
            1 if body.is_anonymous else 0,
            body.description.strip(),
            start_str,
            end_str,
        ),
        tag="INSERT_AWARD_POLL",
    )

    return {"poll_id": new_id, "message": "评优评先民主投票项目创建成功"}


@router.patch("/polls/{poll_id}/close")
def close_award_poll(
    poll_id: int,
    user: Dict[str, Any] = Depends(require_committee_or_teacher),
) -> Dict[str, Any]:
    user_class_id = resolve_user_class_id(user)
    poll_row = _load_poll_in_class(
        poll_id,
        user,
        forbidden_detail="RBAC 权限拦截：不可跨班级结束其他年级的评优投票项目",
        tag="查询待结项公示的评优投票项目",
    )

    curr_status = str(poll_row.get("poll_status") or "").upper()
    if curr_status == "ENDED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"评优项目《{poll_row['poll_title']}》已处于结项公示状态（ENDED），无需重复关闭",
        )
    if curr_status != "VOTING":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"仅投票进行中（VOTING）的评优项目可结项公示（当前状态：{curr_status}）",
        )

    execute_write(
        "UPDATE award_poll SET poll_status = 'ENDED' WHERE poll_id = %s AND class_id = %s",
        (poll_id, user_class_id),
        tag="CLOSE_AWARD_POLL",
    )

    return {
        "poll_id": poll_id,
        "poll_title": poll_row["poll_title"],
        "poll_status": "ENDED",
        "message": f"评优项目《{poll_row['poll_title']}》已结束投票并发布当选公示",
    }


@router.post("/polls/{poll_id}/apply")
def apply_award_candidate(
    poll_id: int,
    body: ApplyCandidateRequest,
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    student_id = require_actor_id(user, "student_id")
    poll_row = _load_poll_in_class(
        poll_id,
        user,
        forbidden_detail="RBAC 权限拦截：仅可申报本班评优投票项目的候选人资格",
        tag="核验申报的目标评优项目",
    )
    if poll_row["poll_status"] == "ENDED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"评优项目《{poll_row['poll_title']}》已公示归档，停止接受参评申报",
        )

    milestone_count = to_int(body.milestone_count)
    try:
        cand_id = execute_write(
            """
            INSERT INTO award_candidate (
                poll_id, student_id, milestone_count, honor_tags,
                achievement_statement, qualify_status, vote_count
            ) VALUES (
                %s, %s, %s, %s,
                %s, 'PENDING', 0
            )
            """,
            (
                poll_id,
                student_id,
                milestone_count,
                body.honor_tags.strip(),
                body.achievement_statement.strip(),
            ),
            tag="APPLY_AWARD_CANDIDATE",
        )
    except pymysql.err.IntegrityError as err:
        if err.args and err.args[0] == 1062:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"您已提交过《{poll_row['poll_title']}》的候选人申请，请勿重复申报！",
            ) from err
        raise

    return {
        "candidate_id": cand_id,
        "poll_id": poll_id,
        "milestone_count": milestone_count,
        "qualify_status": "PENDING",
        "message": "参评申报已提交，待指导教师完成资格审查后进入正式候选榜单",
    }


@router.post("/candidates/{candidate_id}/review")
def review_award_candidate(
    candidate_id: int,
    body: ReviewCandidateRequest,
    user: Dict[str, Any] = Depends(require_teacher),
) -> Dict[str, Any]:
    teacher_name = user.get("name") or "指导教师"
    raw_input = first_non_empty(body.qualify_status, body.decision, body.status).upper()
    if raw_input in {"APPROVE", "APPROVED"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="资格审查结果必须为 QUALIFIED（资格有效）或 REJECTED（不符条件）",
        )
    parsed_decision = parse_approval_decision(
        "APPROVED" if raw_input == "QUALIFIED" else raw_input,
        invalid_detail="资格审查结果必须为 QUALIFIED（资格有效）或 REJECTED（不符条件）",
    )
    raw_status = "QUALIFIED" if parsed_decision == "APPROVED" else "REJECTED"
    remark = first_non_empty(
        body.review_remark,
        body.comment,
        body.remark,
        default=(
            f"{teacher_name}审定：参评荣誉成果与先进事迹核实无误，资格有效。"
            if raw_status == "QUALIFIED"
            else f"{teacher_name}审定：暂不符合本项目参评基本条件。"
        ),
    )

    with transaction(tag="TX_REVIEW_AWARD_CANDIDATE") as tx:
        cand = tx.query_one(
            """
            SELECT ac.candidate_id, ac.qualify_status, ap.class_id, s.real_name
            FROM award_candidate ac
            JOIN award_poll ap ON ap.poll_id = ac.poll_id
            JOIN student s ON s.student_id = ac.student_id
            WHERE ac.candidate_id = %s
            FOR UPDATE OF ac
            """,
            (candidate_id,),
            tag="锁定并查询待审核评优候选人信息及所属班级",
        )
        if not cand:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到评优候选人记录 (candidate_id={candidate_id})",
            )
        ensure_same_class(cand["class_id"], user, "无权跨班级审查评优候选人")

        tx.execute_write(
            """
            UPDATE award_candidate
            SET qualify_status = %s,
                review_remark = %s
            WHERE candidate_id = %s
            """,
            (raw_status, remark, candidate_id),
            tag="TEACHER_REVIEW_CANDIDATE_QUALIFICATION",
        )

    return {
        "candidate_id": candidate_id,
        "qualify_status": raw_status,
        "message": (
            f"已通过候选人「{cand['real_name']}」的参评资格审查，现可接受全班投票"
            if raw_status == "QUALIFIED"
            else f"已驳回候选人「{cand['real_name']}」的参评资格申请"
        ),
    }


@router.post("/candidates/{candidate_id}/vote")
def cast_award_vote(
    candidate_id: int,
    body: Optional[CastVoteRequest] = Body(default=None),
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    voter_sid = require_actor_id(user, "student_id")
    comment_str = (first_non_empty(body.voter_comment, body.comment) or None) if body is not None else None

    with transaction(tag="TX_CAST_AWARD_VOTE") as tx:
        # 全局锁序：student (FOR UPDATE) -> award_poll (FOR SHARE)，与 trg_before_award_vote_insert 对齐防并发超投
        tx.query_one(
            "SELECT student_id FROM student WHERE student_id = %s FOR UPDATE",
            (voter_sid,),
            tag="LOCK_VOTER_STUDENT_FOR_UPDATE",
        )

        row = tx.query_one(
            """
            SELECT ac.candidate_id, ac.poll_id, ap.class_id
            FROM award_candidate ac
            JOIN award_poll ap ON ap.poll_id = ac.poll_id
            WHERE ac.candidate_id = %s
            """,
            (candidate_id,),
            tag="查询评优候选人及所属评优项目班级归属",
        )
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到评优候选人记录 (candidate_id={candidate_id})",
            )
        ensure_same_class(row["class_id"], user, "无权跨班级参与评优投票")

        poll_id = to_int(row["poll_id"])
        tx.query_one(
            "SELECT poll_id, poll_status FROM award_poll WHERE poll_id = %s FOR SHARE",
            (poll_id,),
            tag="LOCK_AWARD_POLL_FOR_SHARE",
        )

        try:
            # INSERT 联动 uk_cand_voter 与 trg_before/after_award_vote_insert 拦截自投/刷票/超投并实时更新得票数
            vote_id = tx.execute_write(
                """
                INSERT INTO award_vote (candidate_id, voter_student_id, voter_comment, voted_at)
                VALUES (%s, %s, %s, NOW())
                """,
                (candidate_id, voter_sid, comment_str),
                tag="CAST_AWARD_VOTE",
            )
        except DatabaseTriggerError as trig_err:
            raw_msg = (trig_err.message or "").strip()
            if "本人给自己投票" in raw_msg or "自投" in raw_msg:
                block_msg = (
                    raw_msg
                    if "trg_before_award_vote_insert" in raw_msg
                    else f"【触发器禁止自投拦截】{raw_msg}（trg_before_award_vote_insert）"
                )
            else:
                block_msg = raw_msg or "投票未通过数据库触发器 trg_before_award_vote_insert 合规性校验"
            traces = sql_trace_list.get()
            if traces:
                last_trace = traces[-1]
                last_trace["status"] = "TRIGGER_BLOCKED"
                last_trace["trigger_blocked"] = True
                last_trace["trigger_name"] = "trg_before_award_vote_insert"
                last_trace["error"] = block_msg
            raise DatabaseTriggerError(
                message=block_msg,
                sql=trig_err.sql or "TRIGGER trg_before_award_vote_insert",
                code=trig_err.code or 1644,
            ) from trig_err
        except pymysql.err.IntegrityError as err:
            if err.args and err.args[0] == 1062:
                block_msg = "【唯一约束拦截】您已向该候选人投过选票（uk_cand_voter），严禁重复刷票！"
                traces = sql_trace_list.get()
                if traces:
                    last_trace = traces[-1]
                    last_trace["status"] = "TRIGGER_BLOCKED"
                    last_trace["trigger_blocked"] = True
                    last_trace["trigger_name"] = "uk_cand_voter"
                    last_trace["error"] = block_msg
                raise DatabaseTriggerError(
                    message=block_msg,
                    sql="UNIQUE KEY uk_cand_voter (candidate_id, voter_student_id)",
                    code=1062,
                ) from err
            raise

        # 带上 poll_id 条件触发 v_award_poll_leaderboard 的 Derived Condition Pushdown
        updated_cand = tx.query_one(
            """
            SELECT candidate_id, poll_id, real_name, milestone_count, vote_count, vote_rank, is_within_quota
            FROM v_award_poll_leaderboard
            WHERE poll_id = %s AND candidate_id = %s
            """,
            (poll_id, candidate_id),
            tag="投票后通过视图 v_award_poll_leaderboard 回读实时排名",
        )

        vote_meta = tx.query_one(
            "SELECT vote_id, voted_at FROM award_vote WHERE vote_id = %s",
            (vote_id,),
            tag="回读选票时间戳生成匿名投票凭证码",
        )

    voted_at_str = str((vote_meta or {}).get("voted_at") or datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    vote_receipt_code = _compute_vote_receipt_code(
        poll_id=poll_id,
        vote_id=to_int(vote_id),
        voted_at=voted_at_str,
    )

    is_teacher = str(user.get("role") or "").upper() == "TEACHER"
    if updated_cand and not is_teacher:
        safe_cand: Optional[Dict[str, Any]] = {
            "candidate_id": updated_cand["candidate_id"],
            "poll_id": updated_cand["poll_id"],
            "real_name": updated_cand["real_name"],
            "milestone_count": to_int(updated_cand.get("milestone_count")),
            "vote_count": None,
            "vote_rank": None,
            "is_within_quota": False,
        }
        success_msg = f"无记名选票投递成功！已为您的选票签发匿名核验凭证（{vote_receipt_code}）"
    else:
        safe_cand = (
            {**updated_cand, "milestone_count": to_int(updated_cand.get("milestone_count"))}
            if updated_cand
            else None
        )
        success_msg = (
            f"无记名选票投递成功！「{updated_cand['real_name']}」当前得票已更新为 {updated_cand['vote_count']} 票（实时排名 #{updated_cand['vote_rank']}）"
            if updated_cand
            else "无记名选票投递成功！"
        )

    return {
        "vote_id": vote_id,
        "candidate_id": candidate_id,
        "candidate": safe_cand,
        "vote_receipt_code": vote_receipt_code,
        "voted_at": voted_at_str,
        "message": success_msg,
    }


@router.get("/polls/{poll_id}/verify-receipt")
def verify_vote_receipt(
    poll_id: int,
    code: str = Query(..., min_length=1, max_length=64, description="匿名投票凭证编号"),
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    normalized_code = (_reject_control_chars(code, "投票凭证编号") or "").upper()
    if normalized_code.startswith(_BALLOT_RECEIPT_PREFIX):
        target_digest = normalized_code[len(_BALLOT_RECEIPT_PREFIX):]
        if len(target_digest) == 8 and re.fullmatch(r"[0-9A-F]{8}", target_digest):
            matched_row = query_one(
                """
                SELECT av.vote_id, ac.poll_id, av.voted_at
                FROM award_candidate ac
                STRAIGHT_JOIN award_vote av ON av.candidate_id = ac.candidate_id
                WHERE ac.poll_id = %s
                  AND UPPER(LEFT(SHA2(CONCAT_WS('|', ac.poll_id, av.vote_id, av.voted_at, %s), 256), 8)) = %s
                LIMIT 1
                """,
                (poll_id, _BALLOT_RECEIPT_SALT, target_digest),
                tag="SQL 层下推 SHA-256 匿名核验评优投票凭证",
            )
            if matched_row:
                return {
                    "valid": True,
                    "poll_id": poll_id,
                    "code": normalized_code,
                    "voted_at": matched_row["voted_at"],
                    "message": "核验通过：您的匿名选票已完整计入总票数（系统不记录且不展示具体投票对象）",
                }

    return {
        "valid": False,
        "poll_id": poll_id,
        "code": normalized_code,
        "voted_at": None,
        "message": "未查到该投票凭证，请核对凭证编号",
    }


@router.get("/announcements")
def list_announcements(
    announcement_type: Optional[str] = Query(
        default=None,
        max_length=32,
        description="按栏目筛选：RULE / HONOR / PUBLICITY / SUMMARY_BULLETIN",
    ),
    keyword: Optional[str] = Query(default=None, max_length=120, description="按标题或摘要搜索"),
    limit: Optional[int] = Query(default=None, ge=1, le=500, description="可选分页每页条数"),
    offset: int = Query(default=0, ge=0, le=100000, description="可选分页偏移量"),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    class_id = resolve_user_class_id(user)

    where_clauses = ["ca.class_id = %s"]
    params: List[Any] = [class_id]

    type_val = normalize_filter(_reject_control_chars(announcement_type, "公告栏目筛选"), uppercase=True)
    if type_val:
        if type_val not in _VALID_ANNOUNCEMENT_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="公告栏目筛选参数不合法，可选值：RULE / HONOR / PUBLICITY / SUMMARY_BULLETIN",
            )
        where_clauses.append("ca.announcement_type = %s")
        params.append(type_val)

    kw_val = first_non_empty(_reject_control_chars(keyword, "公告搜索关键词"))
    if kw_val:
        kw = escape_like_pattern(kw_val)
        # 2 字符以上安全关键词优先命中 ngram 全文索引 ft_announce_search 再用 LIKE 精筛；单字或特殊符号自动回退 LIKE
        use_fulltext = (
            len(kw_val) >= 2
            and bool(_FT_SAFE_TOKEN_RE.fullmatch(kw_val))
            and kw_val.lower() not in _INNODB_FT_STOPWORDS
        )
        if use_fulltext:
            where_clauses.append(
                "MATCH(ca.title, ca.summary_excerpt, ca.content) AGAINST (%s IN BOOLEAN MODE) "
                "AND (ca.title LIKE %s OR ca.summary_excerpt LIKE %s)"
            )
            params.extend([f'"{kw_val}"', kw, kw])
        else:
            where_clauses.append("(ca.title LIKE %s OR ca.summary_excerpt LIKE %s)")
            params.extend([kw, kw])

    where_sql = " AND ".join(where_clauses)
    pagination_sql = ""
    if limit is not None:
        pagination_sql = "LIMIT %s OFFSET %s"
        params.extend([limit, offset])
    announcements = query_all(
        f"""
        {_ANNOUNCEMENT_SELECT_SQL}
        WHERE {where_sql}
        ORDER BY ca.is_featured DESC, ca.published_at DESC, ca.announcement_id ASC
        {pagination_sql}
        """,
        tuple(params),
        tag="查询班级规章喜报与公示专栏列表",
    )

    return {"announcements": announcements}


@router.get("/announcements/{announcement_id}")
def get_announcement_detail(
    announcement_id: int,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    _load_announcement_in_class(
        announcement_id,
        user,
        forbidden_detail="无权跨班级查阅该班级公告",
        columns="announcement_id, class_id",
        tag="核验目标公告是否存在及班级归属",
    )

    execute_write(
        "UPDATE class_announcement SET view_count = view_count + 1 WHERE announcement_id = %s",
        (announcement_id,),
        tag="INCREMENT_ANNOUNCEMENT_VIEW_COUNT",
    )

    row = query_one(
        f"{_ANNOUNCEMENT_SELECT_SQL} WHERE ca.announcement_id = %s",
        (announcement_id,),
        tag="查询自增阅读数后的完整班级公告详情",
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到班级公告文章 (announcement_id={announcement_id})",
        )

    return {**row, "announcement": row}


def _build_announcement_excerpt(summary_excerpt: Optional[str], content_text: str) -> str:
    excerpt = first_non_empty(summary_excerpt)
    if excerpt:
        return excerpt[:300]
    plain = re.sub(r"[#*>`|\-\[\]()]", "", content_text)
    plain = re.sub(r"\s+", " ", plain).strip()
    return plain[:140] + ("..." if len(plain) > 140 else "")


@router.post("/announcements")
def create_announcement(
    body: CreateAnnouncementRequest,
    user: Dict[str, Any] = Depends(require_committee),
) -> Dict[str, Any]:
    class_id = resolve_user_class_id(user)
    author_id = require_actor_id(user, "committee_id")

    cm_row = query_one(
        """
        SELECT cm.committee_id, s.class_id
        FROM committee_member cm
        JOIN student s ON s.student_id = cm.student_id
        WHERE cm.committee_id = %s AND cm.is_active = 1
        """,
        (author_id,),
        tag="核验发布公告的在任班委归属班级",
    )
    if not cm_row or to_int(cm_row["class_id"]) != class_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="RBAC 权限拦截：班委仅可在本人所属班级发布专栏公告",
        )

    ann_type = first_non_empty(body.announcement_type, default="SUMMARY_BULLETIN").upper()
    if ann_type not in _VALID_ANNOUNCEMENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="公告栏目类型必须为 RULE / HONOR / PUBLICITY / SUMMARY_BULLETIN 之一",
        )

    title = body.title.strip()
    content_text = body.content.strip()
    if len(title) < 2 or len(content_text) < 5:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="公告标题与正文内容不能为空")

    new_id = execute_write(
        """
        INSERT INTO class_announcement (
            class_id, author_committee_id, announcement_type,
            title, summary_excerpt, content, is_featured, view_count
        ) VALUES (
            %s, %s, %s,
            %s, %s, %s, %s, 0
        )
        """,
        (
            class_id,
            author_id,
            ann_type,
            title,
            _build_announcement_excerpt(body.summary_excerpt, content_text),
            content_text,
            1 if body.is_featured else 0,
        ),
        tag="INSERT_CLASS_ANNOUNCEMENT",
    )

    return {"announcement_id": new_id, "message": "班级专栏公告发布成功"}


@router.put("/announcements/{announcement_id}")
def update_announcement(
    announcement_id: int,
    body: UpdateAnnouncementRequest,
    user: Dict[str, Any] = Depends(require_committee),
) -> Dict[str, Any]:
    user_class_id = resolve_user_class_id(user)
    ann_row = _load_announcement_in_class(
        announcement_id,
        user,
        forbidden_detail="RBAC 权限拦截：不可跨班级修改其他年级的专栏公告",
        columns=_ANNOUNCEMENT_COLUMNS,
        tag="查询待修改的班级专栏公告",
    )

    if body.announcement_type is not None:
        new_type = first_non_empty(body.announcement_type).upper()
        if new_type not in _VALID_ANNOUNCEMENT_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="公告栏目类型必须为 RULE / HONOR / PUBLICITY / SUMMARY_BULLETIN 之一",
            )
    else:
        new_type = str(ann_row["announcement_type"])

    new_title = body.title.strip() if body.title is not None else str(ann_row["title"])
    new_content = body.content.strip() if body.content is not None else str(ann_row["content"])
    if len(new_title) < 2 or len(new_content) < 5:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="公告标题至少 2 字，正文内容至少 5 字")

    if "summary_excerpt" in body.model_fields_set:
        new_excerpt = _build_announcement_excerpt(body.summary_excerpt, new_content)
    else:
        new_excerpt = str(ann_row.get("summary_excerpt") or _build_announcement_excerpt(None, new_content))

    new_featured = (1 if body.is_featured else 0) if body.is_featured is not None else to_int(ann_row.get("is_featured"))

    execute_write(
        """
        UPDATE class_announcement
        SET announcement_type = %s,
            title = %s,
            summary_excerpt = %s,
            content = %s,
            is_featured = %s
        WHERE announcement_id = %s AND class_id = %s
        """,
        (
            new_type,
            new_title,
            new_excerpt,
            new_content,
            new_featured,
            announcement_id,
            user_class_id,
        ),
        tag="UPDATE_CLASS_ANNOUNCEMENT",
    )

    updated_row = query_one(
        f"{_ANNOUNCEMENT_SELECT_SQL} WHERE ca.announcement_id = %s",
        (announcement_id,),
        tag="回读已更新的班级专栏公告详情",
    )
    return {
        "announcement_id": announcement_id,
        "announcement": updated_row,
        "message": "班级专栏公告已更新",
    }


@router.delete("/announcements/{announcement_id}")
def delete_announcement(
    announcement_id: int,
    user: Dict[str, Any] = Depends(require_committee),
) -> Dict[str, Any]:
    user_class_id = resolve_user_class_id(user)
    ann_row = _load_announcement_in_class(
        announcement_id,
        user,
        forbidden_detail="RBAC 权限拦截：不可跨班级删除其他年级的专栏公告",
        tag="查询待删除的班级专栏公告",
    )

    execute_write(
        "DELETE FROM class_announcement WHERE announcement_id = %s AND class_id = %s",
        (announcement_id, user_class_id),
        tag="DELETE_CLASS_ANNOUNCEMENT",
    )

    return {
        "announcement_id": announcement_id,
        "deleted": True,
        "message": f"已删除班级专栏公告《{ann_row['title']}》",
    }
