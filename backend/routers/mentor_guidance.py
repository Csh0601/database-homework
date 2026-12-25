"""本科生学业导师一对一约谈预约、排期确认、指导纪要归档、评价与覆盖率督办路由。"""

from __future__ import annotations

import logging
import math
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

import pymysql
from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, ValidationInfo, field_validator

import backend.auth as auth_mod
from backend.auth import (
    get_current_user,
    require_student_or_committee,
    require_teacher,
)
from backend.db import (
    DatabaseTriggerError,
    call_proc,
    query_all,
    query_one,
    transaction,
)
from backend.utils import (
    first_non_empty,
    normalize_datetime_str,
    normalize_filter,
    require_actor_id,
    resolve_user_class_id,
    to_int,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/mentoring", tags=["Mentor Consultation & Guidance"])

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
    @field_validator("*", mode="before")
    @classmethod
    def _sanitize_input_fields(cls, value: Any, info: ValidationInfo) -> Any:
        if isinstance(value, str):
            if _FORBIDDEN_CONTROL_CHARS_RE.search(value):
                raise ValueError("输入内容包含非法空字节或控制字符")
            return value.strip()
        if isinstance(value, bool):
            raise ValueError("数值或文本字段不允许传入布尔值")
        if isinstance(value, float):
            if not math.isfinite(value):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="数值参数必须为有限实数，禁止 NaN 或 Infinity",
                )
            return value
        return value


def _resolve_class_info(class_id: int, user: Dict[str, Any]) -> Dict[str, Any]:
    """优先复用用户上下文与 auth.get_cached_class_list() 解析班级基础元信息，减少重复 SQL 往返。"""
    if (
        to_int(user.get("class_id"), 0) == class_id
        and user.get("class_code")
        and user.get("class_name")
        and user.get("grade_year") is not None
    ):
        return {
            "class_id": class_id,
            "class_code": str(user["class_code"]),
            "class_name": str(user["class_name"]),
            "grade_year": to_int(user["grade_year"]),
        }

    get_cached_classes = getattr(auth_mod, "get_cached_class_list", None)
    if callable(get_cached_classes):
        try:
            cached_classes = get_cached_classes()
            matched = next(
                (c for c in (cached_classes or []) if to_int(c.get("class_id"), 0) == class_id),
                None,
            )
            if matched is not None:
                return {
                    "class_id": to_int(matched.get("class_id"), class_id),
                    "class_code": str(matched.get("class_code") or ""),
                    "class_name": str(matched.get("class_name") or ""),
                    "grade_year": to_int(matched.get("grade_year"), 0),
                }
        except Exception as exc:
            logger.warning("读取班级列表 TTL 缓存失败，回退直接查询 class_info: %s", exc)

    class_row = query_one(
        "SELECT class_id, class_code, class_name, grade_year FROM class_info WHERE class_id = %s LIMIT 1",
        (class_id,),
        tag="查询导师约谈覆盖率统计目标班级信息",
    )
    if class_row:
        return {
            "class_id": to_int(class_row["class_id"], class_id),
            "class_code": str(class_row.get("class_code") or ""),
            "class_name": str(class_row.get("class_name") or ""),
            "grade_year": to_int(class_row.get("grade_year"), 0),
        }
    return {
        "class_id": class_id,
        "class_code": str(user.get("class_code") or ""),
        "class_name": str(user.get("class_name") or ""),
        "grade_year": to_int(user.get("grade_year"), 0),
    }

_VALID_TOPIC_CATEGORIES = {
    "ACADEMIC_PLAN": "培养方案与选课规划",
    "RESEARCH_LAB": "科研进组与实验研讨",
    "COMPETITION": "学科竞赛与大创指导",
    "CAREER_GROWTH": "深造就业与成长规划",
    "CARE_CHECKIN": "学业关怀与状态谈心",
}
_VALID_CONSULTATION_STATUSES = {
    "REQUESTED",
    "CONFIRMED",
    "COMPLETED",
    "CANCELLED",
    "NO_SHOW",
}
_VALID_COMPLETE_OUTCOMES = {"COMPLETED", "NO_SHOW"}
_CONFLICT_KEYWORDS = ("冲突", "已有待确认或已确认的约谈安排")


class CreateConsultationRequest(_SanitizedBaseModel):
    topic_category: str = Field(
        default="RESEARCH_LAB",
        max_length=32,
        description="约谈主题分类：ACADEMIC_PLAN/RESEARCH_LAB/COMPETITION/CAREER_GROWTH/CARE_CHECKIN",
    )
    topic_title: str = Field(..., min_length=2, max_length=120, description="约谈议题标题")
    student_agenda: str = Field(..., min_length=4, max_length=2000, description="学生预约提纲与待解问题")
    scheduled_start: str = Field(..., max_length=64, description="预约开始时间 (YYYY-MM-DD HH:MM:SS)")
    scheduled_end: str = Field(..., max_length=64, description="预约结束时间 (YYYY-MM-DD HH:MM:SS)")
    meeting_location: str = Field(..., min_length=2, max_length=120, description="约谈地点或线上会议室")


class InviteConsultationRequest(_SanitizedBaseModel):
    student_id: int = Field(..., ge=1, description="受邀指导学生 ID")
    topic_category: str = Field(
        default="RESEARCH_LAB",
        max_length=32,
        description="约谈主题分类：ACADEMIC_PLAN/RESEARCH_LAB/COMPETITION/CAREER_GROWTH/CARE_CHECKIN",
    )
    topic_title: str = Field(..., min_length=2, max_length=120, description="约谈议题标题")
    student_agenda: str = Field(..., min_length=4, max_length=2000, description="导师邀约议题与准备提纲")
    scheduled_start: str = Field(..., max_length=64, description="约谈开始时间 (YYYY-MM-DD HH:MM:SS)")
    scheduled_end: str = Field(..., max_length=64, description="约谈结束时间 (YYYY-MM-DD HH:MM:SS)")
    meeting_location: str = Field(..., min_length=2, max_length=120, description="约谈地点或线上会议室")


class ConfirmConsultationRequest(_SanitizedBaseModel):
    scheduled_start: Optional[str] = Field(default=None, max_length=64, description="可选：导师微调后的开始时间")
    scheduled_end: Optional[str] = Field(default=None, max_length=64, description="可选：导师微调后的结束时间")
    meeting_location: Optional[str] = Field(default=None, max_length=120, description="可选：导师微调后的约谈地点")


class CompleteConsultationRequest(_SanitizedBaseModel):
    outcome: str = Field(default="COMPLETED", max_length=32, description="结项状态：COMPLETED 或 NO_SHOW")
    mentor_minutes: Optional[str] = Field(
        default=None,
        max_length=4000,
        description="导师指导纪要（outcome=COMPLETED 时必填且不少于 5 字）",
    )
    follow_up_action: Optional[str] = Field(
        default=None,
        max_length=255,
        description="后续行动计划与阶段里程碑",
    )


class RateConsultationRequest(_SanitizedBaseModel):
    student_rating: int = Field(..., ge=1, le=5, description="学生满意度评分（1~5）")
    student_feedback: Optional[str] = Field(
        default="",
        max_length=255,
        description="学生复盘反馈（不超过 255 字）",
    )


def _validate_topic_category(raw: Optional[str]) -> str:
    cat = first_non_empty(raw, default="RESEARCH_LAB").upper()
    if cat not in _VALID_TOPIC_CATEGORIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "约谈主题分类不合法，可选值："
                + " / ".join(_VALID_TOPIC_CATEGORIES.keys())
            ),
        )
    return cat


def _validate_time_range(raw_start: str, raw_end: str) -> tuple[str, str]:
    start_str = normalize_datetime_str(raw_start, "预约开始时间")
    end_str = normalize_datetime_str(raw_end, "预约结束时间")
    if not start_str or not end_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="预约开始时间与结束时间均不能为空",
        )
    if end_str <= start_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="预约结束时间必须晚于开始时间",
        )
    return start_str, end_str


def _is_schedule_conflict_error(exc: DatabaseTriggerError) -> bool:
    msg = exc.message or ""
    return any(keyword in msg for keyword in _CONFLICT_KEYWORDS)


def _next_consultation_no(tx: Any, base_date_ymd: Optional[str] = None) -> str:
    date_part = base_date_ymd or datetime.now().strftime("%Y%m%d")
    prefix = f"MC{date_part}"
    row = tx.query_one(
        """
        SELECT COALESCE(MAX(CAST(SUBSTRING(consultation_no, 11) AS UNSIGNED)), 0) AS max_seq
        FROM mentor_consultation
        WHERE consultation_no LIKE %s
        """,
        (f"{prefix}%",),
        tag="生成导师约谈唯一工单编号",
    )
    next_seq = to_int((row or {}).get("max_seq"), 0) + 1
    return f"{prefix}{next_seq:03d}"


def _insert_consultation_with_unique_no(
    tx: Any,
    *,
    student_id: int,
    mentor_teacher_id: int,
    topic_category: str,
    topic_title: str,
    student_agenda: str,
    scheduled_start: str,
    scheduled_end: str,
    meeting_location: str,
    tag: str,
) -> tuple[int, str]:
    date_part = datetime.now().strftime("%Y%m%d")
    base_no = _next_consultation_no(tx, date_part)
    seq_num = to_int(base_no[10:], 1)

    for attempt in range(5):
        candidate_no = f"MC{date_part}{seq_num + attempt:03d}"
        try:
            new_id = tx.execute_write(
                """
                INSERT INTO mentor_consultation (
                    consultation_no,
                    student_id,
                    mentor_teacher_id,
                    topic_category,
                    topic_title,
                    student_agenda,
                    scheduled_start,
                    scheduled_end,
                    meeting_location,
                    consultation_status
                ) VALUES (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, 'REQUESTED'
                )
                """,
                (
                    candidate_no,
                    student_id,
                    mentor_teacher_id,
                    topic_category,
                    topic_title,
                    student_agenda,
                    scheduled_start,
                    scheduled_end,
                    meeting_location,
                ),
                tag=tag,
            )
            return new_id, candidate_no
        except pymysql.err.IntegrityError as exc:
            err_msg = str(exc)
            if "uk_consult_no" in err_msg and attempt < 4:
                logger.debug(
                    "约谈工单编号 %s 并发碰撞，尝试递增重试 (attempt=%d)",
                    candidate_no,
                    attempt + 1,
                )
                continue
            logger.warning("写入导师约谈记录触发完整性约束错误: %s", exc)
            raise
    logger.warning("约谈工单编号并发生成连续冲突 5 次，已拒绝当前请求 (date=%s)", date_part)
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="约谈工单编号并发生成冲突，请稍后重试",
    )


def _format_consultation_row(row: Dict[str, Any]) -> Dict[str, Any]:
    cat = str(row.get("topic_category") or "RESEARCH_LAB")
    return {
        **row,
        "topic_category_label": _VALID_TOPIC_CATEGORIES.get(cat, cat),
    }


def _fetch_student_mentor_profile(student_id: int) -> Optional[Dict[str, Any]]:
    row = query_one(
        """
        SELECT
            s.mentor_teacher_id,
            s.mentor_remark,
            t.teacher_id,
            t.teacher_no,
            t.real_name,
            t.title_name,
            t.role_type,
            t.office_room,
            t.email,
            t.research_area
        FROM student s
        LEFT JOIN teacher t ON t.teacher_id = s.mentor_teacher_id
        WHERE s.student_id = %s
        LIMIT 1
        """,
        (student_id,),
        tag="查询学生本人绑定学业导师基础信息",
    )
    if not row or not row.get("teacher_id"):
        return None
    return {
        "teacher_id": to_int(row["teacher_id"]),
        "teacher_no": row.get("teacher_no"),
        "real_name": row.get("real_name"),
        "mentor_name": row.get("real_name"),
        "title_name": row.get("title_name"),
        "mentor_title": row.get("title_name"),
        "role_type": row.get("role_type"),
        "office_room": row.get("office_room"),
        "mentor_office": row.get("office_room"),
        "email": row.get("email"),
        "mentor_email": row.get("email"),
        "research_area": row.get("research_area"),
        "mentor_remark": row.get("mentor_remark"),
    }


@router.get("/consultations")
def list_mentor_consultations(
    status_filter: Optional[str] = Query(
        default=None,
        alias="status",
        max_length=32,
        description="可选：按约谈状态筛选 (REQUESTED/CONFIRMED/COMPLETED/CANCELLED/NO_SHOW)",
    ),
    student_id: Optional[int] = Query(
        default=None,
        ge=1,
        description="可选（仅教师有效）：按名下指导学生 ID 筛选",
    ),
    limit: int = Query(default=100, ge=1, le=500, description="返回条数上限"),
    offset: int = Query(default=0, ge=0, le=100000, description="分页偏移量"),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    role = str(user.get("role") or "").upper()
    norm_status = normalize_filter(_reject_control_chars(status_filter, "约谈状态筛选"))
    if norm_status and norm_status not in _VALID_CONSULTATION_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="约谈状态筛选参数不合法",
        )

    base_where: List[str] = []
    base_params: List[Any] = []
    my_mentor: Optional[Dict[str, Any]] = None
    mentees: List[Dict[str, Any]] = []

    if role in {"STUDENT", "COMMITTEE"}:
        # 严格隐私隔离：无论普通学生还是班委，均强制仅查本人约谈记录
        my_sid = require_actor_id(user, "student_id")
        base_where.append("mc.student_id = %s")
        base_params.append(my_sid)
        my_mentor = _fetch_student_mentor_profile(my_sid)
    elif role == "TEACHER":
        my_tid = require_actor_id(user, "teacher_id")
        base_where.append("mc.mentor_teacher_id = %s")
        base_params.append(my_tid)
        if student_id is not None:
            base_where.append("mc.student_id = %s")
            base_params.append(student_id)
        mentees = query_all(
            """
            SELECT
                s.student_id,
                s.student_no,
                s.real_name,
                s.avatar_color,
                s.class_id,
                ci.class_code,
                ci.class_name,
                ci.grade_year
            FROM student s
            JOIN class_info ci ON ci.class_id = s.class_id
            WHERE s.mentor_teacher_id = %s
              AND s.account_status = 'ACTIVE'
            ORDER BY ci.grade_year ASC, s.student_no ASC
            """,
            (my_tid,),
            tag="查询当前导师跨年级指导学生名册（约谈邀约下拉）",
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="RBAC 权限拦截：当前身份无法访问导师约谈记录",
        )

    scope_sql = " AND ".join(base_where)
    summary_row = (
        query_one(
            f"""
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(CASE WHEN mc.consultation_status = 'REQUESTED' THEN 1 ELSE 0 END), 0) AS requested,
                COALESCE(SUM(CASE WHEN mc.consultation_status = 'CONFIRMED' THEN 1 ELSE 0 END), 0) AS confirmed,
                COALESCE(SUM(CASE WHEN mc.consultation_status = 'COMPLETED' THEN 1 ELSE 0 END), 0) AS completed,
                COALESCE(SUM(CASE WHEN mc.consultation_status = 'CANCELLED' THEN 1 ELSE 0 END), 0) AS cancelled,
                COALESCE(SUM(CASE WHEN mc.consultation_status = 'NO_SHOW' THEN 1 ELSE 0 END), 0) AS no_show
            FROM mentor_consultation mc
            WHERE {scope_sql}
            """,
            tuple(base_params),
            tag="统计当前身份可见导师约谈各状态汇总计数",
        )
        or {}
    )
    summary = {
        "total": to_int(summary_row.get("total"), 0),
        "requested": to_int(summary_row.get("requested"), 0),
        "confirmed": to_int(summary_row.get("confirmed"), 0),
        "completed": to_int(summary_row.get("completed"), 0),
        "cancelled": to_int(summary_row.get("cancelled"), 0),
        "no_show": to_int(summary_row.get("no_show"), 0),
    }

    list_where = list(base_where)
    list_params = list(base_params)
    if norm_status:
        list_where.append("mc.consultation_status = %s")
        list_params.append(norm_status)
    pagination_sql = "LIMIT %s OFFSET %s" if offset > 0 else "LIMIT %s"
    list_params.extend([limit, offset] if offset > 0 else [limit])

    rows = query_all(
        f"""
        SELECT
            mc.consultation_id,
            mc.consultation_no,
            mc.student_id,
            mc.mentor_teacher_id,
            mc.topic_category,
            mc.topic_title,
            mc.student_agenda,
            mc.scheduled_start,
            mc.scheduled_end,
            mc.meeting_location,
            mc.consultation_status,
            mc.mentor_minutes,
            mc.follow_up_action,
            mc.student_rating,
            mc.student_feedback,
            mc.confirmed_at,
            mc.completed_at,
            mc.created_at,
            s.student_no,
            s.real_name AS student_name,
            s.avatar_color AS student_avatar_color,
            s.class_id,
            ci.class_code,
            ci.class_name,
            ci.grade_year,
            t.teacher_no AS mentor_teacher_no,
            t.real_name AS mentor_name,
            t.title_name AS mentor_title,
            t.office_room AS mentor_office,
            t.email AS mentor_email,
            t.research_area AS mentor_research_area
        FROM mentor_consultation mc
        JOIN student s ON s.student_id = mc.student_id
        JOIN class_info ci ON ci.class_id = s.class_id
        JOIN teacher t ON t.teacher_id = mc.mentor_teacher_id
        WHERE {' AND '.join(list_where)}
        ORDER BY
            CASE mc.consultation_status
                WHEN 'REQUESTED' THEN 0
                WHEN 'CONFIRMED' THEN 1
                WHEN 'COMPLETED' THEN 2
                WHEN 'NO_SHOW' THEN 3
                ELSE 4
            END,
            mc.scheduled_start DESC,
            mc.consultation_id DESC
        {pagination_sql}
        """,
        tuple(list_params),
        tag="查询导师一对一约谈明细列表（含严格身份隔离）",
    )

    return {
        "role": role,
        "consultations": [_format_consultation_row(r) for r in rows],
        "summary": summary,
        "my_mentor": my_mentor,
        "mentees": mentees,
    }


@router.get("/coverage-summary")
def get_mentoring_coverage_summary(
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    role = str(user.get("role") or "").upper()
    teacher_role_type = str(
        user.get("teacher_role_type") or user.get("role_type") or ""
    ).upper()
    if role != "TEACHER" or teacher_role_type not in {"COUNSELOR", "HEAD_TEACHER"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="RBAC 权限拦截：班级学业导师约谈覆盖率统计仅限辅导员或班主任访问",
        )

    class_id = resolve_user_class_id(user)
    class_info = _resolve_class_info(class_id, user)

    # 隐私脱敏聚合：绝不投影 student_agenda、mentor_minutes、follow_up_action 等任何私密文本
    student_rows = query_all(
        """
        SELECT
            s.student_id,
            s.student_no,
            s.real_name AS student_name,
            s.mentor_teacher_id,
            mt.real_name AS mentor_name,
            mt.title_name AS mentor_title,
            COALESCE(mc_agg.total_cnt, 0) AS consultation_count,
            COALESCE(mc_agg.effective_cnt, 0) AS effective_consultation_count,
            COALESCE(mc_agg.requested_cnt, 0) AS requested_consultation_count,
            COALESCE(mc_agg.completed_cnt, 0) AS completed_consultation_count
        FROM student s
        LEFT JOIN teacher mt ON mt.teacher_id = s.mentor_teacher_id
        LEFT JOIN (
            SELECT
                student_id,
                COUNT(*) AS total_cnt,
                SUM(CASE WHEN consultation_status IN ('CONFIRMED', 'COMPLETED') THEN 1 ELSE 0 END) AS effective_cnt,
                SUM(CASE WHEN consultation_status = 'REQUESTED' THEN 1 ELSE 0 END) AS requested_cnt,
                SUM(CASE WHEN consultation_status = 'COMPLETED' THEN 1 ELSE 0 END) AS completed_cnt
            FROM mentor_consultation
            GROUP BY student_id
        ) mc_agg ON mc_agg.student_id = s.student_id
        WHERE s.class_id = %s
          AND s.account_status = 'ACTIVE'
        ORDER BY s.student_no ASC
        """,
        (class_id,),
        tag="按班级统计本科生导师约谈覆盖率（零隐私正文脱敏聚合）",
    )

    total_students = len(student_rows)
    mentored_students = sum(1 for r in student_rows if r.get("mentor_teacher_id") is not None)
    covered_students = sum(
        1 for r in student_rows if to_int(r.get("effective_consultation_count"), 0) > 0
    )
    coverage_rate = round(covered_students * 100.0 / total_students, 2) if total_students > 0 else 0.0
    mentored_coverage_rate = (
        round(covered_students * 100.0 / mentored_students, 2) if mentored_students > 0 else 0.0
    )

    uncovered_students = [
        {
            "student_id": to_int(r["student_id"]),
            "student_no": str(r.get("student_no") or ""),
            "student_name": str(r.get("student_name") or ""),
            "mentor_name": r.get("mentor_name"),
            "mentor_title": r.get("mentor_title"),
            "consultation_count": to_int(r.get("consultation_count"), 0),
            "effective_consultation_count": to_int(r.get("effective_consultation_count"), 0),
            "requested_consultation_count": to_int(r.get("requested_consultation_count"), 0),
        }
        for r in student_rows
        if to_int(r.get("effective_consultation_count"), 0) == 0
    ]

    return {
        "class_id": class_id,
        "class_info": class_info,
        "total_students": total_students,
        "mentored_students": mentored_students,
        "covered_students": covered_students,
        "uncovered_count": len(uncovered_students),
        "coverage_rate": coverage_rate,
        "mentored_coverage_rate": mentored_coverage_rate,
        "uncovered_students": uncovered_students,
    }


@router.post("/consultations")
def create_student_consultation(
    body: CreateConsultationRequest,
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    my_sid = require_actor_id(user, "student_id")
    topic_category = _validate_topic_category(body.topic_category)
    topic_title = body.topic_title.strip()
    student_agenda = body.student_agenda.strip()
    meeting_location = body.meeting_location.strip()
    if len(topic_title) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="约谈议题标题至少填写 2 个字")
    if len(student_agenda) < 4:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="预约提纲与待解问题至少填写 4 个字")
    if len(meeting_location) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请填写约谈地点或线上会议室")

    scheduled_start, scheduled_end = _validate_time_range(body.scheduled_start, body.scheduled_end)

    # 零越权强校验：直接从 student 表读取服务端权威绑定导师 ID，忽略前端任何伪造字段
    stu_row = query_one(
        "SELECT student_id, mentor_teacher_id FROM student WHERE student_id = %s LIMIT 1",
        (my_sid,),
        tag="服务端校验学生本人绑定学业导师 ID",
    )
    if not stu_row or not stu_row.get("mentor_teacher_id"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="您当前尚未分配学业导师，请联系辅导员协助配对",
        )
    mentor_teacher_id = to_int(stu_row["mentor_teacher_id"])

    try:
        with transaction(tag="TX_STUDENT_CREATE_CONSULTATION") as tx:
            new_id, consultation_no = _insert_consultation_with_unique_no(
                tx,
                student_id=my_sid,
                mentor_teacher_id=mentor_teacher_id,
                topic_category=topic_category,
                topic_title=topic_title,
                student_agenda=student_agenda,
                scheduled_start=scheduled_start,
                scheduled_end=scheduled_end,
                meeting_location=meeting_location,
                tag="INSERT_MENTOR_CONSULTATION_BY_STUDENT",
            )
    except DatabaseTriggerError as exc:
        if _is_schedule_conflict_error(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=exc.message,
            ) from exc
        raise

    return {
        "consultation_id": new_id,
        "consultation_no": consultation_no,
        "student_id": my_sid,
        "mentor_teacher_id": mentor_teacher_id,
        "consultation_status": "REQUESTED",
        "message": f"导师约谈预约（{consultation_no}）已提交，等待学业导师确认排期",
    }


@router.post("/consultations/invite")
def teacher_invite_consultation(
    body: InviteConsultationRequest,
    user: Dict[str, Any] = Depends(require_teacher),
) -> Dict[str, Any]:
    teacher_id = require_actor_id(user, "teacher_id")
    topic_category = _validate_topic_category(body.topic_category)
    topic_title = body.topic_title.strip()
    student_agenda = body.student_agenda.strip()
    meeting_location = body.meeting_location.strip()
    if len(topic_title) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="约谈议题标题至少填写 2 个字")
    if len(student_agenda) < 4:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="邀约议题与准备提纲至少填写 4 个字")
    if len(meeting_location) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请填写约谈地点或线上会议室")

    scheduled_start, scheduled_end = _validate_time_range(body.scheduled_start, body.scheduled_end)

    teacher_row = query_one(
        "SELECT teacher_id, class_id, role_type, real_name FROM teacher WHERE teacher_id = %s LIMIT 1",
        (teacher_id,),
        tag="核验发起邀约教师职责类型与主责班级",
    )
    if not teacher_row:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="未找到当前指导教师档案")

    target_stu = query_one(
        "SELECT student_id, class_id, real_name, mentor_teacher_id, account_status FROM student WHERE student_id = %s LIMIT 1",
        (body.student_id,),
        tag="核验受邀学生导师归属与班级信息",
    )
    if not target_stu:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到目标学生记录 (student_id={body.student_id})",
        )

    teacher_role = str(teacher_row.get("role_type") or "").upper()
    is_own_mentee = (
        target_stu.get("mentor_teacher_id") is not None
        and to_int(target_stu["mentor_teacher_id"]) == teacher_id
    )
    is_counselor = teacher_role == "COUNSELOR"
    is_class_head_teacher = (
        teacher_role == "HEAD_TEACHER"
        and to_int(target_stu.get("class_id")) == to_int(teacher_row.get("class_id"))
    )
    if not (is_own_mentee or is_counselor or is_class_head_teacher):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="RBAC 权限拦截：仅可向本人指导学生、或本班/所负责年级学生发起约谈邀约",
        )

    try:
        with transaction(tag="TX_TEACHER_INVITE_CONSULTATION") as tx:
            new_id, consultation_no = _insert_consultation_with_unique_no(
                tx,
                student_id=body.student_id,
                mentor_teacher_id=teacher_id,
                topic_category=topic_category,
                topic_title=topic_title,
                student_agenda=student_agenda,
                scheduled_start=scheduled_start,
                scheduled_end=scheduled_end,
                meeting_location=meeting_location,
                tag="INSERT_MENTOR_CONSULTATION_BY_TEACHER_INVITE",
            )
            # 同一事务内由 REQUESTED 推进为 CONFIRMED，使 trg_cdc_after_consult_update 自然写入 CDC 审计哈希链
            tx.execute_write(
                """
                UPDATE mentor_consultation
                SET consultation_status = 'CONFIRMED',
                    confirmed_at = NOW()
                WHERE consultation_id = %s
                  AND consultation_status = 'REQUESTED'
                """,
                (new_id,),
                tag="CONFIRM_TEACHER_INVITED_CONSULTATION_FOR_CDC",
            )
    except DatabaseTriggerError as exc:
        if _is_schedule_conflict_error(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=exc.message,
            ) from exc
        raise

    return {
        "consultation_id": new_id,
        "consultation_no": consultation_no,
        "student_id": body.student_id,
        "student_name": target_stu.get("real_name"),
        "mentor_teacher_id": teacher_id,
        "consultation_status": "CONFIRMED",
        "message": f"已向 {target_stu.get('real_name')} 发起导师约谈邀约（{consultation_no}）并确认排期",
    }


@router.patch("/consultations/{consultation_id}/confirm")
def confirm_consultation(
    consultation_id: int,
    body: Optional[ConfirmConsultationRequest] = Body(default=None),
    user: Dict[str, Any] = Depends(require_teacher),
) -> Dict[str, Any]:
    teacher_id = require_actor_id(user, "teacher_id")

    try:
        with transaction(tag="TX_CONFIRM_CONSULTATION") as tx:
            row = tx.query_one(
                """
                SELECT
                    consultation_id,
                    consultation_no,
                    mentor_teacher_id,
                    scheduled_start,
                    scheduled_end,
                    meeting_location,
                    consultation_status
                FROM mentor_consultation
                WHERE consultation_id = %s
                FOR UPDATE
                """,
                (consultation_id,),
                tag="LOCK_MENTOR_CONSULTATION_FOR_CONFIRM",
            )
            if not row:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"未找到导师约谈记录 (consultation_id={consultation_id})",
                )
            if to_int(row.get("mentor_teacher_id")) != teacher_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="RBAC 权限拦截：仅对应指导导师本人可确认该约谈预约",
                )
            if row.get("consultation_status") != "REQUESTED":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"该约谈当前状态为 {row.get('consultation_status')}，仅待确认（REQUESTED）预约可执行确认",
                )

            final_start = (
                normalize_datetime_str(body.scheduled_start, "调整后开始时间")
                if (body and body.scheduled_start and body.scheduled_start.strip())
                else str(row["scheduled_start"])
            )
            final_end = (
                normalize_datetime_str(body.scheduled_end, "调整后结束时间")
                if (body and body.scheduled_end and body.scheduled_end.strip())
                else str(row["scheduled_end"])
            )
            if not final_start or not final_end or final_end <= final_start:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="调整后的约谈结束时间必须晚于开始时间",
                )

            final_location = (
                body.meeting_location.strip()
                if (body and body.meeting_location and body.meeting_location.strip())
                else str(row["meeting_location"])
            )

            affected = tx.execute_write(
                """
                UPDATE mentor_consultation
                SET scheduled_start = %s,
                    scheduled_end = %s,
                    meeting_location = %s,
                    consultation_status = 'CONFIRMED',
                    confirmed_at = NOW()
                WHERE consultation_id = %s
                  AND mentor_teacher_id = %s
                  AND consultation_status = 'REQUESTED'
                """,
                (final_start, final_end, final_location, consultation_id, teacher_id),
                tag="MENTOR_CONFIRM_CONSULTATION",
            )
            if affected == 0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="该约谈预约状态已变更，无需重复确认",
                )
    except DatabaseTriggerError as exc:
        if _is_schedule_conflict_error(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=exc.message,
            ) from exc
        raise

    return {
        "consultation_id": consultation_id,
        "consultation_no": row["consultation_no"],
        "consultation_status": "CONFIRMED",
        "scheduled_start": final_start,
        "scheduled_end": final_end,
        "meeting_location": final_location,
        "message": f"已确认导师约谈（{row['consultation_no']}）排期",
    }


@router.patch("/consultations/{consultation_id}/complete")
def complete_consultation(
    consultation_id: int,
    body: CompleteConsultationRequest,
    user: Dict[str, Any] = Depends(require_teacher),
) -> Dict[str, Any]:
    teacher_id = require_actor_id(user, "teacher_id")
    outcome = first_non_empty(body.outcome, default="COMPLETED").upper()
    if outcome not in _VALID_COMPLETE_OUTCOMES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="约谈结项结果仅支持 COMPLETED（已完成）或 NO_SHOW（学生爽约）",
        )

    minutes_clean = (body.mentor_minutes or "").strip()
    if outcome == "COMPLETED" and len(minutes_clean) < 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="归档已完成约谈时，导师指导纪要（mentor_minutes）必填且不少于 5 个字",
        )
    final_minutes: Optional[str] = minutes_clean if minutes_clean else None
    final_follow_up: Optional[str] = (body.follow_up_action or "").strip() or None

    with transaction(tag="TX_COMPLETE_CONSULTATION") as tx:
        row = tx.query_one(
            """
            SELECT
                consultation_id,
                consultation_no,
                mentor_teacher_id,
                consultation_status
            FROM mentor_consultation
            WHERE consultation_id = %s
            FOR UPDATE
            """,
            (consultation_id,),
            tag="LOCK_MENTOR_CONSULTATION_FOR_COMPLETE",
        )
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到导师约谈记录 (consultation_id={consultation_id})",
            )
        if to_int(row.get("mentor_teacher_id")) != teacher_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="RBAC 权限拦截：仅对应指导导师本人可归档该约谈记录",
            )
        if row.get("consultation_status") != "CONFIRMED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"该约谈当前状态为 {row.get('consultation_status')}，仅已确认（CONFIRMED）约谈可执行结项归档",
            )

        affected = tx.execute_write(
            """
            UPDATE mentor_consultation
            SET consultation_status = %s,
                mentor_minutes = %s,
                follow_up_action = %s,
                completed_at = NOW()
            WHERE consultation_id = %s
              AND mentor_teacher_id = %s
              AND consultation_status = 'CONFIRMED'
            """,
            (outcome, final_minutes, final_follow_up, consultation_id, teacher_id),
            tag="MENTOR_COMPLETE_CONSULTATION",
        )
        if affected == 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="该约谈记录已完成归档，请勿重复操作",
            )

    return {
        "consultation_id": consultation_id,
        "consultation_no": row["consultation_no"],
        "consultation_status": outcome,
        "message": (
            f"导师约谈（{row['consultation_no']}）指导纪要已归档并写入审计哈希链"
            if outcome == "COMPLETED"
            else f"已将约谈（{row['consultation_no']}）标记为爽约（NO_SHOW）并写入审计哈希链"
        ),
    }


@router.patch("/consultations/{consultation_id}/rate")
def rate_consultation(
    consultation_id: int,
    body: RateConsultationRequest,
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    my_sid = require_actor_id(user, "student_id")
    feedback_clean = (body.student_feedback or "").strip()
    if len(feedback_clean) > 255:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="学生复盘反馈不能超过 255 个字符",
        )
    final_feedback: Optional[str] = feedback_clean if feedback_clean else None

    with transaction(tag="TX_RATE_CONSULTATION") as tx:
        row = tx.query_one(
            """
            SELECT
                consultation_id,
                consultation_no,
                student_id,
                consultation_status
            FROM mentor_consultation
            WHERE consultation_id = %s
            FOR UPDATE
            """,
            (consultation_id,),
            tag="LOCK_MENTOR_CONSULTATION_FOR_RATE",
        )
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到导师约谈记录 (consultation_id={consultation_id})",
            )
        if to_int(row.get("student_id")) != my_sid:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="RBAC 权限拦截：仅预约学生本人可评价本次导师约谈",
            )
        if row.get("consultation_status") != "COMPLETED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="仅已完成归档（COMPLETED）的导师约谈可提交评分与反馈",
            )

        tx.execute_write(
            """
            UPDATE mentor_consultation
            SET student_rating = %s,
                student_feedback = %s
            WHERE consultation_id = %s
              AND student_id = %s
              AND consultation_status = 'COMPLETED'
            """,
            (body.student_rating, final_feedback, consultation_id, my_sid),
            tag="STUDENT_RATE_CONSULTATION",
        )

    return {
        "consultation_id": consultation_id,
        "consultation_no": row["consultation_no"],
        "student_rating": body.student_rating,
        "student_feedback": final_feedback,
        "message": "已提交本次导师约谈满意度评分与复盘反馈",
    }


@router.post("/consultations/{consultation_id}/cancel")
def cancel_consultation(
    consultation_id: int,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    role = str(user.get("role") or "").upper()
    row = query_one(
        """
        SELECT
            consultation_id,
            consultation_no,
            student_id,
            mentor_teacher_id,
            consultation_status
        FROM mentor_consultation
        WHERE consultation_id = %s
        LIMIT 1
        """,
        (consultation_id,),
        tag="核验待取消导师约谈归属与状态",
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到导师约谈记录 (consultation_id={consultation_id})",
        )

    if role in {"STUDENT", "COMMITTEE"}:
        actor_id = require_actor_id(user, "student_id")
        if to_int(row.get("student_id")) != actor_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="RBAC 权限拦截：仅预约学生本人或对应导师可取消该约谈",
            )
        proc_role = "STUDENT"
    elif role == "TEACHER":
        actor_id = require_actor_id(user, "teacher_id")
        if to_int(row.get("mentor_teacher_id")) != actor_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="RBAC 权限拦截：仅预约学生本人或对应导师可取消该约谈",
            )
        proc_role = "TEACHER"
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="RBAC 权限拦截：当前身份无权取消导师约谈",
        )

    if row.get("consultation_status") not in {"REQUESTED", "CONFIRMED"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="仅待确认（REQUESTED）或已确认（CONFIRMED）的导师约谈允许取消",
        )

    call_proc(
        "sp_cancel_consultation_safe",
        (consultation_id, proc_role, actor_id),
        tag="SP_CANCEL_CONSULTATION_SAFE",
    )

    return {
        "ok": True,
        "consultation_id": consultation_id,
        "consultation_no": row["consultation_no"],
        "consultation_status": "CANCELLED",
        "message": f"导师约谈（{row['consultation_no']}）已安全取消并记录审计链",
    }
