"""认证登录、学生注册、密码管理、个人工作台与数据驾驶舱路由。"""

from __future__ import annotations

import logging
import re
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from backend.auth import (
    compute_pwd_fingerprint,
    create_access_token,
    get_current_user,
    hash_password,
    invalidate_class_list_cache,
    load_committee_by_position,
    load_student_by_no,
    load_teacher_by_identifier,
    load_teacher_by_no,
    needs_password_rehash,
    normalize_person_name,
    require_teacher,
    resolve_actor_from_db,
    strip_private_fields,
    verify_password,
)
from backend.db import call_proc, execute_write, query_all, query_one, query_scalar, transaction
from backend.services.cache_invalidator import invalidate_class_read_caches, read_cache
from backend.services.chronicle_service import (
    fetch_class_engagement_ranking_cached,
    fetch_student_attendance_rate_safe,
    fetch_student_self_engagement_row,
)
from backend.services.finance_summary import get_fund_account_and_identity
from backend.services.rate_limit import api_rate_limiter, extract_client_ip, login_rate_limiter
from backend.utils import (
    auto_close_expired_activities_throttled,
    first_non_empty,
    is_counselor_user,
    resolve_user_class_id,
    sql_in_placeholders,
    to_float,
    to_int,
)

logger = logging.getLogger("szu_ieee.dashboard_auth")
router = APIRouter(tags=["Auth & Dashboard"])

_STUDENT_NO_RE = re.compile(r"^202[2-7]\d{6}$")
_PHONE_RE = re.compile(r"^1[3-9]\d{9}$")
_LANDLINE_RE = re.compile(r"^0\d{2,3}-\d{7,8}$")
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_GENDER_MAP = {"M": "M", "F": "F", "男": "M", "女": "F", "MALE": "M", "FEMALE": "F"}

_DB_KERNEL_HEALTH_TTL_SECONDS: float = 60.0
_DASHBOARD_READ_CACHE_TTL: float = 15.0
_DB_KERNEL_HEALTH_LOCK = threading.Lock()
_DB_KERNEL_HEALTH_CACHE: Optional[Tuple[float, Dict[str, Any]]] = None

_INBOX_URGENCY_RANK: Dict[str, int] = {"HIGH": 0, "MEDIUM": 1, "NORMAL": 2}
_LEAVE_TYPE_LABEL: Dict[str, str] = {"SICK": "病假", "PERSONAL": "事假", "COMPETITION": "竞赛公假"}
_CONSULT_TOPIC_LABEL: Dict[str, str] = {
    "ACADEMIC_PLAN": "培养方案与选课规划",
    "RESEARCH_LAB": "科研进组与实验研讨",
    "COMPETITION": "学科竞赛与大创指导",
    "CAREER_GROWTH": "深造就业与成长规划",
    "CARE_CHECKIN": "学业关怀与状态谈心",
}
_DEMO_ROLE_TO_DB_ROLE: Dict[str, str] = {
    "COMMITTEE": "role_committee",
    "STUDENT": "role_student",
    "TEACHER": "role_teacher",
}
_DEMO_TEACHER_ROLE_CN: Dict[str, str] = {
    "HEAD_TEACHER": "班主任",
    "COUNSELOR": "辅导员",
    "ACADEMIC_ADVISOR": "学业导师",
}


def _lazy_auto_close_expired() -> bool:
    """委托公共 60s TTL 节流器执行过期活动与投票自动归档巡检。"""
    return auto_close_expired_activities_throttled()


class LoginRequest(BaseModel):
    account: Optional[str] = Field(default=None, description="学号/教工号/教师姓名")
    username: Optional[str] = Field(default=None, description="兼容字段：登录账号")
    account_no: Optional[str] = Field(default=None, description="兼容字段：学号/工号")
    password: str = Field(..., min_length=1, description="明文登录密码")
    login_type: Optional[str] = Field(default="AUTO", description="AUTO / COMMITTEE / STUDENT / TEACHER")
    expected_role: Optional[str] = Field(default=None, description="三角色门禁校验：STUDENT / COMMITTEE / TEACHER")


class RegisterStudentRequest(BaseModel):
    student_no: str = Field(..., min_length=1, max_length=32, description="10位本科生学号")
    real_name: str = Field(..., min_length=1, max_length=50, description="学生真实姓名")
    password: str = Field(..., min_length=1, max_length=64, description="登录密码（至少6位）")
    class_id: int = Field(default=1, ge=1, description="所属班级 ID")
    gender: str = Field(default="M", description="性别：M / F")
    phone: Optional[str] = Field(default=None, max_length=20, description="手机号（可选）")
    email: Optional[str] = Field(default=None, max_length=100, description="校园邮箱（可选）")
    dorm_room: Optional[str] = Field(default=None, max_length=50, description="宿舍房间号（可选）")


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(..., min_length=1, description="原登录密码")
    new_password: str = Field(..., min_length=1, max_length=64, description="新登录密码（至少6位）")


class UpdateProfileRequest(BaseModel):
    phone: Optional[str] = Field(
        default=None,
        max_length=20,
        description="联系方式（学生：11位手机号或空；教师：11位手机号/区号座机或空）",
    )
    email: Optional[str] = Field(default=None, max_length=100, description="电子邮箱")
    avatar_color: Optional[str] = Field(
        default=None,
        max_length=20,
        description="头像主题色 #RRGGBB（仅学生/班委）",
    )
    office_location: Optional[str] = Field(
        default=None,
        max_length=80,
        description="办公地点（仅教师，写入 teacher.office_room）",
    )
    office_room: Optional[str] = Field(
        default=None,
        max_length=80,
        description="兼容字段：办公地点（仅教师）",
    )


class QuickSwitchRequest(BaseModel):
    role_key: Optional[str] = Field(default=None, description="预设角色标识或真实学号/工号")
    actor: Optional[str] = Field(default=None, description="兼容字段：沙盒 actor 标识")
    key: Optional[str] = Field(default=None, description="兼容字段：角色 key")
    account: Optional[str] = Field(default=None, description="兼容字段：指定学号或教工号")
    login_type: Optional[str] = Field(default=None, description="可选视角覆盖")


_DEMO_ACCOUNT_PRESETS: Tuple[Dict[str, Any], ...] = (
    {
        "role_key": "committee_monitor",
        "key": "monitor",
        "actor": "committee_monitor",
        "lookup": "STUDENT",
        "account": "2024401016",
        "prefer_student": False,
        "badge_class": "badge-role-committee",
        "highlight": "统筹全权 (ALL) · 2024级班长顾景行（导师林启明），组织活动、签到结算与通知督办",
    },
    {
        "role_key": "committee_finance",
        "key": "life_committee",
        "actor": "committee_finance",
        "lookup": "STUDENT",
        "account": "2024012007",
        "prefer_student": False,
        "badge_class": "badge-role-committee",
        "highlight": "财务专权 (FINANCE) · 2024级生活委员沈嘉言（AIC国赛一等奖，导师韩修远），主管班费与预算",
    },
    {
        "role_key": "committee_study",
        "key": "study_committee",
        "actor": "committee_study",
        "lookup": "STUDENT",
        "account": "2024401027",
        "prefer_student": False,
        "badge_class": "badge-role-committee",
        "highlight": "学风科创 (ACADEMIC) · 2024级学习委员贺清扬（导师韩修远），智算实训与评优评先发起",
    },
    {
        "role_key": "student_rep",
        "key": "student",
        "actor": "student_rep",
        "lookup": "STUDENT",
        "account": "2024150065",
        "prefer_student": True,
        "badge_class": "badge-role-student",
        "highlight": "普通学子视角 · 2024级许明川（导师程砚秋），体验满员抢报拦截、口令签到、请假与限额投票",
    },
    {
        "role_key": "counselor",
        "key": "counselor",
        "actor": "counselor",
        "lookup": "TEACHER",
        "account": "T2024001",
        "prefer_student": False,
        "badge_class": "badge-role-teacher",
        "highlight": "三届统筹终审 · 专职辅导员陆承安，一键切换2024/2025/2026三级审批报销请假与评优",
    },
    {
        "role_key": "head_teacher",
        "key": "teacher",
        "actor": "head_teacher",
        "lookup": "TEACHER",
        "account": "T2016001",
        "prefer_student": False,
        "badge_class": "badge-role-teacher",
        "highlight": "执行班主任 · 方致远教授（国家杰青 / IEEE Fellow），跨年级督导科研培养与班务终审",
    },
)

_COHORT_MATRIX_FIELDS: Tuple[str, ...] = (
    "student_id",
    "student_no",
    "real_name",
    "position_name",
    "dorm_room",
    "activity_points",
    "registered_activity_count",
    "attended_session_count",
    "mandatory_notice_read",
    "mandatory_notice_total",
    "notice_confirm_rate_pct",
    "poll_votes_cast",
    "engagement_score",
    "engagement_rank",
)

_MENTEE_OVERVIEW_COLUMNS = """
    v.student_id, v.student_no, v.student_name, v.gender, v.dorm_room,
    v.class_id, v.class_code, v.class_name, v.grade_year,
    v.mentor_teacher_id, v.mentor_teacher_no, v.mentor_name,
    v.mentor_office, v.mentor_remark, v.activity_points, v.account_status,
    v.registered_activity_cnt, v.attended_session_cnt, v.pending_leave_cnt,
    v.unread_required_notice_cnt, v.unpaid_fee_cnt
""".strip()


def _load_demo_profile(spec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    lookup = spec["lookup"]
    if lookup == "TEACHER":
        return load_teacher_by_no(spec["account"], tag="加载班主任演示卡片档案")
    if lookup == "POSITION":
        return load_committee_by_position(
            spec["position_name"],
            fallback_name=spec.get("fallback_name"),
            tag="加载学习委员演示卡片档案",
        )
    return load_student_by_no(
        spec["account"],
        prefer_student_view=bool(spec.get("prefer_student")),
        tag=f"加载演示角色档案 ({spec['account']})",
    )


def _build_mentor_fields(
    extra: Dict[str, Any],
    viewer_teacher_id: Optional[int],
) -> Dict[str, Any]:
    mtid = extra.get("mentor_teacher_id")
    mtid_int = int(mtid) if mtid is not None else None
    return {
        "mentor_teacher_id": mtid_int,
        "mentor_name": extra.get("mentor_name"),
        "mentor_title": extra.get("mentor_title"),
        "mentor_remark": extra.get("mentor_remark"),
        "is_my_mentee": bool(
            viewer_teacher_id is not None and mtid_int is not None and mtid_int == int(viewer_teacher_id)
        ),
    }


def _fetch_student_personal_todos(student_id: int) -> Dict[str, Any]:
    unread_notices = query_all(
        """
        SELECT
            notice_id, title, notice_level, category_tag,
            published_at, confirm_deadline, is_overdue, publisher_display_name
        FROM v_notice_unread_tracker
        WHERE student_id = %s
        ORDER BY is_overdue DESC, published_at DESC
        """,
        (student_id,),
        tag="通过 v_notice_unread_tracker 查询个人未读必读通知",
    )

    unpaid_batches = query_all(
        """
        SELECT
            fcb.batch_id, fcb.batch_title, fcb.term_name,
            fcb.amount_per_student, fcb.due_date, fcb.batch_status, fp.pay_status
        FROM fee_payment fp
        JOIN fee_collection_batch fcb ON fcb.batch_id = fp.batch_id
        WHERE fp.student_id = %s
          AND fp.pay_status = 'UNPAID'
          AND fcb.batch_status = 'COLLECTING'
        ORDER BY fcb.due_date ASC, fcb.batch_id ASC
        """,
        (student_id,),
        tag="查询个人待缴班费批次明细",
    )
    unpaid_total = round(sum(to_float(b.get("amount_per_student")) for b in unpaid_batches), 2)

    registered_count = to_int(
        query_scalar(
            """
            SELECT COUNT(*) AS cnt
            FROM activity_registration
            WHERE student_id = %s AND reg_status = 'REGISTERED'
            """,
            (student_id,),
            default=0,
            tag="统计个人有效报名活动数",
        )
    )

    return {
        "unread_mandatory_notices": unread_notices,
        "unread_notice_count": len(unread_notices),
        "unpaid_fee_batches": unpaid_batches,
        "unpaid_fee_total_amount": unpaid_total,
        "registered_activity_count": registered_count,
    }


def _fetch_role_workspace(
    role: str,
    class_id: int,
    student_id: Optional[int],
    *,
    teacher_id: Optional[int] = None,
    teacher_role_type: Optional[str] = None,
) -> Tuple[int, Dict[str, int], int]:
    if role == "TEACHER":
        role_type_norm = str(teacher_role_type or "").upper()
        is_advisor = role_type_norm == "ACADEMIC_ADVISOR" and teacher_id is not None
        if is_advisor:
            row = query_one(
                """
                SELECT
                    (SELECT COUNT(*)
                       FROM leave_request lr
                       JOIN student s ON s.student_id = lr.student_id
                      WHERE s.mentor_teacher_id = %s AND lr.approval_status = 'PENDING') AS pending_leaves,
                    (SELECT COUNT(*)
                       FROM leave_request lr
                       JOIN student s ON s.student_id = lr.student_id
                      WHERE s.mentor_teacher_id = %s
                        AND lr.approval_status = 'APPROVED'
                        AND lr.report_back_time IS NULL
                        AND lr.end_time < NOW()) AS overdue_unreported_leaves,
                    (SELECT COUNT(*)
                       FROM fund_budget fb
                       JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
                      WHERE cfa.class_id = %s AND fb.approval_status = 'PENDING') AS pending_budgets,
                    (SELECT COUNT(*)
                       FROM expense_claim ec
                       JOIN fund_budget fb ON fb.budget_id = ec.budget_id
                       JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
                      WHERE cfa.class_id = %s AND ec.audit_status = 'PENDING') AS pending_claims,
                    (SELECT COUNT(*)
                       FROM award_candidate ac
                       JOIN award_poll ap ON ap.poll_id = ac.poll_id
                      WHERE ap.class_id = %s AND ac.qualify_status = 'PENDING') AS pending_candidates
                """,
                (int(teacher_id), int(teacher_id), class_id, class_id, class_id),
                tag="统计导师名下跨届待批/逾期请假及班级待审批队列",
            ) or {}
        else:
            row = query_one(
                """
                SELECT
                    (SELECT COUNT(*)
                       FROM leave_request lr
                       JOIN student s ON s.student_id = lr.student_id
                      WHERE s.class_id = %s AND lr.approval_status = 'PENDING') AS pending_leaves,
                    (SELECT COUNT(*)
                       FROM leave_request lr
                       JOIN student s ON s.student_id = lr.student_id
                      WHERE s.class_id = %s
                        AND lr.approval_status = 'APPROVED'
                        AND lr.report_back_time IS NULL
                        AND lr.end_time < NOW()) AS overdue_unreported_leaves,
                    (SELECT COUNT(*)
                       FROM fund_budget fb
                       JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
                      WHERE cfa.class_id = %s AND fb.approval_status = 'PENDING') AS pending_budgets,
                    (SELECT COUNT(*)
                       FROM expense_claim ec
                       JOIN fund_budget fb ON fb.budget_id = ec.budget_id
                       JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
                      WHERE cfa.class_id = %s AND ec.audit_status = 'PENDING') AS pending_claims,
                    (SELECT COUNT(*)
                       FROM award_candidate ac
                       JOIN award_poll ap ON ap.poll_id = ac.poll_id
                      WHERE ap.class_id = %s AND ac.qualify_status = 'PENDING') AS pending_candidates
                """,
                (class_id, class_id, class_id, class_id, class_id),
                tag="统计指导教师四大待审批事项队列及逾期未销假计数",
            ) or {}
        pending_leaves = to_int(row.get("pending_leaves"))
        overdue_leaves = to_int(row.get("overdue_unreported_leaves"))
        pending_budgets = to_int(row.get("pending_budgets"))
        pending_claims = to_int(row.get("pending_claims"))
        pending_candidates = to_int(row.get("pending_candidates"))
        total = pending_leaves + pending_budgets + pending_claims + pending_candidates
        return (
            total,
            {
                "leave_requests": pending_leaves,
                "overdue_unreported_leaves": overdue_leaves,
                "fund_budgets": pending_budgets,
                "expense_claims": pending_claims,
                "award_candidates": pending_candidates,
                "total": total,
            },
            overdue_leaves,
        )

    if role == "COMMITTEE":
        row = query_one(
            """
            SELECT
                (SELECT COUNT(*)
                   FROM checkin_session cs
                   JOIN activity a ON a.activity_id = cs.activity_id
                  WHERE a.class_id = %s AND cs.session_status = 'ACTIVE') AS active_checkin_sessions,
                (SELECT COUNT(*)
                   FROM fee_payment fp
                   JOIN fee_collection_batch fcb ON fcb.batch_id = fp.batch_id
                   JOIN class_fund_account cfa ON cfa.account_id = fcb.account_id
                  WHERE cfa.class_id = %s AND fcb.batch_status = 'COLLECTING' AND fp.pay_status = 'UNPAID') AS unconfirmed_fee_payments,
                GREATEST(
                    (SELECT COUNT(*)
                       FROM notice
                      WHERE class_id = %s AND require_confirm = 1)
                    * (SELECT COUNT(*)
                         FROM student
                        WHERE class_id = %s AND account_status = 'ACTIVE')
                    - (SELECT COUNT(*)
                         FROM notice n
                         JOIN notice_read nr ON nr.notice_id = n.notice_id
                         JOIN student s ON s.student_id = nr.student_id
                        WHERE n.class_id = %s
                          AND n.require_confirm = 1
                          AND s.class_id = %s
                          AND s.account_status = 'ACTIVE'),
                    0
                ) AS class_unread_receipts,
                lr_self.my_pending_leaves,
                lr_self.my_unreported_leaves,
                lr_self.my_overdue_leaves
            FROM (
                SELECT
                    COALESCE(SUM(CASE WHEN approval_status = 'PENDING' THEN 1 ELSE 0 END), 0) AS my_pending_leaves,
                    COALESCE(SUM(CASE WHEN approval_status = 'APPROVED' AND report_back_time IS NULL THEN 1 ELSE 0 END), 0) AS my_unreported_leaves,
                    COALESCE(SUM(CASE WHEN approval_status = 'APPROVED' AND report_back_time IS NULL AND end_time < NOW() THEN 1 ELSE 0 END), 0) AS my_overdue_leaves
                FROM leave_request
                WHERE student_id = %s
            ) lr_self
            """,
            (class_id, class_id, class_id, class_id, class_id, class_id, student_id or 0),
            tag="统计班委待结算考勤、索引差集待督办通知及本人请假进度",
        ) or {}
        active_sessions = to_int(row.get("active_checkin_sessions"))
        unconfirmed_fees = to_int(row.get("unconfirmed_fee_payments"))
        class_unread = to_int(row.get("class_unread_receipts"))
        my_pending_leaves = to_int(row.get("my_pending_leaves"))
        my_unreported_leaves = to_int(row.get("my_unreported_leaves"))
        my_overdue_leaves = to_int(row.get("my_overdue_leaves"))
        total = active_sessions + unconfirmed_fees
        return (
            total,
            {
                "active_checkin_sessions": active_sessions,
                "unconfirmed_fee_payments": unconfirmed_fees,
                "class_unread_receipts": class_unread,
                "my_pending_leaves": my_pending_leaves,
                "my_unreported_leaves": my_unreported_leaves,
                "overdue_unreported_leaves": my_overdue_leaves,
                "leave_requests": my_pending_leaves + my_unreported_leaves,
                "total": total,
            },
            my_overdue_leaves,
        )

    if student_id:
        row = query_one(
            """
            SELECT
                lr.my_pending_leaves,
                lr.my_unreported_leaves,
                lr.my_overdue_leaves,
                ec.my_claim_count,
                ec.my_pending_claims
            FROM (
                SELECT
                    COALESCE(SUM(CASE WHEN approval_status = 'PENDING' THEN 1 ELSE 0 END), 0) AS my_pending_leaves,
                    COALESCE(SUM(CASE WHEN approval_status = 'APPROVED' AND report_back_time IS NULL THEN 1 ELSE 0 END), 0) AS my_unreported_leaves,
                    COALESCE(SUM(CASE WHEN approval_status = 'APPROVED' AND report_back_time IS NULL AND end_time < NOW() THEN 1 ELSE 0 END), 0) AS my_overdue_leaves
                FROM leave_request
                WHERE student_id = %s
            ) lr
            CROSS JOIN (
                SELECT
                    COUNT(*) AS my_claim_count,
                    COALESCE(SUM(CASE WHEN audit_status = 'PENDING' THEN 1 ELSE 0 END), 0) AS my_pending_claims
                FROM expense_claim
                WHERE applicant_id = %s
            ) ec
            """,
            (student_id, student_id),
            tag="统计学生个人待批、待销假与逾期未销假请假单及本人班费申请进度",
        ) or {}
        pending_leaves = to_int(row.get("my_pending_leaves"))
        unreported_leaves = to_int(row.get("my_unreported_leaves"))
        overdue_leaves = to_int(row.get("my_overdue_leaves"))
        total = pending_leaves + unreported_leaves
        return (
            total,
            {
                "my_pending_leaves": pending_leaves,
                "my_unreported_leaves": unreported_leaves,
                "overdue_unreported_leaves": overdue_leaves,
                "my_claim_count": to_int(row.get("my_claim_count")),
                "my_pending_claims": to_int(row.get("my_pending_claims")),
                "leave_requests": total,
                "total": total,
            },
            overdue_leaves,
        )

    return 0, {}, 0


def _fetch_class_overview(class_id: int) -> Dict[str, Any]:
    class_overview = query_one(
        """
        SELECT
            ci.class_id, ci.class_code, ci.class_name, ci.grade_year,
            ci.major_name, ci.department_name, ci.student_count,
            ci.advisor_summary, ci.created_at,
            (SELECT COUNT(*)
               FROM committee_member cm
               JOIN student s ON s.student_id = cm.student_id
              WHERE s.class_id = ci.class_id AND cm.is_active = 1) AS active_committee_count,
            (SELECT COUNT(*)
               FROM teacher t
              WHERE t.class_id = ci.class_id
                 OR t.role_type = 'COUNSELOR'
                 OR t.teacher_id = 2
                 OR EXISTS (
                     SELECT 1 FROM student s
                     WHERE s.class_id = ci.class_id AND s.mentor_teacher_id = t.teacher_id
                 )) AS advisor_teacher_count
        FROM class_info ci
        WHERE ci.class_id = %s
        """,
        (class_id,),
        tag="查询班级基础概况与班委导师编制",
    )
    if not class_overview:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到班级记录 (class_id={class_id})",
        )
    return class_overview


def _fetch_activity_stats(class_id: int) -> Dict[str, Any]:
    # 单次 CTE 合并活动态势、归档出勤率与实名考勤分布，避免重复扫描 activity
    agg_row = query_one(
        """
        WITH class_acts AS (
            SELECT activity_id, activity_status, current_participants
            FROM activity
            WHERE class_id = %s
        ),
        act_agg AS (
            SELECT
                COUNT(*) AS total_activities,
                COALESCE(SUM(CASE WHEN activity_status IN ('OPEN', 'FULL') THEN 1 ELSE 0 END), 0) AS ongoing_activities,
                COALESCE(SUM(CASE WHEN activity_status = 'OPEN' THEN 1 ELSE 0 END), 0) AS open_activities,
                COALESCE(SUM(CASE WHEN activity_status = 'FULL' THEN 1 ELSE 0 END), 0) AS full_activities,
                COALESCE(SUM(CASE WHEN activity_status = 'ENDED' THEN 1 ELSE 0 END), 0) AS ended_activities,
                COALESCE(SUM(current_participants), 0) AS total_registrations
            FROM class_acts
            WHERE activity_status <> 'CANCELLED'
        ),
        summary_agg AS (
            SELECT
                ROUND(AVG(asum.attendance_rate), 2) AS summary_avg_attendance_rate,
                ROUND(AVG(asum.satisfaction_score), 2) AS avg_satisfaction_score,
                COUNT(asum.summary_id) AS archived_summary_count
            FROM activity_summary asum
            JOIN class_acts ca ON ca.activity_id = asum.activity_id
        ),
        checkin_agg AS (
            SELECT
                COUNT(*) AS total_checkin_records,
                COALESCE(SUM(CASE WHEN cr.attendance_status IN ('PRESENT', 'LATE') THEN 1 ELSE 0 END), 0) AS attended_count,
                COALESCE(SUM(CASE WHEN cr.attendance_status = 'LEAVE' THEN 1 ELSE 0 END), 0) AS leave_exempt_count,
                COALESCE(SUM(CASE WHEN cr.attendance_status = 'ABSENT' THEN 1 ELSE 0 END), 0) AS absent_count
            FROM checkin_record cr
            JOIN checkin_session cs ON cs.session_id = cr.session_id
            JOIN class_acts ca ON ca.activity_id = cs.activity_id
        )
        SELECT
            a.total_activities, a.ongoing_activities, a.open_activities,
            a.full_activities, a.ended_activities, a.total_registrations,
            s.summary_avg_attendance_rate, s.avg_satisfaction_score, s.archived_summary_count,
            c.total_checkin_records, c.attended_count, c.leave_exempt_count, c.absent_count
        FROM act_agg a
        CROSS JOIN summary_agg s
        CROSS JOIN checkin_agg c
        """,
        (class_id,),
        tag="CTE 合并汇总班级活动态势、归档满意度与考勤分布",
    ) or {}

    total_chk = to_int(agg_row.get("total_checkin_records"))
    attended_chk = to_int(agg_row.get("attended_count"))
    fallback_rate = round(attended_chk * 100.0 / total_chk, 2) if total_chk > 0 else 0.0
    avg_attendance_rate = (
        to_float(agg_row["summary_avg_attendance_rate"])
        if agg_row.get("summary_avg_attendance_rate") is not None
        else fallback_rate
    )

    category_distribution = query_all(
        """
        SELECT
            ac.category_id,
            ac.category_name,
            ac.category_name AS name,
            ac.category_code,
            ac.badge_color,
            ac.badge_color AS color,
            COUNT(a.activity_id) AS activity_count,
            COUNT(a.activity_id) AS value,
            COALESCE(SUM(a.current_participants), 0) AS participant_total
        FROM activity_category ac
        LEFT JOIN activity a
            ON a.category_id = ac.category_id
           AND a.class_id = %s
           AND a.activity_status <> 'CANCELLED'
        GROUP BY ac.category_id, ac.category_name, ac.category_code, ac.badge_color, ac.sort_order
        ORDER BY ac.sort_order ASC, ac.category_id ASC
        """,
        (class_id,),
        tag="统计各活动分类占比供 ECharts 环形图渲染",
    )

    spotlight_activities = query_all(
        """
        SELECT
            activity_id, title, subtitle, cover_tag, category_name, badge_color,
            publisher_name, publisher_position, location, start_time, reg_deadline,
            max_participants, current_participants, remaining_slots, fill_rate_pct,
            reward_points, is_mandatory, activity_status, has_summary, satisfaction_score
        FROM v_activity_overview
        WHERE class_id = %s
        ORDER BY
            CASE
                WHEN activity_status = 'FULL' THEN 0
                WHEN activity_status = 'OPEN' THEN 1
                ELSE 2
            END,
            start_time DESC
        LIMIT 6
        """,
        (class_id,),
        tag="查询 v_activity_overview 获取重点活动态势卡片",
    )

    return {
        "total_activities": to_int(agg_row.get("total_activities")),
        "ongoing_activities": to_int(agg_row.get("ongoing_activities")),
        "open_activities": to_int(agg_row.get("open_activities")),
        "full_activities": to_int(agg_row.get("full_activities")),
        "ended_activities": to_int(agg_row.get("ended_activities")),
        "total_registrations": to_int(agg_row.get("total_registrations")),
        "avg_attendance_rate": avg_attendance_rate,
        "avg_satisfaction_score": to_float(agg_row.get("avg_satisfaction_score"), 5.0),
        "archived_summary_count": to_int(agg_row.get("archived_summary_count")),
        "attendance_breakdown": {
            "total": total_chk,
            "attended": attended_chk,
            "leave_exempt": to_int(agg_row.get("leave_exempt_count")),
            "absent": to_int(agg_row.get("absent_count")),
        },
        "category_distribution": category_distribution,
        "spotlight_activities": spotlight_activities,
    }


def _fetch_budget_execution(class_id: int) -> List[Dict[str, Any]]:
    return query_all(
        """
        SELECT
            budget_id, budget_title, budget_category, term_name,
            planned_amount, used_amount, remaining_budget, execution_rate_pct,
            approval_status, applicant_name, applicant_position,
            approver_teacher_name, approved_claim_count, pending_claim_count
        FROM v_class_fund_transparency
        WHERE class_id = %s
        ORDER BY budget_id ASC
        """,
        (class_id,),
        tag="查询视图 v_class_fund_transparency 渲染专项预算执行对比柱状图",
    )


def _fetch_recent_transactions(class_id: int, limit: int = 10) -> List[Dict[str, Any]]:
    return query_all(
        """
        SELECT
            ft.trans_id, ft.trans_no, ft.trans_type, ft.amount, ft.balance_after,
            ft.ref_type, ft.ref_id, ft.counterparty, ft.summary, ft.trans_time
        FROM fund_transaction ft
        JOIN class_fund_account cfa ON cfa.account_id = ft.account_id
        WHERE cfa.class_id = %s
        ORDER BY ft.trans_time DESC
        LIMIT %s
        """,
        (class_id, limit),
        tag="走索引 idx_fund_trans_acc_time_type 零排序查询近 10 笔阳光班费不可篡改审计流水",
    )


def _fetch_student_affairs_map(
    class_id: int,
    role_upper: str,
    viewer_student_id: Optional[int],
) -> Dict[int, Dict[str, Any]]:
    """按角色边界批量聚合学生导师、待缴班费、评优入围及（非班委视角下的）请假计数。"""
    if role_upper == "STUDENT" and viewer_student_id is not None:
        sid = int(viewer_student_id)
        rows = query_all(
            """
            SELECT
                s.student_id, s.mentor_teacher_id, s.mentor_remark,
                mt.real_name AS mentor_name, mt.title_name AS mentor_title,
                COALESCE(fp_agg.unpaid_cnt, 0) AS unpaid_fee_count,
                COALESCE(ac_agg.honor_cnt, 0) AS honor_count,
                COALESCE(lr_agg.leave_cnt, 0) AS leave_count,
                COALESCE(lr_agg.pending_leave_cnt, 0) AS pending_leave_count
            FROM student s
            LEFT JOIN teacher mt ON mt.teacher_id = s.mentor_teacher_id
            LEFT JOIN (
                SELECT fp.student_id, COUNT(*) AS unpaid_cnt
                FROM fee_payment fp
                JOIN fee_collection_batch fcb ON fcb.batch_id = fp.batch_id
                WHERE fp.student_id = %s AND fp.pay_status = 'UNPAID' AND fcb.batch_status = 'COLLECTING'
                GROUP BY fp.student_id
            ) fp_agg ON fp_agg.student_id = s.student_id
            LEFT JOIN (
                SELECT student_id, COUNT(*) AS honor_cnt
                FROM award_candidate
                WHERE student_id = %s AND qualify_status = 'QUALIFIED'
                GROUP BY student_id
            ) ac_agg ON ac_agg.student_id = s.student_id
            LEFT JOIN (
                SELECT
                    student_id,
                    COUNT(*) AS leave_cnt,
                    SUM(CASE WHEN approval_status = 'PENDING' THEN 1 ELSE 0 END) AS pending_leave_cnt
                FROM leave_request
                WHERE student_id = %s
                GROUP BY student_id
            ) lr_agg ON lr_agg.student_id = s.student_id
            WHERE s.class_id = %s AND s.student_id = %s AND s.account_status = 'ACTIVE'
            """,
            (sid, sid, sid, class_id, sid),
            tag="学生视角查询本人导师、班费、评优与请假事务记录",
        )
    else:
        # 隐私不变量：仅 TEACHER 可查询全班请假表；COMMITTEE 严格禁止读取同班同学请假记录
        include_leaves = role_upper == "TEACHER"
        leave_select = (
            ", COALESCE(lr_agg.leave_cnt, 0) AS leave_count, "
            "COALESCE(lr_agg.pending_leave_cnt, 0) AS pending_leave_count"
            if include_leaves
            else ""
        )
        leave_join = (
            """
            LEFT JOIN (
                SELECT
                    lr.student_id,
                    COUNT(*) AS leave_cnt,
                    SUM(CASE WHEN lr.approval_status = 'PENDING' THEN 1 ELSE 0 END) AS pending_leave_cnt
                FROM leave_request lr
                JOIN student s2 ON s2.student_id = lr.student_id
                WHERE s2.class_id = %s
                GROUP BY lr.student_id
            ) lr_agg ON lr_agg.student_id = s.student_id
            """
            if include_leaves
            else ""
        )
        params: Tuple[Any, ...] = (
            (class_id, class_id, class_id, class_id)
            if include_leaves
            else (class_id, class_id, class_id)
        )
        # 下推 class_id 过滤到各子聚合，命中 uk_fund_account_class / idx_fee_payment_batch_status / idx_leave_stu_status_act
        rows = query_all(
            f"""
            SELECT
                s.student_id, s.mentor_teacher_id, s.mentor_remark,
                mt.real_name AS mentor_name, mt.title_name AS mentor_title,
                COALESCE(fp_agg.unpaid_cnt, 0) AS unpaid_fee_count,
                COALESCE(ac_agg.honor_cnt, 0) AS honor_count
                {leave_select}
            FROM student s
            LEFT JOIN teacher mt ON mt.teacher_id = s.mentor_teacher_id
            LEFT JOIN (
                SELECT fp.student_id, COUNT(*) AS unpaid_cnt
                FROM class_fund_account cfa
                JOIN fee_collection_batch fcb
                  ON fcb.account_id = cfa.account_id AND fcb.batch_status = 'COLLECTING'
                JOIN fee_payment fp
                  ON fp.batch_id = fcb.batch_id AND fp.pay_status = 'UNPAID'
                WHERE cfa.class_id = %s
                GROUP BY fp.student_id
            ) fp_agg ON fp_agg.student_id = s.student_id
            LEFT JOIN (
                SELECT ac.student_id, COUNT(*) AS honor_cnt
                FROM award_poll ap
                JOIN award_candidate ac
                  ON ac.poll_id = ap.poll_id AND ac.qualify_status = 'QUALIFIED'
                WHERE ap.class_id = %s
                GROUP BY ac.student_id
            ) ac_agg ON ac_agg.student_id = s.student_id
            {leave_join}
            WHERE s.class_id = %s AND s.account_status = 'ACTIVE'
            """,
            params,
            tag=(
                "教师视角批量聚合全班学生导师、班费、评优入围与请假事务记录"
                if include_leaves
                else "班委视角批量聚合全班学生导师、班费状态与评优入围记录（隔离请假隐私）"
            ),
        )

    return {int(r["student_id"]): r for r in rows if r.get("student_id") is not None}


def _refresh_engagement_mentee_flags(
    leaderboard: List[Dict[str, Any]],
    cohort_matrix: List[Dict[str, Any]],
    viewer_teacher_id: Optional[int],
) -> None:
    """按当前教师 ID 实时刷新 is_my_mentee，使同班不同教师安全共享管理端活跃度缓存。"""
    tid = int(viewer_teacher_id) if viewer_teacher_id is not None else None
    for rows in (leaderboard, cohort_matrix):
        for item in rows:
            mtid = item.get("mentor_teacher_id")
            item["is_my_mentee"] = bool(tid is not None and mtid is not None and int(mtid) == tid)


def _fetch_engagement_data(
    class_id: int,
    limit: int = 12,
    viewer_teacher_id: Optional[int] = None,
    viewer_role: str = "TEACHER",
    viewer_student_id: Optional[int] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """复用单次 sp_student_engagement_ranking 输出构造活跃榜与全班事务矩阵，并在班委视角置空敏感字段。

    隐私与缓存隔离规则：
    - 仅 TEACHER / COMMITTEE 管理视角可读写按 (class_id, role_scope, limit) 隔离的 15s 短 TTL 读缓存；
    - TEACHER 与 COMMITTEE 缓存严格物理分离（COMMITTEE 绝不触碰 leave_request 且置空 poll_votes_cast）；
    - 普通 STUDENT 绝不读取或复用管理端全班缓存。
    """
    cid = int(class_id)
    role_upper = (viewer_role or "").upper()
    is_mgmt_cacheable = role_upper in {"TEACHER", "COMMITTEE"}
    cache_key = (cid, role_upper, int(limit))

    if is_mgmt_cacheable:
        cached = read_cache.get("dashboard_engagement", cache_key)
        if cached is not None:
            leaderboard = cached["leaderboard"]
            cohort_matrix = cached["cohort_matrix"]
            _refresh_engagement_mentee_flags(leaderboard, cohort_matrix, viewer_teacher_id)
            return leaderboard, cohort_matrix

    if is_mgmt_cacheable:
        rows = fetch_class_engagement_ranking_cached(
            cid,
            ttl=_DASHBOARD_READ_CACHE_TTL,
            tag="调用存储过程 sp_student_engagement_ranking 生成综合活跃度排行",
        )
    else:
        full_ranking = call_proc(
            "sp_student_engagement_ranking",
            (cid,),
            out_count=0,
            tag="调用存储过程 sp_student_engagement_ranking 生成综合活跃度排行",
        )
        rows = list(full_ranking) if isinstance(full_ranking, list) else []

    affairs_map = _fetch_student_affairs_map(cid, role_upper, viewer_student_id)
    redact_committee_privacy = role_upper == "COMMITTEE"

    leaderboard: List[Dict[str, Any]] = []
    for r in rows[:limit]:
        extra = affairs_map.get(to_int(r.get("student_id")), {})
        entry: Dict[str, Any] = {**r, **_build_mentor_fields(extra, viewer_teacher_id)}
        if redact_committee_privacy:
            entry["poll_votes_cast"] = None
        leaderboard.append(entry)

    cohort_matrix: List[Dict[str, Any]] = []
    for row in sorted(rows, key=lambda r: str(r.get("student_no") or "")):
        extra = affairs_map.get(to_int(row.get("student_id")), {})
        unpaid_cnt = to_int(extra.get("unpaid_fee_count"))
        item: Dict[str, Any] = {
            **{field: row.get(field) for field in _COHORT_MATRIX_FIELDS},
            **_build_mentor_fields(extra, viewer_teacher_id),
            "fee_paid": unpaid_cnt == 0,
            "unpaid_fee_count": unpaid_cnt,
            "honor_count": to_int(extra.get("honor_count")),
        }
        if redact_committee_privacy:
            item["leave_count"] = None
            item["pending_leave_count"] = None
            item["poll_votes_cast"] = None
        else:
            item["leave_count"] = to_int(extra.get("leave_count"))
            item["pending_leave_count"] = to_int(extra.get("pending_leave_count"))
        cohort_matrix.append(item)

    if is_mgmt_cacheable:
        read_cache.set(
            "dashboard_engagement",
            cache_key,
            {"leaderboard": leaderboard, "cohort_matrix": cohort_matrix},
            ttl=_DASHBOARD_READ_CACHE_TTL,
            class_id=cid,
        )

    return leaderboard, cohort_matrix


def _fetch_student_self_engagement(
    class_id: int,
    student_id: int,
) -> Optional[Dict[str, Any]]:
    """普通学生驾驶舱轻量本人画像与精确 DENSE_RANK 排名查询（复用公共单人 CTE，零全班明细丢弃）。"""
    row = fetch_student_self_engagement_row(
        class_id=class_id,
        student_id=student_id,
        include_directory_meta=False,
    )
    if not row:
        return None
    affairs_map = _fetch_student_affairs_map(class_id, "STUDENT", student_id)
    extra = affairs_map.get(int(student_id), {})
    unpaid_cnt = to_int(extra.get("unpaid_fee_count"))
    return {
        **{field: row.get(field) for field in _COHORT_MATRIX_FIELDS},
        **_build_mentor_fields(extra, None),
        "fee_paid": unpaid_cnt == 0,
        "unpaid_fee_count": unpaid_cnt,
        "honor_count": to_int(extra.get("honor_count")),
        "leave_count": to_int(extra.get("leave_count")),
        "pending_leave_count": to_int(extra.get("pending_leave_count")),
    }


def _fetch_governance_summary(
    class_id: int,
    student_count: int,
    *,
    include_pending_approvals: bool = True,
) -> Dict[str, Any]:
    # 使用数学恒等式差集 (必读通知数 × 在籍活跃学生数 - 已确认回执数) 替代反连接视图与三表发布人外联
    if include_pending_approvals:
        governance_pulse = query_one(
            """
            SELECT
                (SELECT COUNT(*)
                   FROM notice
                  WHERE class_id = %s AND require_confirm = 1) AS mandatory_notice_count,
                (SELECT COUNT(*)
                   FROM student
                  WHERE class_id = %s AND account_status = 'ACTIVE') AS active_student_count,
                (SELECT COUNT(*)
                   FROM notice n
                   JOIN notice_read nr ON nr.notice_id = n.notice_id
                   JOIN student s ON s.student_id = nr.student_id
                  WHERE n.class_id = %s
                    AND n.require_confirm = 1
                    AND s.class_id = %s
                    AND s.account_status = 'ACTIVE') AS read_mandatory_slots,
                (SELECT COUNT(*)
                   FROM award_poll
                  WHERE class_id = %s AND poll_status = 'VOTING') AS active_poll_count,
                (SELECT COUNT(*)
                   FROM expense_claim ec
                   JOIN fund_budget fb ON fb.budget_id = ec.budget_id
                   JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
                  WHERE cfa.class_id = %s AND ec.audit_status = 'PENDING') AS pending_claim_count,
                (SELECT COUNT(*)
                   FROM leave_request lr
                   JOIN student s ON s.student_id = lr.student_id
                  WHERE s.class_id = %s AND lr.approval_status = 'PENDING') AS pending_leave_count
            """,
            (class_id, class_id, class_id, class_id, class_id, class_id, class_id),
            tag="通过索引差集汇总通知确认率与民主治理风控态势",
        ) or {}
    else:
        governance_pulse = query_one(
            """
            SELECT
                (SELECT COUNT(*)
                   FROM notice
                  WHERE class_id = %s AND require_confirm = 1) AS mandatory_notice_count,
                (SELECT COUNT(*)
                   FROM student
                  WHERE class_id = %s AND account_status = 'ACTIVE') AS active_student_count,
                (SELECT COUNT(*)
                   FROM notice n
                   JOIN notice_read nr ON nr.notice_id = n.notice_id
                   JOIN student s ON s.student_id = nr.student_id
                  WHERE n.class_id = %s
                    AND n.require_confirm = 1
                    AND s.class_id = %s
                    AND s.account_status = 'ACTIVE') AS read_mandatory_slots,
                (SELECT COUNT(*)
                   FROM award_poll
                  WHERE class_id = %s AND poll_status = 'VOTING') AS active_poll_count,
                0 AS pending_claim_count,
                0 AS pending_leave_count
            """,
            (class_id, class_id, class_id, class_id, class_id),
            tag="学生视角轻量汇总通知确认率与活跃投票态势（跳过管理端待审聚合）",
        ) or {}

    active_stu_cnt = to_int(governance_pulse.get("active_student_count"))
    mand_cnt = to_int(governance_pulse.get("mandatory_notice_count"))
    read_slots = to_int(governance_pulse.get("read_mandatory_slots"))
    unread_slots = max(mand_cnt * active_stu_cnt - read_slots, 0)
    stu_cnt = max(active_stu_cnt if active_stu_cnt > 0 else to_int(student_count, 32), 1)
    total_expected_receipts = mand_cnt * stu_cnt
    notice_confirm_rate = (
        round((total_expected_receipts - unread_slots) * 100.0 / total_expected_receipts, 2)
        if total_expected_receipts > 0
        else 100.0
    )
    return {
        "mandatory_notice_count": mand_cnt,
        "unread_receipt_slots": unread_slots,
        "notice_confirm_rate_pct": notice_confirm_rate,
        "active_poll_count": to_int(governance_pulse.get("active_poll_count")),
        "pending_claim_count": to_int(governance_pulse.get("pending_claim_count")),
        "pending_leave_count": to_int(governance_pulse.get("pending_leave_count")),
    }


def _clone_kernel_health(payload: Dict[str, Any]) -> Dict[str, Any]:
    return {
        **payload,
        "views": list(payload.get("views") or []),
        "procedures": list(payload.get("procedures") or []),
    }


def _fetch_db_kernel_health() -> Dict[str, Any]:
    global _DB_KERNEL_HEALTH_CACHE
    now = time.monotonic()
    cached = _DB_KERNEL_HEALTH_CACHE
    if cached is not None and (now - cached[0]) < _DB_KERNEL_HEALTH_TTL_SECONDS:
        return _clone_kernel_health(cached[1])

    with _DB_KERNEL_HEALTH_LOCK:
        now = time.monotonic()
        cached = _DB_KERNEL_HEALTH_CACHE
        if cached is not None and (now - cached[0]) < _DB_KERNEL_HEALTH_TTL_SECONDS:
            return _clone_kernel_health(cached[1])

        kernel_counts = query_one(
            """
            SELECT
                (SELECT COUNT(*)
                   FROM information_schema.TABLES
                  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE') AS table_count,
                (SELECT COUNT(*)
                   FROM information_schema.TRIGGERS
                  WHERE TRIGGER_SCHEMA = DATABASE()) AS trigger_count,
                (SELECT COUNT(DISTINCT CONCAT(TABLE_NAME, '.', INDEX_NAME))
                   FROM information_schema.STATISTICS
                  WHERE TABLE_SCHEMA = DATABASE()
                    AND INDEX_NAME <> 'PRIMARY'
                    AND INDEX_NAME NOT LIKE 'fk_%'
                    AND NON_UNIQUE = 1) AS custom_index_count,
                tc.foreign_key_count,
                tc.check_constraint_count,
                VERSION() AS mysql_version,
                DATABASE() AS schema_name
            FROM (
                SELECT
                    COALESCE(SUM(CASE WHEN CONSTRAINT_TYPE = 'FOREIGN KEY' THEN 1 ELSE 0 END), 0) AS foreign_key_count,
                    COALESCE(SUM(CASE WHEN CONSTRAINT_TYPE = 'CHECK' THEN 1 ELSE 0 END), 0) AS check_constraint_count
                FROM information_schema.TABLE_CONSTRAINTS
                WHERE TABLE_SCHEMA = DATABASE()
            ) tc
            """,
            tag="自省 information_schema 统计数据库内核对象健康指标（60s TTL 缓存）",
        ) or {}

        meta_rows = query_all(
            """
            SELECT 'VIEW' AS obj_type, TABLE_NAME AS name
            FROM information_schema.VIEWS
            WHERE TABLE_SCHEMA = DATABASE()
            UNION ALL
            SELECT 'PROC' AS obj_type, ROUTINE_NAME AS name
            FROM information_schema.ROUTINES
            WHERE ROUTINE_SCHEMA = DATABASE() AND ROUTINE_TYPE = 'PROCEDURE'
            ORDER BY obj_type ASC, name ASC
            """,
            tag="合并枚举已挂载数据库视图与存储过程清单（60s TTL 缓存）",
        )
        view_list = [r["name"] for r in meta_rows if r.get("obj_type") == "VIEW"]
        proc_list = [r["name"] for r in meta_rows if r.get("obj_type") == "PROC"]

        t_cnt = to_int(kernel_counts.get("table_count"))
        v_cnt = len(view_list)
        trg_cnt = to_int(kernel_counts.get("trigger_count"))
        sp_cnt = len(proc_list)
        idx_cnt = to_int(kernel_counts.get("custom_index_count"))

        result = {
            "schema_name": kernel_counts.get("schema_name") or "class_affairs_db",
            "mysql_version": kernel_counts.get("mysql_version") or "8.0",
            "table_count": t_cnt,
            "view_count": v_cnt,
            "trigger_count": trg_cnt,
            "procedure_count": sp_cnt,
            "custom_index_count": idx_cnt,
            "foreign_key_count": to_int(kernel_counts.get("foreign_key_count")),
            "check_constraint_count": to_int(kernel_counts.get("check_constraint_count")),
            "views": view_list,
            "procedures": proc_list,
            "badge_text": f"{t_cnt} Tables · {v_cnt} Views · {trg_cnt} Triggers · {sp_cnt} Procedures",
            "full_badge_text": f"{t_cnt} Tables · {v_cnt} Views · {trg_cnt} Triggers · {sp_cnt} Procedures · {idx_cnt} Indexes",
        }
        _DB_KERNEL_HEALTH_CACHE = (time.monotonic(), result)
        return _clone_kernel_health(result)


def _fetch_student_workbench_enrichment(
    student_id: int,
    target_class_id: int,
    class_overview: Dict[str, Any],
    my_affairs_record: Optional[Dict[str, Any]],
    current_user: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    stu_row = query_one(
        """
        SELECT
            s.student_id, s.student_no, s.real_name, s.class_id, s.dorm_room,
            s.phone, s.email, s.political_status, s.activity_points,
            s.mentor_teacher_id, s.mentor_remark,
            mt.teacher_no AS mentor_teacher_no, mt.real_name AS mentor_name,
            mt.title_name AS mentor_title, mt.role_type AS mentor_role_type,
            mt.office_room AS mentor_office, mt.phone AS mentor_phone,
            mt.email AS mentor_email, mt.research_area AS mentor_research_area
        FROM student s
        LEFT JOIN teacher mt ON mt.teacher_id = s.mentor_teacher_id
        WHERE s.student_id = %s
        """,
        (int(student_id),),
        tag="查询学生本人学业导师完整档案与备注",
    ) or {}

    counselor_row = query_one(
        """
        SELECT
            teacher_id AS counselor_teacher_id, teacher_no AS counselor_teacher_no,
            real_name AS counselor_name, title_name AS counselor_title,
            role_type AS counselor_role_type, office_room AS counselor_office,
            phone AS counselor_phone, email AS counselor_email
        FROM teacher
        WHERE role_type = 'COUNSELOR'
        ORDER BY CASE WHEN class_id = %s THEN 0 ELSE 1 END, teacher_id ASC
        LIMIT 1
        """,
        (int(target_class_id),),
        tag="查询专职辅导员办公室与联系方式",
    ) or {}

    personal_attendance_rate = fetch_student_attendance_rate_safe(int(student_id))

    my_mentor: Dict[str, Any] = {
        "mentor_teacher_id": stu_row.get("mentor_teacher_id"),
        "mentor_teacher_no": stu_row.get("mentor_teacher_no"),
        "mentor_name": stu_row.get("mentor_name"),
        "mentor_title": stu_row.get("mentor_title"),
        "mentor_role_type": stu_row.get("mentor_role_type"),
        "mentor_office": stu_row.get("mentor_office"),
        "office_room": stu_row.get("mentor_office"),
        "mentor_phone": stu_row.get("mentor_phone"),
        "phone": stu_row.get("mentor_phone"),
        "mentor_email": stu_row.get("mentor_email"),
        "email": stu_row.get("mentor_email"),
        "mentor_research_area": stu_row.get("mentor_research_area"),
        "mentor_remark": stu_row.get("mentor_remark"),
        "counselor_teacher_id": counselor_row.get("counselor_teacher_id"),
        "counselor_teacher_no": counselor_row.get("counselor_teacher_no"),
        "counselor_name": counselor_row.get("counselor_name") or "陆承安",
        "counselor_title": counselor_row.get("counselor_title") or "专职辅导员",
        "counselor_role_type": counselor_row.get("counselor_role_type") or "COUNSELOR",
        "counselor_office": counselor_row.get("counselor_office"),
        "counselor_office_room": counselor_row.get("counselor_office"),
        "counselor_phone": counselor_row.get("counselor_phone"),
        "counselor_email": counselor_row.get("counselor_email"),
    }

    raw_points = stu_row.get("activity_points")
    points_val = to_int(raw_points if raw_points is not None else current_user.get("activity_points"))

    student_profile: Dict[str, Any] = {
        "student_id": int(student_id),
        "student_no": stu_row.get("student_no") or current_user.get("student_no"),
        "real_name": stu_row.get("real_name") or current_user.get("real_name"),
        "name": stu_row.get("real_name") or current_user.get("name"),
        "class_id": to_int(stu_row.get("class_id"), target_class_id),
        "class_code": class_overview.get("class_code"),
        "class_name": class_overview.get("class_name"),
        "grade_year": class_overview.get("grade_year"),
        "dorm_room": stu_row.get("dorm_room") or current_user.get("dorm_room"),
        "phone": stu_row.get("phone") or current_user.get("phone"),
        "email": stu_row.get("email") or current_user.get("email"),
        "political_status": stu_row.get("political_status") or current_user.get("political_status"),
        "activity_points": points_val,
        "personal_attendance_rate": personal_attendance_rate,
        **my_mentor,
    }

    base_rec = my_affairs_record or {}
    my_summary: Dict[str, Any] = {
        "student_id": int(student_id),
        "student_no": student_profile["student_no"],
        "real_name": student_profile["real_name"],
        "activity_points": points_val,
        "registered_activity_count": to_int(base_rec.get("registered_activity_count")),
        "attended_session_count": to_int(base_rec.get("attended_session_count")),
        "mandatory_notice_read": to_int(base_rec.get("mandatory_notice_read")),
        "mandatory_notice_total": to_int(base_rec.get("mandatory_notice_total")),
        "notice_confirm_rate_pct": (
            to_float(base_rec.get("notice_confirm_rate_pct"))
            if base_rec.get("notice_confirm_rate_pct") is not None
            else 100.0
        ),
        "unpaid_fee_count": to_int(base_rec.get("unpaid_fee_count")),
        "honor_count": to_int(base_rec.get("honor_count")),
        "leave_count": to_int(base_rec.get("leave_count")),
        "pending_leave_count": to_int(base_rec.get("pending_leave_count")),
        "engagement_score": base_rec.get("engagement_score"),
        "engagement_rank": base_rec.get("engagement_rank"),
        "personal_attendance_rate": personal_attendance_rate,
        "mentor_name": my_mentor.get("mentor_name"),
        "mentor_title": my_mentor.get("mentor_title"),
        "mentor_role_type": my_mentor.get("mentor_role_type"),
        "mentor_office": my_mentor.get("mentor_office"),
        "mentor_phone": my_mentor.get("mentor_phone"),
        "mentor_email": my_mentor.get("mentor_email"),
        "mentor_remark": my_mentor.get("mentor_remark"),
        "counselor_name": my_mentor.get("counselor_name"),
        "counselor_office": my_mentor.get("counselor_office"),
        "counselor_phone": my_mentor.get("counselor_phone"),
        "counselor_email": my_mentor.get("counselor_email"),
    }

    return student_profile, my_mentor, my_summary


@router.post("/api/auth/login", summary="学号/教工号/教师姓名登录并签发 JWT")
def login(req: LoginRequest, request: Request) -> Dict[str, Any]:
    raw_account = first_non_empty(req.account, req.username, req.account_no)
    if not raw_account:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请输入学号、教工号或教师姓名",
        )
    norm_account = normalize_person_name(raw_account)
    client_ip = extract_client_ip(request)

    allowed, retry_after = login_rate_limiter.check_allowed(norm_account, client_ip)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"登录失败次数过多，请在 {retry_after} 秒后重试",
            headers={"Retry-After": str(retry_after)},
        )

    expected_norm = first_non_empty(req.expected_role).upper()
    login_mode = first_non_empty(req.login_type, default="AUTO").upper()
    effective_role = (
        expected_norm
        if expected_norm in {"STUDENT", "COMMITTEE", "TEACHER"}
        else (login_mode if login_mode in {"STUDENT", "COMMITTEE", "TEACHER"} else "AUTO")
    )

    prefer_teacher = effective_role == "TEACHER" or raw_account.upper().startswith("T") or not raw_account.isdigit()
    if prefer_teacher:
        profile = load_teacher_by_identifier(
            norm_account,
            include_password=True,
            tag="认证查询教工号或教师真实姓名档案",
        ) or load_student_by_no(
            raw_account,
            prefer_student_view=False,
            include_password=True,
            tag="兜底查询学生与班委档案",
        )
    else:
        profile = load_student_by_no(
            raw_account,
            prefer_student_view=False,
            include_password=True,
            tag="认证查询学号与班委任职档案",
        ) or load_teacher_by_identifier(
            norm_account,
            include_password=True,
            tag="兜底查询教师工号或姓名档案",
        )

    if not profile:
        login_rate_limiter.record_failure(norm_account, client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"账号「{raw_account}」不存在，请核对学号、教工号或教师姓名",
        )

    if not verify_password(req.password, profile.get("_password_hash")):
        login_rate_limiter.record_failure(norm_account, client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="登录密码错误，请重新输入",
        )

    if str(profile.get("status") or "ACTIVE").upper() == "SUSPENDED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="该账户当前处于冻结状态 (SUSPENDED)，请联系班主任或辅导员处理",
        )

    if effective_role == "TEACHER" and not profile.get("is_teacher"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="当前所选为「教师登录」，请使用教工号/教师姓名登录或切换对应身份",
        )
    if effective_role == "COMMITTEE" and not profile.get("is_committee"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="该学号非现任班委账号，请切换至「学生登录」",
        )
    if effective_role == "STUDENT":
        if profile.get("is_teacher"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="教工账号请切换至「教师登录」",
            )
        if profile.get("is_committee"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="该账号具有班委权限，请选择「班委登录」",
            )

    login_rate_limiter.record_success(norm_account, client_ip)
    current_pwd_hash = str(profile.get("_password_hash") or "")
    if needs_password_rehash(current_pwd_hash):
        try:
            upgraded_hash = hash_password(req.password)
            if profile.get("is_teacher") and profile.get("teacher_id"):
                execute_write(
                    "UPDATE teacher SET password_hash = %s WHERE teacher_id = %s",
                    (upgraded_hash, int(profile["teacher_id"])),
                    tag="登录成功透明升级教师密码为 PBKDF2-SHA256",
                )
                current_pwd_hash = upgraded_hash
                profile["_password_hash"] = upgraded_hash
            elif profile.get("student_id"):
                execute_write(
                    "UPDATE student SET password_hash = %s WHERE student_id = %s",
                    (upgraded_hash, int(profile["student_id"])),
                    tag="登录成功透明升级学生密码为 PBKDF2-SHA256",
                )
                current_pwd_hash = upgraded_hash
                profile["_password_hash"] = upgraded_hash
        except Exception as exc:
            logger.warning(
                "登录成功透明升级密码哈希失败 (account=%s, %s): %s",
                raw_account,
                type(exc).__name__,
                exc,
            )

    token = create_access_token(
        profile,
        pwd_fp=compute_pwd_fingerprint(current_pwd_hash) if current_pwd_hash else None,
    )
    safe_user = strip_private_fields(profile)
    return {
        "token": token,
        "access_token": token,
        "token_type": "Bearer",
        "user": safe_user,
        "available_classes": safe_user.get("available_classes") or [],
        "message": f"登录成功，欢迎回来：{safe_user['role_label']} · {safe_user['name']}",
    }


@router.post("/api/auth/register", summary="新学生自助注册建档并自动登录")
def register_student(req: RegisterStudentRequest, request: Request) -> Dict[str, Any]:
    client_ip = extract_client_ip(request)
    allowed, retry_after = api_rate_limiter.check_and_hit(
        "auth_register",
        client_ip,
        limit=30,
        window_sec=300,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"注册请求过于频繁，请在 {retry_after} 秒后重试",
            headers={"Retry-After": str(retry_after)},
        )

    student_no = (req.student_no or "").strip()
    if not _STUDENT_NO_RE.fullmatch(student_no):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请输入有效的深圳大学10位本科生学号（如 2024xxxxxx ~ 2026xxxxxx）",
        )

    real_name = normalize_person_name(req.real_name)
    if not real_name or len(real_name) > 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请输入有效的学生真实姓名（1–50 个字符）",
        )

    raw_pwd = req.password or ""
    if len(raw_pwd) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="登录密码长度不能少于 6 位",
        )

    gender = _GENDER_MAP.get((req.gender or "M").strip().upper())
    if not gender:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="性别参数不合法，请传入 'M'（男）或 'F'（女）",
        )

    target_class_id = int(req.class_id or 1)
    precheck = query_one(
        """
        SELECT
            (SELECT class_id FROM class_info WHERE class_id = %s) AS found_class_id,
            (SELECT student_id FROM student WHERE student_no = %s) AS existing_student_id
        """,
        (target_class_id, student_no),
        tag="注册核验目标班级与学号唯一性",
    ) or {}
    if not precheck.get("found_class_id"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"目标班级不存在 (class_id={target_class_id})",
        )
    if precheck.get("existing_student_id"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"学号「{student_no}」已存在，请直接登录或核对学号",
        )

    phone_val = (req.phone or "").strip()[:20]
    email_val = (req.email or "").strip()[:100] or f"{student_no}@mails.szu.edu.cn"
    dorm_val = (req.dorm_room or "").strip()[:50]
    pwd_hash = hash_password(raw_pwd)

    with transaction(tag="新学生自助注册建档事务"):
        execute_write(
            """
            INSERT INTO student (
                class_id, student_no, real_name, password_hash, gender,
                phone, email, dorm_room, activity_points, account_status
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 0, 'ACTIVE')
            """,
            (
                target_class_id,
                student_no,
                real_name,
                pwd_hash,
                gender,
                phone_val,
                email_val,
                dorm_val,
            ),
            tag="写入新注册学生学籍与账户档案",
        )
        execute_write(
            """
            UPDATE class_info
            SET student_count = (
                SELECT COUNT(*)
                FROM student
                WHERE class_id = %s AND account_status = 'ACTIVE'
            )
            WHERE class_id = %s
            """,
            (target_class_id, target_class_id),
            tag="同步更新班级在籍活跃学生人数",
        )

    invalidate_class_list_cache()
    invalidate_class_read_caches(target_class_id)

    profile = load_student_by_no(
        student_no,
        prefer_student_view=True,
        tag="注册完成后加载新学生完整档案",
    )
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="注册档案写入后加载失败，请尝试使用新账号登录",
        )

    token = create_access_token(profile, pwd_fp=compute_pwd_fingerprint(pwd_hash))
    safe_user = strip_private_fields(profile)
    return {
        "token": token,
        "access_token": token,
        "token_type": "Bearer",
        "user": safe_user,
        "available_classes": safe_user.get("available_classes") or [],
        "message": f"注册成功，已自动登录：{safe_user.get('class_name') or '荣誉班'} · {safe_user['name']}",
    }


@router.put("/api/auth/password", summary="已登录用户修改个人登录密码")
def change_password(
    req: ChangePasswordRequest,
    request: Request,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    client_ip = extract_client_ip(request)
    account_key = str(
        current_user.get("account")
        or current_user.get("student_no")
        or current_user.get("teacher_no")
        or current_user.get("student_id")
        or current_user.get("teacher_id")
        or "unknown"
    ).strip().lower()
    allowed, retry_after = api_rate_limiter.check_and_hit(
        "auth_password",
        f"{account_key}|{client_ip}",
        limit=20,
        window_sec=300,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"密码修改请求过于频繁，请在 {retry_after} 秒后重试",
            headers={"Retry-After": str(retry_after)},
        )

    new_pwd = req.new_password or ""
    if len(new_pwd) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="新登录密码长度不能少于 6 位",
        )

    is_teacher_account = (
        str(current_user.get("user_type") or "").upper() == "TEACHER"
        or bool(current_user.get("teacher_id"))
    )
    if is_teacher_account:
        table, pk_col, actor_id, role_cn = "teacher", "teacher_id", int(current_user["teacher_id"]), "教师"
    else:
        sid = current_user.get("student_id")
        if not sid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="当前账户缺少有效的学籍主键标识",
            )
        table, pk_col, actor_id, role_cn = "student", "student_id", int(sid), "学生"

    row = query_one(
        f"SELECT {pk_col}, password_hash FROM {table} WHERE {pk_col} = %s",
        (actor_id,),
        tag=f"密码修改校验读取{role_cn}原密码哈希",
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到当前{role_cn}账户记录",
        )
    if not verify_password(req.old_password, row.get("password_hash")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="原登录密码错误，请核对后重新输入",
        )

    new_pwd_hash = hash_password(new_pwd)
    execute_write(
        f"UPDATE {table} SET password_hash = %s WHERE {pk_col} = %s",
        (new_pwd_hash, actor_id),
        tag=f"更新{role_cn}账户密码哈希",
    )
    invalidate_class_read_caches()

    refreshed_token = create_access_token(
        current_user,
        pwd_fp=compute_pwd_fingerprint(new_pwd_hash),
    )

    return {
        "ok": True,
        "account": current_user.get("account"),
        "role": current_user.get("role"),
        "token": refreshed_token,
        "access_token": refreshed_token,
        "token_type": "Bearer",
        "message": "登录密码已更新成功",
    }


@router.put("/api/auth/profile", summary="已登录用户自助更新个人公开资料（对齐列级 UPDATE 权限）")
def update_my_profile(
    req: UpdateProfileRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    is_teacher_account = (
        str(current_user.get("user_type") or "").upper() == "TEACHER"
        or bool(current_user.get("teacher_id"))
    )

    if is_teacher_account:
        if req.avatar_color is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="教师账户仅支持修改 phone、email、office_location",
            )
        office_input = req.office_location if req.office_location is not None else req.office_room

        set_clauses: List[str] = []
        params: List[Any] = []
        updated_fields: List[str] = []

        if req.phone is not None:
            phone_val = req.phone.strip()
            if phone_val != "" and not (_PHONE_RE.fullmatch(phone_val) or _LANDLINE_RE.fullmatch(phone_val)):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="联系电话格式不合法，请输入 11 位手机号、区号座机（如 0755-26946801）或留空",
                )
            set_clauses.append("phone = %s")
            params.append(phone_val)
            updated_fields.append("phone")

        if req.email is not None:
            email_val = req.email.strip()
            if not email_val or len(email_val) > 100 or not _EMAIL_RE.fullmatch(email_val):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="邮箱格式不合法，请输入有效的电子邮箱地址",
                )
            set_clauses.append("email = %s")
            params.append(email_val)
            updated_fields.append("email")

        if office_input is not None:
            office_val = office_input.strip()
            if not office_val or len(office_val) > 80:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="办公地点不能为空且长度不能超过 80 个字符",
                )
            set_clauses.append("office_room = %s")
            params.append(office_val)
            updated_fields.append("office_location")

        if not set_clauses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="请至少提供一项待修改的个人资料字段（phone / email / office_location）",
            )

        teacher_id = int(current_user["teacher_id"])
        params.append(teacher_id)
        execute_write(
            f"UPDATE teacher SET {', '.join(set_clauses)} WHERE teacher_id = %s",
            tuple(params),
            tag="教师自助更新个人联系方式与办公地点",
        )
        invalidate_class_read_caches()

        refreshed = load_teacher_by_no(
            str(current_user.get("teacher_no") or current_user.get("account") or ""),
            tag="资料更新后重新加载教师个人档案",
        )
        if not refreshed:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="未找到当前教师账户记录",
            )
        safe_user = strip_private_fields(refreshed)
        safe_user["phone"] = safe_user.get("phone") or ""
        safe_user["office_location"] = safe_user.get("office_room")
        return {
            "ok": True,
            "role": safe_user["role"],
            "db_role": safe_user["db_role"],
            "updated_fields": updated_fields,
            "phone": safe_user.get("phone"),
            "email": safe_user.get("email"),
            "office_location": safe_user.get("office_room"),
            "office_room": safe_user.get("office_room"),
            "profile": safe_user,
            "user": safe_user,
            "message": "教师个人资料已更新成功",
        }

    # 学生 / 班委（student 表用户）：严格闭环 MySQL role_student 的列级 UPDATE(phone, email, avatar_color)
    if req.office_location is not None or req.office_room is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="学生账户仅允许修改 phone、email、avatar_color，无权修改办公地点",
        )

    sid = current_user.get("student_id")
    if not sid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="当前账户缺少有效的学籍主键标识",
        )

    set_clauses = []
    params = []
    updated_fields = []

    if req.phone is not None:
        phone_val = req.phone.strip()
        if phone_val != "" and not _PHONE_RE.fullmatch(phone_val):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="手机号格式不合法，请输入 11 位中国大陆手机号或留空",
            )
        set_clauses.append("phone = %s")
        params.append(phone_val)
        updated_fields.append("phone")

    if req.email is not None:
        email_val = req.email.strip()
        if not email_val or len(email_val) > 100 or not _EMAIL_RE.fullmatch(email_val):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱格式不合法，请输入有效的电子邮箱地址",
            )
        set_clauses.append("email = %s")
        params.append(email_val)
        updated_fields.append("email")

    if req.avatar_color is not None:
        color_val = req.avatar_color.strip()
        if not _HEX_COLOR_RE.fullmatch(color_val):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="头像颜色格式不合法，请使用十六进制颜色码 #RRGGBB（例如 #1E40AF）",
            )
        set_clauses.append("avatar_color = %s")
        params.append(color_val.upper())
        updated_fields.append("avatar_color")

    if not set_clauses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请至少提供一项待修改的个人资料字段（phone / email / avatar_color）",
        )

    student_id = int(sid)
    params.append(student_id)
    execute_write(
        f"UPDATE student SET {', '.join(set_clauses)} WHERE student_id = %s",
        tuple(params),
        tag="学生自助更新个人联系方式与头像主题色（对齐 role_student 列级 UPDATE 权限）",
    )
    invalidate_class_read_caches(resolve_user_class_id(current_user))

    prefer_student_view = str(current_user.get("role") or "").upper() == "STUDENT"
    refreshed = load_student_by_no(
        str(current_user.get("student_no") or current_user.get("account") or ""),
        prefer_student_view=prefer_student_view,
        tag="资料更新后重新加载学生个人档案",
    )
    if not refreshed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="未找到当前学生账户记录",
        )
    safe_user = strip_private_fields(refreshed)
    safe_user["phone"] = safe_user.get("phone") or ""
    return {
        "ok": True,
        "role": safe_user["role"],
        "db_role": safe_user["db_role"],
        "updated_fields": updated_fields,
        "phone": safe_user.get("phone"),
        "email": safe_user.get("email"),
        "avatar_color": safe_user.get("avatar_color"),
        "profile": safe_user,
        "user": safe_user,
        "message": "个人资料已更新成功",
    }


@router.post("/api/auth/quick-switch", summary="演示沙盒角色一键切换并签发 JWT")
def quick_switch_role(req: QuickSwitchRequest) -> Dict[str, Any]:
    identifier = first_non_empty(req.role_key, req.actor, req.key, req.account)
    if not identifier:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请提供目标切换角色标识 (role_key) 或具体账号 (account)",
        )

    profile = resolve_actor_from_db(
        identifier,
        login_type=req.login_type,
        tag=f"沙盒角色秒切读取真实档案 ({identifier})",
    )
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未在数据库中找到角色标识或账号「{identifier}」对应的用户档案",
        )

    token = create_access_token(profile)
    safe_user = strip_private_fields(profile)
    return {
        "token": token,
        "access_token": token,
        "token_type": "Bearer",
        "role_key": identifier,
        "actor": identifier,
        "user": safe_user,
        "message": f"已秒切至「{safe_user['role_label']} · {safe_user['name']}」视角（数据库角色：{safe_user['db_role']}）",
    }


def _batch_load_demo_profiles(
    presets: Tuple[Dict[str, Any], ...],
) -> Dict[Tuple[str, str], Dict[str, Any]]:
    """使用 2 条批量 IN (...) 查询一次加载全部演示学生/班委与教师卡片档案（替代 6 次串行单条查库）。"""
    student_nos = list(dict.fromkeys(spec["account"] for spec in presets if spec["lookup"] == "STUDENT"))
    teacher_nos = list(dict.fromkeys(spec["account"] for spec in presets if spec["lookup"] == "TEACHER"))
    loaded: Dict[Tuple[str, str], Dict[str, Any]] = {}

    if student_nos:
        ph = sql_in_placeholders(len(student_nos))
        stu_rows = query_all(
            f"""
            SELECT
                s.student_id, s.class_id, s.student_no, s.real_name,
                s.activity_points, s.avatar_color,
                cm.committee_id, cm.position_name, cm.perm_scope,
                cm.is_active AS committee_is_active
            FROM student s
            LEFT JOIN committee_member cm
              ON cm.student_id = s.student_id AND cm.is_active = 1
            WHERE s.student_no IN ({ph})
            ORDER BY CASE WHEN cm.perm_scope = 'ALL' THEN 0 ELSE 1 END, cm.committee_id ASC
            """,
            tuple(student_nos),
            tag="批量 IN 查询演示学生与班委卡片档案",
        )
        for row in stu_rows:
            sno = str(row["student_no"])
            loaded.setdefault(("STUDENT", sno), row)

    if teacher_nos:
        ph = sql_in_placeholders(len(teacher_nos))
        t_rows = query_all(
            f"""
            SELECT
                t.teacher_id, t.class_id, t.teacher_no, t.real_name,
                t.role_type, t.title_name
            FROM teacher t
            WHERE t.teacher_no IN ({ph})
            ORDER BY t.teacher_id ASC
            """,
            tuple(teacher_nos),
            tag="批量 IN 查询演示指导教师卡片档案",
        )
        for row in t_rows:
            tno = str(row["teacher_no"])
            loaded.setdefault(("TEACHER", tno), row)

    return loaded


@router.get("/api/auth/demo-accounts", summary="获取系统精选 6 大演示角色卡片")
def get_demo_accounts() -> Dict[str, Any]:
    batched = _batch_load_demo_profiles(_DEMO_ACCOUNT_PRESETS)
    cards: List[Dict[str, Any]] = []
    for spec in _DEMO_ACCOUNT_PRESETS:
        lookup = spec["lookup"]
        if lookup in {"STUDENT", "TEACHER"}:
            row = batched.get((lookup, spec["account"]))
            if not row:
                continue
            if lookup == "TEACHER":
                role_type = str(row.get("role_type") or "TEACHER").upper()
                role_cn = _DEMO_TEACHER_ROLE_CN.get(role_type, "指导教师")
                real_name = str(row["real_name"])
                title_name = str(row.get("title_name") or "")
                display_name = (
                    f"{real_name}教授"
                    if "教授" not in real_name and "教授" in title_name
                    else real_name
                )
                cards.append(
                    {
                        "role_key": spec["role_key"],
                        "key": spec["key"],
                        "actor": spec["actor"],
                        "account": str(row["teacher_no"]),
                        "account_no": str(row["teacher_no"]),
                        "name": display_name,
                        "real_name": real_name,
                        "role": "TEACHER",
                        "db_role": _DEMO_ROLE_TO_DB_ROLE["TEACHER"],
                        "title": role_cn,
                        "duty": role_cn,
                        "label": f"{role_cn} · {display_name}",
                        "perm_scope": "SUPERVISION",
                        "student_id": None,
                        "committee_id": None,
                        "teacher_id": int(row["teacher_id"]),
                        "activity_points": None,
                        "avatar_color": "#6D28D9",
                        "badge_class": spec["badge_class"],
                        "description": spec["highlight"],
                        "demo_password": "123456",
                    }
                )
            else:
                committee_id = row.get("committee_id")
                is_active_cm = bool(committee_id and to_int(row.get("committee_is_active")) == 1)
                role = "COMMITTEE" if (is_active_cm and not spec.get("prefer_student")) else "STUDENT"
                position_name = row.get("position_name") if is_active_cm else None
                display_title = position_name if (role == "COMMITTEE" and position_name) else "学生代表"
                real_name = str(row["real_name"])
                cards.append(
                    {
                        "role_key": spec["role_key"],
                        "key": spec["key"],
                        "actor": spec["actor"],
                        "account": str(row["student_no"]),
                        "account_no": str(row["student_no"]),
                        "name": real_name,
                        "real_name": real_name,
                        "role": role,
                        "db_role": _DEMO_ROLE_TO_DB_ROLE[role],
                        "title": display_title,
                        "duty": display_title,
                        "label": f"{display_title} · {real_name}",
                        "perm_scope": row.get("perm_scope") if is_active_cm else None,
                        "student_id": int(row["student_id"]),
                        "committee_id": int(committee_id) if is_active_cm else None,
                        "teacher_id": None,
                        "activity_points": to_int(row.get("activity_points")),
                        "avatar_color": row.get("avatar_color") or "#1E40AF",
                        "badge_class": spec["badge_class"],
                        "description": spec["highlight"],
                        "demo_password": "123456",
                    }
                )
            continue

        profile = _load_demo_profile(spec)
        if not profile:
            continue

        clean = strip_private_fields(profile)
        display_title = (
            clean.get("position_name")
            if clean["role"] in {"COMMITTEE", "TEACHER"} and clean.get("position_name")
            else "学生代表"
        )
        display_name = (
            f"{clean['name']}教授"
            if clean["role"] == "TEACHER"
            and "教授" not in clean["name"]
            and "教授" in str(clean.get("title_name") or "")
            else clean["name"]
        )
        cards.append(
            {
                "role_key": spec["role_key"],
                "key": spec["key"],
                "actor": spec["actor"],
                "account": clean["account"],
                "account_no": clean["account"],
                "name": display_name,
                "real_name": clean["real_name"],
                "role": clean["role"],
                "db_role": clean["db_role"],
                "title": display_title,
                "duty": display_title,
                "label": f"{display_title} · {display_name}",
                "perm_scope": clean.get("perm_scope"),
                "student_id": clean.get("student_id"),
                "committee_id": clean.get("committee_id"),
                "teacher_id": clean.get("teacher_id"),
                "activity_points": clean.get("activity_points"),
                "avatar_color": clean.get("avatar_color"),
                "badge_class": spec["badge_class"],
                "description": spec["highlight"],
                "demo_password": "123456",
            }
        )

    return {
        "accounts": cards,
        "items": cards,
        "count": len(cards),
        "default_password": "123456",
    }


def _make_inbox_item(
    *,
    item_id: str,
    category: str,
    urgency: str,
    title: str,
    subtitle: str,
    target_module: str,
    target_query: Dict[str, Any],
    created_at: Any,
) -> Dict[str, Any]:
    return {
        "id": item_id,
        "category": category,
        "urgency": urgency,
        "title": title,
        "subtitle": subtitle,
        "target_module": target_module,
        "target_query": target_query,
        "created_at": str(created_at) if created_at is not None else None,
    }


def _collect_student_self_inbox_items(class_id: int, student_id: int) -> List[Dict[str, Any]]:
    """收集学生/班委本人的 6 类个人待办（严格按本人 student_id 隔离）。"""
    items: List[Dict[str, Any]] = []

    # 1. 正在进行中的本人未签活动签到（HIGH）
    active_checkins = query_all(
        """
        SELECT
            cs.session_id, cs.activity_id, cs.session_title, cs.valid_until, cs.created_at,
            a.title AS activity_title, a.location
        FROM checkin_session cs
        JOIN activity a ON a.activity_id = cs.activity_id
        JOIN activity_registration ar
          ON ar.activity_id = a.activity_id
         AND ar.student_id = %s
         AND ar.reg_status = 'REGISTERED'
        LEFT JOIN checkin_record cr
          ON cr.session_id = cs.session_id
         AND cr.student_id = %s
        WHERE a.class_id = %s
          AND a.activity_status <> 'CANCELLED'
          AND cs.session_status = 'ACTIVE'
          AND cr.checkin_id IS NULL
        ORDER BY cs.valid_until ASC, cs.session_id DESC
        LIMIT 8
        """,
        (student_id, student_id, class_id),
        tag="待办中心：查询本人进行中未签到活动场次",
    )
    for r in active_checkins:
        items.append(
            _make_inbox_item(
                item_id=f"self-checkin-{r['session_id']}",
                category="ACTIVE_CHECKIN",
                urgency="HIGH",
                title=f"待签到：{r['activity_title']}",
                subtitle=f"{r['session_title']} · 地点：{r.get('location') or '待定'} · 截止 {r.get('valid_until')}",
                target_module="activities",
                target_query={
                    "activity_id": to_int(r["activity_id"]),
                    "session_id": to_int(r["session_id"]),
                    "action": "checkin",
                },
                created_at=r.get("created_at") or r.get("valid_until"),
            )
        )

    # 2. 合并查询本人未销假 (APPROVED) 与被驳回 (REJECTED) 请假单并在 Python 分桶，减少 1 次 SQL 往返
    self_leave_rows = query_all(
        """
        SELECT
            lr.leave_id, lr.leave_no, lr.leave_type, lr.destination,
            lr.approval_status, lr.end_time, lr.review_comment,
            lr.reviewed_at, lr.created_at,
            CASE WHEN lr.approval_status = 'APPROVED' AND lr.end_time < NOW() THEN 1 ELSE 0 END AS is_overdue,
            CASE WHEN lr.approval_status = 'APPROVED' AND lr.end_time < NOW()
                THEN ROUND(TIMESTAMPDIFF(MINUTE, lr.end_time, NOW()) / 60.0, 1)
                ELSE 0.0
            END AS overdue_hours
        FROM leave_request lr
        WHERE lr.student_id = %s
          AND lr.approval_status IN ('APPROVED', 'REJECTED')
          AND (
              (lr.approval_status = 'APPROVED' AND lr.report_back_time IS NULL)
              OR lr.approval_status = 'REJECTED'
          )
        """,
        (student_id,),
        tag="待办中心：合并查询本人未销假及被驳回请假单",
    )
    unreported_leaves = sorted(
        (r for r in self_leave_rows if str(r.get("approval_status") or "").upper() == "APPROVED"),
        key=lambda r: (-to_int(r.get("is_overdue")), str(r.get("end_time") or "")),
    )[:8]
    rejected_leaves = sorted(
        (r for r in self_leave_rows if str(r.get("approval_status") or "").upper() == "REJECTED"),
        key=lambda r: (str(r.get("reviewed_at") or r.get("created_at") or ""), to_int(r.get("leave_id"))),
        reverse=True,
    )[:4]

    for r in unreported_leaves:
        is_overdue = bool(to_int(r.get("is_overdue")))
        ltype_zh = _LEAVE_TYPE_LABEL.get(str(r.get("leave_type") or ""), "请假")
        overdue_h = to_float(r.get("overdue_hours"), 0.0, 1)
        items.append(
            _make_inbox_item(
                item_id=f"self-leave-return-{r['leave_id']}",
                category="OVERDUE_LEAVE_RETURN" if is_overdue else "PENDING_LEAVE_RETURN",
                urgency="HIGH" if is_overdue else "MEDIUM",
                title=(
                    f"逾期未销假：{r['leave_no']}（{ltype_zh}）"
                    if is_overdue
                    else f"待返校销假：{r['leave_no']}（{ltype_zh}）"
                ),
                subtitle=(
                    f"已超期 {overdue_h} 小时（原定 {r.get('end_time')} 结束）· 去向：{r.get('destination') or '-'}"
                    if is_overdue
                    else f"请假将于 {r.get('end_time')} 结束，请按期完成返校销假 · 去向：{r.get('destination') or '-'}"
                ),
                target_module="leaves",
                target_query={
                    "leave_id": to_int(r["leave_id"]),
                    "status": "APPROVED",
                    "overdue_only": is_overdue,
                },
                created_at=r.get("end_time") or r.get("reviewed_at") or r.get("created_at"),
            )
        )

    # 3. 本人未读必读通知（HIGH / MEDIUM）
    unread_notices = query_all(
        """
        SELECT
            notice_id, title, notice_level, category_tag,
            published_at, confirm_deadline, is_overdue, publisher_display_name
        FROM v_notice_unread_tracker
        WHERE student_id = %s
        ORDER BY is_overdue DESC, FIELD(notice_level, 'URGENT', 'IMPORTANT', 'NORMAL'), published_at DESC
        LIMIT 8
        """,
        (student_id,),
        tag="待办中心：查询本人未读必读通知",
    )
    for r in unread_notices:
        is_overdue = bool(to_int(r.get("is_overdue")))
        level = str(r.get("notice_level") or "NORMAL").upper()
        urgency = "HIGH" if (is_overdue or level == "URGENT") else "MEDIUM"
        dl = r.get("confirm_deadline")
        dl_text = f"截止 {dl}" + ("（已逾期）" if is_overdue else "") if dl else "请及时阅读并确认回执"
        items.append(
            _make_inbox_item(
                item_id=f"self-notice-{r['notice_id']}",
                category="UNREAD_NOTICE",
                urgency=urgency,
                title=f"未读必读通知：{r['title']}",
                subtitle=f"{r.get('category_tag') or '班级通知'} · {r.get('publisher_display_name') or '班级发布'} · {dl_text}",
                target_module="notices",
                target_query={"notice_id": to_int(r["notice_id"])},
                created_at=r.get("published_at"),
            )
        )

    # 4. 本人待缴班费批次（MEDIUM）
    unpaid_batches = query_all(
        """
        SELECT
            fcb.batch_id, fcb.batch_title, fcb.term_name,
            fcb.amount_per_student, fcb.due_date, fcb.created_at
        FROM fee_payment fp
        JOIN fee_collection_batch fcb ON fcb.batch_id = fp.batch_id
        WHERE fp.student_id = %s
          AND fp.pay_status = 'UNPAID'
          AND fcb.batch_status = 'COLLECTING'
        ORDER BY fcb.due_date ASC, fcb.batch_id ASC
        LIMIT 6
        """,
        (student_id,),
        tag="待办中心：查询本人待缴班费批次",
    )
    for r in unpaid_batches:
        amt = to_float(r.get("amount_per_student"), 0.0, 2)
        items.append(
            _make_inbox_item(
                item_id=f"self-fee-{r['batch_id']}",
                category="UNPAID_FEE",
                urgency="MEDIUM",
                title=f"待缴班费：{r['batch_title']}",
                subtitle=f"应缴 ¥{amt:.2f} · {r.get('term_name') or ''} · 截止日期 {r.get('due_date')}",
                target_module="finance",
                target_query={"batch_id": to_int(r["batch_id"]), "tab": "fee"},
                created_at=r.get("created_at") or r.get("due_date"),
            )
        )

    # 5. 本人待确认或已确认即将开始的导师约谈（MEDIUM）
    my_consultations = query_all(
        """
        SELECT
            mc.consultation_id, mc.consultation_no, mc.topic_category, mc.topic_title,
            mc.scheduled_start, mc.scheduled_end, mc.meeting_location,
            mc.consultation_status, mc.created_at,
            t.real_name AS mentor_name, t.title_name AS mentor_title
        FROM mentor_consultation mc
        JOIN teacher t ON t.teacher_id = mc.mentor_teacher_id
        WHERE mc.student_id = %s
          AND (
              mc.consultation_status = 'REQUESTED'
              OR (mc.consultation_status = 'CONFIRMED' AND mc.scheduled_end >= NOW())
          )
        ORDER BY mc.scheduled_start ASC, mc.consultation_id DESC
        LIMIT 6
        """,
        (student_id,),
        tag="待办中心：查询本人待确认及即将开始的导师约谈",
    )
    for r in my_consultations:
        st_code = str(r.get("consultation_status") or "").upper()
        prefix = "待导师确认约谈" if st_code == "REQUESTED" else "已确认近期导师约谈"
        topic_zh = _CONSULT_TOPIC_LABEL.get(str(r.get("topic_category") or ""), "学业指导")
        items.append(
            _make_inbox_item(
                item_id=f"self-consult-{r['consultation_id']}",
                category="MENTOR_CONSULTATION",
                urgency="MEDIUM",
                title=f"{prefix}：{r['topic_title']}",
                subtitle=(
                    f"导师 {r.get('mentor_name') or ''}（{topic_zh}）· 时间 {r.get('scheduled_start')} "
                    f"· 地点 {r.get('meeting_location') or '待定'}"
                ),
                target_module="dashboard",
                target_query={
                    "section": "mentoring",
                    "consultation_id": to_int(r["consultation_id"]),
                    "status": st_code,
                },
                created_at=r.get("scheduled_start") or r.get("created_at"),
            )
        )

    # 6. 被驳回待修改的本人请假单（已从步骤 2 分桶复用）与报销单（NORMAL）
    for r in rejected_leaves:
        ltype_zh = _LEAVE_TYPE_LABEL.get(str(r.get("leave_type") or ""), "请假")
        items.append(
            _make_inbox_item(
                item_id=f"self-rejected-leave-{r['leave_id']}",
                category="REJECTED_LEAVE",
                urgency="NORMAL",
                title=f"请假单被驳回待重提：{r['leave_no']}（{ltype_zh}）",
                subtitle=f"审批意见：{r.get('review_comment') or '请补充佐证材料后重新提交'}",
                target_module="leaves",
                target_query={"leave_id": to_int(r["leave_id"]), "status": "REJECTED"},
                created_at=r.get("reviewed_at") or r.get("created_at"),
            )
        )

    rejected_claims = query_all(
        """
        SELECT claim_id, claim_no, claim_title, claim_amount, audit_opinion, audited_at, created_at
        FROM expense_claim
        WHERE applicant_id = %s AND audit_status = 'REJECTED'
        ORDER BY COALESCE(audited_at, created_at) DESC, claim_id DESC
        LIMIT 4
        """,
        (student_id,),
        tag="待办中心：查询本人被驳回报销单",
    )
    for r in rejected_claims:
        amt = to_float(r.get("claim_amount"), 0.0, 2)
        items.append(
            _make_inbox_item(
                item_id=f"self-rejected-claim-{r['claim_id']}",
                category="REJECTED_CLAIM",
                urgency="NORMAL",
                title=f"报销单被驳回待修正：{r['claim_title']}",
                subtitle=f"{r['claim_no']} · ¥{amt:.2f} · 审核意见：{r.get('audit_opinion') or '请核对票据与预算后重新申报'}",
                target_module="finance",
                target_query={"claim_id": to_int(r["claim_id"]), "status": "REJECTED"},
                created_at=r.get("audited_at") or r.get("created_at"),
            )
        )

    return items


def _collect_committee_class_inbox_items(class_id: int) -> List[Dict[str, Any]]:
    """收集班委本班运营管理待办（严格隔离他人请假、实时票数与他人导师约谈）。"""
    items: List[Dict[str, Any]] = []

    # 1. 本班进行中签到场次提醒（HIGH）：先定位少量 ACTIVE 场次，再按 session_id IN (...) 走 uk_sess_stu 索引统计人数
    class_sessions = query_all(
        """
        SELECT
            cs.session_id, cs.activity_id, cs.session_title, cs.valid_until, cs.created_at,
            a.title AS activity_title, a.current_participants
        FROM checkin_session cs
        JOIN activity a ON a.activity_id = cs.activity_id
        WHERE a.class_id = %s
          AND a.activity_status <> 'CANCELLED'
          AND cs.session_status = 'ACTIVE'
        ORDER BY cs.valid_until ASC, cs.session_id DESC
        LIMIT 6
        """,
        (class_id,),
        tag="待办中心：查询班委本班进行中签到场次",
    )
    checked_cnt_map: Dict[int, int] = {}
    if class_sessions:
        session_ids = [to_int(r["session_id"]) for r in class_sessions]
        ph = sql_in_placeholders(len(session_ids))
        cnt_rows = query_all(
            f"""
            SELECT session_id, COUNT(*) AS checked_cnt
            FROM checkin_record
            WHERE session_id IN ({ph})
              AND attendance_status IN ('PRESENT', 'LATE')
            GROUP BY session_id
            """,
            tuple(session_ids),
            tag="待办中心：按活跃签到场次 session_id IN 走索引精准统计已签人数",
        )
        checked_cnt_map = {to_int(row["session_id"]): to_int(row.get("checked_cnt")) for row in cnt_rows}
    for r in class_sessions:
        sid_val = to_int(r["session_id"])
        items.append(
            _make_inbox_item(
                item_id=f"committee-checkin-{r['session_id']}",
                category="CLASS_ACTIVE_CHECKIN",
                urgency="HIGH",
                title=f"进行中签到场次待督办结算：{r['activity_title']}",
                subtitle=(
                    f"{r['session_title']} · 已签 {checked_cnt_map.get(sid_val, 0)}/{to_int(r.get('current_participants'))} 人 "
                    f"· 截止 {r.get('valid_until')}"
                ),
                target_module="activities",
                target_query={
                    "activity_id": to_int(r["activity_id"]),
                    "session_id": sid_val,
                    "action": "settle",
                },
                created_at=r.get("created_at") or r.get("valid_until"),
            )
        )

    # 2. 低确认率必读通知催办（HIGH / MEDIUM）
    low_confirm_notices = query_all(
        """
        WITH active_cnt AS (
            SELECT COUNT(*) AS total_students
            FROM student
            WHERE class_id = %s AND account_status = 'ACTIVE'
        )
        SELECT
            n.notice_id, n.title, n.notice_level, n.confirm_deadline, n.published_at,
            ac.total_students,
            COALESCE(nr_agg.read_cnt, 0) AS read_cnt,
            CASE WHEN n.confirm_deadline IS NOT NULL AND NOW() > n.confirm_deadline THEN 1 ELSE 0 END AS is_overdue
        FROM notice n
        CROSS JOIN active_cnt ac
        LEFT JOIN (
            SELECT nr.notice_id, COUNT(*) AS read_cnt
            FROM notice_read nr
            JOIN student s ON s.student_id = nr.student_id
            WHERE s.class_id = %s AND s.account_status = 'ACTIVE'
            GROUP BY nr.notice_id
        ) nr_agg ON nr_agg.notice_id = n.notice_id
        WHERE n.class_id = %s
          AND n.require_confirm = 1
          AND ac.total_students > 0
          AND COALESCE(nr_agg.read_cnt, 0) < ac.total_students
          AND (COALESCE(nr_agg.read_cnt, 0) * 100.0 / ac.total_students) < 90.0
        ORDER BY is_overdue DESC, (COALESCE(nr_agg.read_cnt, 0) * 100.0 / ac.total_students) ASC, n.published_at DESC
        LIMIT 6
        """,
        (class_id, class_id, class_id),
        tag="待办中心：查询班委本班低确认率必读通知催办队列",
    )
    for r in low_confirm_notices:
        total_stu = max(to_int(r.get("total_students"), 1), 1)
        read_cnt = to_int(r.get("read_cnt"))
        unread_cnt = max(total_stu - read_cnt, 0)
        rate = round(read_cnt * 100.0 / total_stu, 1)
        is_overdue = bool(to_int(r.get("is_overdue")))
        items.append(
            _make_inbox_item(
                item_id=f"committee-notice-urge-{r['notice_id']}",
                category="LOW_CONFIRM_NOTICE",
                urgency="HIGH" if is_overdue else "MEDIUM",
                title=f"必读通知确认率偏低（{rate}%）：{r['title']}",
                subtitle=f"尚有 {unread_cnt} 人未确认（已读 {read_cnt}/{total_stu}）· 截止 {r.get('confirm_deadline') or '待督办'}",
                target_module="notices",
                target_query={"notice_id": to_int(r["notice_id"]), "action": "unread"},
                created_at=r.get("published_at"),
            )
        )

    # 3. 本班满员且有候补排队的活动提醒（MEDIUM）
    waitlist_acts = query_all(
        """
        SELECT
            a.activity_id, a.title, a.max_participants, a.current_participants,
            a.start_time, a.created_at,
            COUNT(aw.waitlist_id) AS waiting_count,
            MAX(aw.joined_at) AS latest_joined_at
        FROM activity a
        JOIN activity_waitlist aw
          ON aw.activity_id = a.activity_id
         AND aw.waitlist_status = 'WAITING'
        WHERE a.class_id = %s
          AND a.activity_status = 'FULL'
        GROUP BY a.activity_id, a.title, a.max_participants, a.current_participants, a.start_time, a.created_at
        ORDER BY waiting_count DESC, a.start_time ASC
        LIMIT 6
        """,
        (class_id,),
        tag="待办中心：查询班委本班满员且有候补排队活动",
    )
    for r in waitlist_acts:
        items.append(
            _make_inbox_item(
                item_id=f"committee-waitlist-{r['activity_id']}",
                category="FULL_ACTIVITY_WAITLIST",
                urgency="MEDIUM",
                title=f"满员活动候补排队提醒：{r['title']}",
                subtitle=(
                    f"名额已满（{to_int(r.get('current_participants'))}/{to_int(r.get('max_participants'))}），"
                    f"当前 {to_int(r.get('waiting_count'))} 人候补排队 · 开场 {r.get('start_time')}"
                ),
                target_module="activities",
                target_query={"activity_id": to_int(r["activity_id"]), "tab": "waitlist"},
                created_at=r.get("latest_joined_at") or r.get("created_at"),
            )
        )

    return items


def _collect_counselor_head_inbox_items(class_id: int, teacher_id: int) -> List[Dict[str, Any]]:
    """收集辅导员 / 班主任按当前 class_id 聚合的审批与风控待办 + 本人导师名下待确认约谈。"""
    items: List[Dict[str, Any]] = []

    # 1 & 2. 合并查询本班逾期未销假 (APPROVED) 与待审批请假 (PENDING) 并在 Python 分桶，减少 1 次 SQL 往返
    class_leave_rows = query_all(
        """
        SELECT
            lr.leave_id, lr.leave_no, lr.leave_type, lr.start_time, lr.end_time,
            lr.destination, lr.approval_status, lr.created_at,
            s.real_name AS student_name, s.student_no,
            CASE WHEN lr.approval_status = 'APPROVED' AND lr.report_back_time IS NULL AND lr.end_time < NOW()
                THEN ROUND(TIMESTAMPDIFF(MINUTE, lr.end_time, NOW()) / 60.0, 1)
                ELSE 0.0
            END AS overdue_hours
        FROM leave_request lr
        JOIN student s ON s.student_id = lr.student_id
        WHERE s.class_id = %s
          AND lr.approval_status IN ('PENDING', 'APPROVED')
          AND (
              lr.approval_status = 'PENDING'
              OR (lr.approval_status = 'APPROVED' AND lr.report_back_time IS NULL AND lr.end_time < NOW())
          )
        """,
        (class_id,),
        tag="待办中心：合并查询班级逾期未销假告警与待审批请假队列",
    )
    overdue_leaves = sorted(
        (r for r in class_leave_rows if str(r.get("approval_status") or "").upper() == "APPROVED"),
        key=lambda r: str(r.get("end_time") or ""),
    )[:8]
    pending_leaves = sorted(
        (r for r in class_leave_rows if str(r.get("approval_status") or "").upper() == "PENDING"),
        key=lambda r: (str(r.get("created_at") or ""), to_int(r.get("leave_id"))),
        reverse=True,
    )[:8]

    for r in overdue_leaves:
        ltype_zh = _LEAVE_TYPE_LABEL.get(str(r.get("leave_type") or ""), "请假")
        items.append(
            _make_inbox_item(
                item_id=f"teacher-overdue-leave-{r['leave_id']}",
                category="OVERDUE_LEAVE_ALERT",
                urgency="HIGH",
                title=f"逾期未销假告警：{r['student_name']}（{r['leave_no']}）",
                subtitle=(
                    f"{ltype_zh}已超期 {to_float(r.get('overdue_hours'), 0.0, 1)} 小时"
                    f"（应于 {r.get('end_time')} 返校）· 去向：{r.get('destination') or '-'}"
                ),
                target_module="leaves",
                target_query={"leave_id": to_int(r["leave_id"]), "overdue_only": True},
                created_at=r.get("end_time"),
            )
        )

    for r in pending_leaves:
        ltype_zh = _LEAVE_TYPE_LABEL.get(str(r.get("leave_type") or ""), "请假")
        items.append(
            _make_inbox_item(
                item_id=f"teacher-pending-leave-{r['leave_id']}",
                category="PENDING_LEAVE_REVIEW",
                urgency="HIGH",
                title=f"待审批请假：{r['student_name']}（{ltype_zh} · {r['leave_no']}）",
                subtitle=f"时段 {r.get('start_time')} ~ {r.get('end_time')} · 去向：{r.get('destination') or '-'}",
                target_module="leaves",
                target_query={"leave_id": to_int(r["leave_id"]), "status": "PENDING"},
                created_at=r.get("created_at"),
            )
        )

    # 3. 待审报销单（超预算 HIGH，常规 MEDIUM）
    pending_claims = query_all(
        """
        SELECT
            ec.claim_id, ec.claim_no, ec.claim_title, ec.claim_amount, ec.created_at,
            fb.budget_title, fb.remaining_amount,
            s.real_name AS applicant_name
        FROM expense_claim ec
        JOIN fund_budget fb ON fb.budget_id = ec.budget_id
        JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
        JOIN student s ON s.student_id = ec.applicant_id
        WHERE cfa.class_id = %s
          AND ec.audit_status = 'PENDING'
        ORDER BY ec.created_at DESC, ec.claim_id DESC
        LIMIT 8
        """,
        (class_id,),
        tag="待办中心：查询班级待审报销单（含虚拟生成列超预算风控）",
    )
    for r in pending_claims:
        amt = to_float(r.get("claim_amount"), 0.0, 2)
        rem = to_float(r.get("remaining_amount"), 0.0, 2)
        over = amt > rem
        items.append(
            _make_inbox_item(
                item_id=f"teacher-pending-claim-{r['claim_id']}",
                category="PENDING_CLAIM_AUDIT",
                urgency="HIGH" if over else "MEDIUM",
                title=f"待审报销：{r['claim_title']}（¥{amt:.2f}）",
                subtitle=(
                    f"{r['claim_no']} · 经办 {r.get('applicant_name')} · 挂靠《{r.get('budget_title')}》"
                    + (f" · 超预算预警（余 ¥{rem:.2f}）" if over else f" · 预算余 ¥{rem:.2f}")
                ),
                target_module="finance",
                target_query={"claim_id": to_int(r["claim_id"]), "status": "PENDING"},
                created_at=r.get("created_at"),
            )
        )

    # 4. 待审专项预算（MEDIUM）
    pending_budgets = query_all(
        """
        SELECT
            fb.budget_id, fb.budget_title, fb.budget_category, fb.planned_amount, fb.created_at,
            s.real_name AS applicant_name, cm.position_name
        FROM fund_budget fb
        JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
        JOIN committee_member cm ON cm.committee_id = fb.applicant_id
        JOIN student s ON s.student_id = cm.student_id
        WHERE cfa.class_id = %s
          AND fb.approval_status = 'PENDING'
        ORDER BY fb.created_at DESC, fb.budget_id DESC
        LIMIT 6
        """,
        (class_id,),
        tag="待办中心：查询班级待审专项预算",
    )
    for r in pending_budgets:
        amt = to_float(r.get("planned_amount"), 0.0, 2)
        items.append(
            _make_inbox_item(
                item_id=f"teacher-pending-budget-{r['budget_id']}",
                category="PENDING_BUDGET_REVIEW",
                urgency="MEDIUM",
                title=f"待审预算：{r['budget_title']}（¥{amt:.2f}）",
                subtitle=f"{r.get('budget_category') or '专项预算'} · 申报人 {r.get('applicant_name')}（{r.get('position_name') or '班委'}）",
                target_module="finance",
                target_query={"budget_id": to_int(r["budget_id"]), "status": "PENDING"},
                created_at=r.get("created_at"),
            )
        )

    # 5. 待审评优候选人（MEDIUM）
    pending_candidates = query_all(
        """
        SELECT
            ac.candidate_id, ac.poll_id, ac.honor_tags, ac.applied_at,
            ap.poll_title, s.real_name AS student_name, s.student_no
        FROM award_candidate ac
        JOIN award_poll ap ON ap.poll_id = ac.poll_id
        JOIN student s ON s.student_id = ac.student_id
        WHERE ap.class_id = %s
          AND ac.qualify_status = 'PENDING'
        ORDER BY ac.applied_at DESC, ac.candidate_id DESC
        LIMIT 6
        """,
        (class_id,),
        tag="待办中心：查询班级待审评优候选人",
    )
    for r in pending_candidates:
        items.append(
            _make_inbox_item(
                item_id=f"teacher-pending-candidate-{r['candidate_id']}",
                category="PENDING_AWARD_CANDIDATE",
                urgency="MEDIUM",
                title=f"待审评优候选人：{r['student_name']}（{r['poll_title']}）",
                subtitle=f"学号 {r.get('student_no')} · 荣誉标签：{r.get('honor_tags') or '待核验'}",
                target_module="voting",
                target_query={
                    "poll_id": to_int(r["poll_id"]),
                    "candidate_id": to_int(r["candidate_id"]),
                },
                created_at=r.get("applied_at"),
            )
        )

    # 6. 本班待关注活动（关联待审预算或满员且有候补排队，NORMAL）
    attention_activities = query_all(
        """
        SELECT
            a.activity_id, a.title, a.activity_status, a.start_time, a.created_at,
            fb.approval_status AS budget_status,
            COALESCE(wl.waiting_cnt, 0) AS waiting_cnt
        FROM activity a
        LEFT JOIN fund_budget fb ON fb.budget_id = a.budget_id
        LEFT JOIN (
            SELECT activity_id, COUNT(*) AS waiting_cnt
            FROM activity_waitlist
            WHERE waitlist_status = 'WAITING'
            GROUP BY activity_id
        ) wl ON wl.activity_id = a.activity_id
        WHERE a.class_id = %s
          AND a.activity_status IN ('OPEN', 'FULL')
          AND (fb.approval_status = 'PENDING' OR (a.activity_status = 'FULL' AND COALESCE(wl.waiting_cnt, 0) > 0))
        ORDER BY a.start_time ASC, a.activity_id DESC
        LIMIT 4
        """,
        (class_id,),
        tag="待办中心：查询班级关联待审预算或满员候补重点活动",
    )
    for r in attention_activities:
        waiting_cnt = to_int(r.get("waiting_cnt"))
        reason_parts: List[str] = []
        if str(r.get("budget_status") or "").upper() == "PENDING":
            reason_parts.append("关联专项预算待审批")
        if waiting_cnt > 0:
            reason_parts.append(f"已满员且 {waiting_cnt} 人候补排队")
        items.append(
            _make_inbox_item(
                item_id=f"teacher-activity-watch-{r['activity_id']}",
                category="ACTIVITY_ATTENTION",
                urgency="NORMAL",
                title=f"重点活动关注：{r['title']}",
                subtitle=f"{' · '.join(reason_parts) or '进行中活动'} · 开场 {r.get('start_time')}",
                target_module="activities",
                target_query={"activity_id": to_int(r["activity_id"])},
                created_at=r.get("created_at") or r.get("start_time"),
            )
        )

    # 7. 作为导师名下的待确认约谈（HIGH）
    requested_consults = query_all(
        """
        SELECT
            mc.consultation_id, mc.consultation_no, mc.topic_category, mc.topic_title,
            mc.scheduled_start, mc.meeting_location, mc.created_at,
            s.real_name AS student_name, ci.grade_year
        FROM mentor_consultation mc
        JOIN student s ON s.student_id = mc.student_id
        JOIN class_info ci ON ci.class_id = s.class_id
        WHERE mc.mentor_teacher_id = %s
          AND mc.consultation_status = 'REQUESTED'
        ORDER BY mc.scheduled_start ASC, mc.consultation_id DESC
        LIMIT 6
        """,
        (teacher_id,),
        tag="待办中心：查询教师作为导师名下待确认约谈",
    )
    for r in requested_consults:
        topic_zh = _CONSULT_TOPIC_LABEL.get(str(r.get("topic_category") or ""), "学业指导")
        items.append(
            _make_inbox_item(
                item_id=f"teacher-consult-req-{r['consultation_id']}",
                category="MENTOR_CONSULT_REQUESTED",
                urgency="HIGH",
                title=f"待确认导师约谈：{r['student_name']}（{r.get('grade_year')}级）",
                subtitle=f"{r['topic_title']}（{topic_zh}）· 预约 {r.get('scheduled_start')} · {r.get('meeting_location') or ''}",
                target_module="dashboard",
                target_query={
                    "section": "mentoring",
                    "consultation_id": to_int(r["consultation_id"]),
                    "status": "REQUESTED",
                },
                created_at=r.get("created_at") or r.get("scheduled_start"),
            )
        )

    return items


def _collect_academic_advisor_inbox_items(teacher_id: int) -> List[Dict[str, Any]]:
    """严格按 mentor_teacher_id 跨三届聚合学业导师专属待办（绝不混入非名下学生）。"""
    items: List[Dict[str, Any]] = []

    # 1. 名下学生待确认约谈（HIGH）与已确认近期约谈（MEDIUM）
    consultations = query_all(
        """
        SELECT
            mc.consultation_id, mc.consultation_no, mc.topic_category, mc.topic_title,
            mc.scheduled_start, mc.scheduled_end, mc.meeting_location,
            mc.consultation_status, mc.created_at,
            s.student_id, s.real_name AS student_name, s.student_no, ci.grade_year
        FROM mentor_consultation mc
        JOIN student s ON s.student_id = mc.student_id
        JOIN class_info ci ON ci.class_id = s.class_id
        WHERE mc.mentor_teacher_id = %s
          AND (
              mc.consultation_status = 'REQUESTED'
              OR (mc.consultation_status = 'CONFIRMED' AND mc.scheduled_end >= NOW())
          )
        ORDER BY
            CASE mc.consultation_status WHEN 'REQUESTED' THEN 0 ELSE 1 END,
            mc.scheduled_start ASC,
            mc.consultation_id DESC
        LIMIT 12
        """,
        (teacher_id,),
        tag="待办中心：跨三届查询学业导师名下待确认及近期已确认约谈",
    )
    for r in consultations:
        st_code = str(r.get("consultation_status") or "").upper()
        is_req = st_code == "REQUESTED"
        topic_zh = _CONSULT_TOPIC_LABEL.get(str(r.get("topic_category") or ""), "学业指导")
        items.append(
            _make_inbox_item(
                item_id=f"advisor-consult-{r['consultation_id']}",
                category="MENTOR_CONSULT_REQUESTED" if is_req else "MENTOR_CONSULT_UPCOMING",
                urgency="HIGH" if is_req else "MEDIUM",
                title=(
                    f"名下学生待确认约谈：{r['student_name']}（{r.get('grade_year')}级）"
                    if is_req
                    else f"已确认近期导师约谈：{r['student_name']}（{r.get('grade_year')}级）"
                ),
                subtitle=(
                    f"{r['topic_title']}（{topic_zh}）· {r.get('scheduled_start')} · {r.get('meeting_location') or '待定'}"
                ),
                target_module="dashboard",
                target_query={
                    "section": "mentoring",
                    "consultation_id": to_int(r["consultation_id"]),
                    "status": st_code,
                },
                created_at=r.get("scheduled_start") if not is_req else (r.get("created_at") or r.get("scheduled_start")),
            )
        )

    # 2. 名下学生待审批请假（HIGH）与逾期未销假告警（HIGH）
    mentee_leaves = query_all(
        """
        SELECT
            lr.leave_id, lr.leave_no, lr.leave_type, lr.start_time, lr.end_time,
            lr.destination, lr.approval_status, lr.created_at,
            s.student_id, s.real_name AS student_name, s.student_no, ci.grade_year,
            CASE WHEN lr.approval_status = 'APPROVED' AND lr.report_back_time IS NULL AND lr.end_time < NOW()
                THEN 1 ELSE 0
            END AS is_overdue,
            CASE WHEN lr.approval_status = 'APPROVED' AND lr.report_back_time IS NULL AND lr.end_time < NOW()
                THEN ROUND(TIMESTAMPDIFF(MINUTE, lr.end_time, NOW()) / 60.0, 1)
                ELSE 0.0
            END AS overdue_hours
        FROM leave_request lr
        JOIN student s ON s.student_id = lr.student_id
        JOIN class_info ci ON ci.class_id = s.class_id
        WHERE s.mentor_teacher_id = %s
          AND (
              lr.approval_status = 'PENDING'
              OR (lr.approval_status = 'APPROVED' AND lr.report_back_time IS NULL AND lr.end_time < NOW())
          )
        ORDER BY is_overdue DESC, lr.created_at DESC, lr.leave_id DESC
        LIMIT 12
        """,
        (teacher_id,),
        tag="待办中心：跨三届查询学业导师名下待审批与逾期未销假请假单",
    )
    for r in mentee_leaves:
        is_overdue = bool(to_int(r.get("is_overdue")))
        ltype_zh = _LEAVE_TYPE_LABEL.get(str(r.get("leave_type") or ""), "请假")
        items.append(
            _make_inbox_item(
                item_id=f"advisor-leave-{r['leave_id']}",
                category="MENTEE_OVERDUE_LEAVE" if is_overdue else "MENTEE_PENDING_LEAVE",
                urgency="HIGH",
                title=(
                    f"名下学生逾期未销假：{r['student_name']}（{r.get('grade_year')}级 · {r['leave_no']}）"
                    if is_overdue
                    else f"名下学生待审批请假：{r['student_name']}（{r.get('grade_year')}级 · {ltype_zh}）"
                ),
                subtitle=(
                    f"已超期 {to_float(r.get('overdue_hours'), 0.0, 1)} 小时（应于 {r.get('end_time')} 返校）· 去向：{r.get('destination') or '-'}"
                    if is_overdue
                    else f"{r['leave_no']} · {r.get('start_time')} ~ {r.get('end_time')} · 去向：{r.get('destination') or '-'}"
                ),
                target_module="leaves",
                target_query={
                    "leave_id": to_int(r["leave_id"]),
                    "overdue_only": is_overdue,
                    "status": "APPROVED" if is_overdue else "PENDING",
                },
                created_at=r.get("end_time") if is_overdue else r.get("created_at"),
            )
        )

    return items


@router.get("/api/auth/inbox", summary="按四类角色白名单聚合个人待办与高优告警消息中心")
def get_auth_inbox(
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """按角色精确白名单聚合待办与告警条目（支持 STUDENT / COMMITTEE / COUNSELOR & HEAD_TEACHER / ACADEMIC_ADVISOR）。"""
    role = str(current_user.get("role") or "").upper()
    class_id = resolve_user_class_id(current_user)
    teacher_role_type = (
        str(current_user.get("role_type") or "").upper() or None
        if role == "TEACHER"
        else None
    )

    items: List[Dict[str, Any]] = []
    if role == "STUDENT":
        sid = current_user.get("student_id")
        if sid:
            items.extend(_collect_student_self_inbox_items(class_id, int(sid)))
    elif role == "COMMITTEE":
        sid = current_user.get("student_id")
        if sid:
            items.extend(_collect_student_self_inbox_items(class_id, int(sid)))
        items.extend(_collect_committee_class_inbox_items(class_id))
    elif role == "TEACHER":
        tid = int(current_user["teacher_id"])
        if teacher_role_type == "ACADEMIC_ADVISOR":
            items.extend(_collect_academic_advisor_inbox_items(tid))
        else:
            items.extend(_collect_counselor_head_inbox_items(class_id, tid))

    # 同一紧急度内部按时间倒序（最新在前），同时保持紧急度 HIGH -> MEDIUM -> NORMAL
    items.sort(key=lambda it: str(it.get("created_at") or ""), reverse=True)
    items.sort(key=lambda it: _INBOX_URGENCY_RANK.get(str(it.get("urgency") or "NORMAL"), 2))

    urgent_count = sum(1 for it in items if it.get("urgency") == "HIGH")
    return {
        "role": role,
        "teacher_role_type": teacher_role_type,
        "class_id": class_id,
        "total_count": len(items),
        "urgent_count": urgent_count,
        "items": items,
    }


@router.get("/api/auth/me", summary="获取当前登录用户档案与实时待办态势")
def get_my_workspace_context(
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    class_id = resolve_user_class_id(current_user)
    class_row = query_one(
        """
        SELECT class_id, class_code, class_name, grade_year, major_name, department_name, student_count, advisor_summary
        FROM class_info
        WHERE class_id = %s
        """,
        (class_id,),
        tag="查询当前用户所属班级信息",
    )

    student_id = current_user.get("student_id")
    teacher_id = current_user.get("teacher_id")
    role = str(current_user.get("role") or "").upper()
    teacher_role_type = str(current_user.get("role_type") or "").upper() if role == "TEACHER" else None

    if student_id:
        personal_todos = _fetch_student_personal_todos(int(student_id))
    else:
        personal_todos = {
            "unread_mandatory_notices": [],
            "unread_notice_count": 0,
            "unpaid_fee_batches": [],
            "unpaid_fee_total_amount": 0.0,
            "registered_activity_count": 0,
        }

    pending_approval_count, pending_breakdown, overdue_unreported_leaves = _fetch_role_workspace(
        role,
        class_id,
        int(student_id) if student_id else None,
        teacher_id=int(teacher_id) if teacher_id else None,
        teacher_role_type=teacher_role_type,
    )

    return {
        "user": current_user,
        "class_info": class_row,
        "available_classes": current_user.get("available_classes") or [],
        "role": current_user["role"],
        "db_role": current_user["db_role"],
        "position_name": current_user.get("position_name"),
        "perm_scope": current_user.get("perm_scope"),
        "activity_points": current_user.get("activity_points"),
        "mentor_name": current_user.get("mentor_name"),
        "mentor_title": current_user.get("mentor_title"),
        "mentor_remark": current_user.get("mentor_remark"),
        "unread_mandatory_notice_count": personal_todos["unread_notice_count"],
        "unread_mandatory_notices": personal_todos["unread_mandatory_notices"][:5],
        "unpaid_fee_batch_count": len(personal_todos["unpaid_fee_batches"]),
        "unpaid_fee_total_amount": personal_todos["unpaid_fee_total_amount"],
        "unpaid_fee_batches": personal_todos["unpaid_fee_batches"],
        "registered_activity_count": personal_todos["registered_activity_count"],
        "pending_approval_count": pending_approval_count,
        "pending_breakdown": pending_breakdown,
        "overdue_unreported_leaves": overdue_unreported_leaves,
        "finance_view_scope": "STUDENT_APPLY" if role == "STUDENT" else "MANAGEMENT",
        "finance_nav_label": "班费申请" if role == "STUDENT" else "班费管理",
    }


@router.get("/api/dashboard/overview", summary="获取需鉴权的班级数据驾驶舱聚合视图")
def get_dashboard_overview(
    request: Request,
    class_id: Optional[int] = Query(default=None, ge=1, description="班级 ID，默认跟随当前角色所选年级"),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    auto_close_expired_activities_throttled()

    viewer_role = str(current_user.get("role") or "").upper()
    viewer_sid = current_user.get("student_id")
    viewer_tid = int(current_user["teacher_id"]) if current_user.get("teacher_id") else None

    if getattr(request.state, "x_class_id", None) is not None:
        target_class_id = int(request.state.x_class_id)
    elif viewer_role == "TEACHER" and class_id is not None:
        target_class_id = int(class_id)
    else:
        target_class_id = int(current_user.get("class_id") or class_id or 1)

    can_view_class_affairs = viewer_role in {"COMMITTEE", "TEACHER"}
    is_ordinary_student = viewer_role == "STUDENT"
    role_scope = "TEACHER" if viewer_role == "TEACHER" else ("COMMITTEE" if viewer_role == "COMMITTEE" else "STUDENT")

    # 1. 班级公共非敏感基础概况 + 活动态势（按 class_id 共享 15s 短 TTL 读缓存，零敏感字段）
    public_bundle = read_cache.get("dashboard_class_public", target_class_id)
    if public_bundle is None:
        class_overview = _fetch_class_overview(target_class_id)
        activity_stats = _fetch_activity_stats(target_class_id)
        read_cache.set(
            "dashboard_class_public",
            target_class_id,
            {"class_overview": class_overview, "activity_stats": activity_stats},
            ttl=_DASHBOARD_READ_CACHE_TTL,
            class_id=target_class_id,
        )
    else:
        class_overview = public_bundle["class_overview"]
        activity_stats = public_bundle["activity_stats"]

    # 2. 活跃度排行与事务矩阵（管理/导师视角走 (class_id, role_scope) 隔离缓存；学生绝不读取或复用管理端全班缓存）
    my_affairs_record: Optional[Dict[str, Any]] = None
    student_profile: Optional[Dict[str, Any]] = None
    my_mentor: Optional[Dict[str, Any]] = None
    my_summary: Optional[Dict[str, Any]] = None

    if is_ordinary_student:
        # 普通学生视角：严格按 (class_id, student_id) 隔离本人工作台缓存，绝不触碰管理端全班缓存
        visible_leaderboard: List[Dict[str, Any]] = []
        visible_cohort_matrix: List[Dict[str, Any]] = []
        if viewer_sid is not None:
            sid_int = int(viewer_sid)
            stu_self_key = (target_class_id, sid_int)
            self_bundle = read_cache.get("dashboard_student_self", stu_self_key)
            if self_bundle is None:
                my_affairs_record = _fetch_student_self_engagement(target_class_id, sid_int)
                student_profile, my_mentor, my_summary = _fetch_student_workbench_enrichment(
                    sid_int,
                    target_class_id,
                    class_overview,
                    my_affairs_record,
                    current_user,
                )
                if my_affairs_record is not None:
                    my_affairs_record = {
                        **my_affairs_record,
                        "personal_attendance_rate": student_profile["personal_attendance_rate"],
                    }
                counselor_fields = {
                    "counselor_name": my_mentor.get("counselor_name"),
                    "counselor_office": my_mentor.get("counselor_office"),
                    "counselor_phone": my_mentor.get("counselor_phone"),
                    "counselor_email": my_mentor.get("counselor_email"),
                }
                read_cache.set(
                    "dashboard_student_self",
                    stu_self_key,
                    {
                        "my_affairs_record": my_affairs_record,
                        "student_profile": student_profile,
                        "my_mentor": my_mentor,
                        "my_summary": my_summary,
                        "counselor_fields": counselor_fields,
                    },
                    ttl=_DASHBOARD_READ_CACHE_TTL,
                    class_id=target_class_id,
                )
            else:
                my_affairs_record = self_bundle["my_affairs_record"]
                student_profile = self_bundle["student_profile"]
                my_mentor = self_bundle["my_mentor"]
                my_summary = self_bundle["my_summary"]
                counselor_fields = self_bundle["counselor_fields"]
            class_overview = {**class_overview, **counselor_fields}
    else:
        # _fetch_engagement_data 已保证 COMMITTEE 视角置空 leave_count/pending_leave_count/poll_votes_cast
        engagement_top12, cohort_engagement_matrix = _fetch_engagement_data(
            target_class_id,
            limit=12,
            viewer_teacher_id=viewer_tid,
            viewer_role=viewer_role,
            viewer_student_id=int(viewer_sid) if viewer_sid is not None else None,
        )
        if viewer_sid is not None:
            my_affairs_record = next(
                (item for item in cohort_engagement_matrix if to_int(item.get("student_id")) == int(viewer_sid)),
                None,
            )
        visible_leaderboard = engagement_top12 if can_view_class_affairs else []
        visible_cohort_matrix = cohort_engagement_matrix if can_view_class_affairs else []

    # 3. 治理风控态势（按 (class_id, role_scope) 严格隔离，避免角色间待审数串台）
    gov_key = (target_class_id, role_scope)
    governance_summary = read_cache.get("dashboard_governance", gov_key)
    if governance_summary is None:
        governance_summary = _fetch_governance_summary(
            target_class_id,
            to_int(class_overview.get("student_count"), 32),
            include_pending_approvals=not is_ordinary_student,
        )
        if viewer_role != "TEACHER":
            governance_summary = {
                **governance_summary,
                "pending_leave_count": 0,
                **({"pending_claim_count": 0} if is_ordinary_student else {}),
            }
        read_cache.set(
            "dashboard_governance",
            gov_key,
            governance_summary,
            ttl=_DASHBOARD_READ_CACHE_TTL,
            class_id=target_class_id,
        )

    db_kernel_health = _fetch_db_kernel_health()

    # 4. 隐私不变量：普通学生视角严格隔离全班财务总账、预算与流水，绝不访问管理端财务缓存
    if is_ordinary_student:
        visible_fund_account: Optional[Dict[str, Any]] = None
        visible_budget_execution: List[Dict[str, Any]] = []
        visible_recent_transactions: List[Dict[str, Any]] = []
    else:
        fin_bundle = read_cache.get("dashboard_mgmt_finance", target_class_id)
        if fin_bundle is None:
            visible_fund_account = get_fund_account_and_identity(target_class_id)["dashboard_fund_account"]
            visible_budget_execution = _fetch_budget_execution(target_class_id)
            visible_recent_transactions = _fetch_recent_transactions(target_class_id, limit=10)
            read_cache.set(
                "dashboard_mgmt_finance",
                target_class_id,
                {
                    "fund_account": visible_fund_account,
                    "budget_execution": visible_budget_execution,
                    "recent_transactions": visible_recent_transactions,
                },
                ttl=_DASHBOARD_READ_CACHE_TTL,
                class_id=target_class_id,
            )
        else:
            visible_fund_account = fin_bundle["fund_account"]
            visible_budget_execution = fin_bundle["budget_execution"]
            visible_recent_transactions = fin_bundle["recent_transactions"]

    return {
        "class_info": class_overview,
        "fund_account": visible_fund_account,
        "activity_stats": activity_stats,
        "budget_execution": visible_budget_execution,
        "recent_transactions": visible_recent_transactions,
        "engagement_leaderboard": visible_leaderboard,
        "cohort_engagement_matrix": visible_cohort_matrix,
        "my_affairs_record": my_affairs_record,
        "student_profile": student_profile,
        "my_mentor": my_mentor,
        "my_summary": my_summary,
        "can_view_class_affairs_records": can_view_class_affairs,
        "finance_view_scope": "STUDENT_APPLY" if is_ordinary_student else "MANAGEMENT",
        "finance_nav_label": "班费申请" if is_ordinary_student else "班费管理",
        "governance_summary": governance_summary,
        "db_kernel_health": db_kernel_health,
        "viewer": current_user,
    }


@router.get("/api/dashboard/mentees", summary="跨年级学业导师指导学生全景名册（仅教师）")
def get_teacher_mentees(
    current_user: Dict[str, Any] = Depends(require_teacher),
) -> Dict[str, Any]:
    teacher_id = int(current_user["teacher_id"])

    # 使用单次 CTE 批量核算导师名下全部学子的已结算活动出勤率，彻底消除逐行 fn_student_attendance_rate N+1 调用
    rows = query_all(
        f"""
        WITH mentee_ids AS (
            SELECT s.student_id
            FROM student s
            WHERE s.mentor_teacher_id = %s
        ),
        att_stats AS (
            SELECT
                ar.student_id,
                COUNT(*) AS total_settled,
                COUNT(CASE WHEN cr.attendance_status IN ('PRESENT', 'LATE', 'LEAVE') THEN 1 END) AS attended_cnt
            FROM mentee_ids m
            JOIN activity_registration ar
              ON ar.student_id = m.student_id
             AND ar.reg_status = 'REGISTERED'
            JOIN checkin_session cs
              ON cs.activity_id = ar.activity_id
             AND cs.session_status = 'SETTLED'
            LEFT JOIN checkin_record cr
              ON cr.session_id = cs.session_id
             AND cr.student_id = ar.student_id
            GROUP BY ar.student_id
        )
        SELECT
            {_MENTEE_OVERVIEW_COLUMNS},
            CASE
                WHEN COALESCE(att.total_settled, 0) = 0 THEN 100.00
                ELSE ROUND(LEAST(100.00, (att.attended_cnt / att.total_settled) * 100), 2)
            END AS attendance_rate
        FROM v_mentor_mentee_overview v
        LEFT JOIN att_stats att ON att.student_id = v.student_id
        WHERE v.mentor_teacher_id = %s
        ORDER BY v.grade_year ASC, v.activity_points DESC, v.student_no ASC
        """,
        (teacher_id, teacher_id),
        tag="通过 v_mentor_mentee_overview 与单次 CTE 批量核算跨年级指导学生出勤率（消除 N+1）",
    )

    mentees: List[Dict[str, Any]] = []
    breakdown_map: Dict[int, Dict[str, Any]] = {}

    for r in rows:
        sid = int(r["student_id"])
        cid = int(r["class_id"])
        grade_year = int(r["grade_year"])
        att_rate = (
            round(max(0.0, min(100.0, to_float(r["attendance_rate"]))), 2)
            if r.get("attendance_rate") is not None
            else 100.0
        )

        mentees.append(
            {
                "student_id": sid,
                "student_no": r.get("student_no"),
                "student_name": r.get("student_name"),
                "real_name": r.get("student_name"),
                "gender": r.get("gender"),
                "dorm_room": r.get("dorm_room"),
                "class_id": cid,
                "class_code": r.get("class_code"),
                "class_name": r.get("class_name"),
                "grade_year": grade_year,
                "mentor_teacher_id": to_int(r.get("mentor_teacher_id"), teacher_id),
                "mentor_teacher_no": r.get("mentor_teacher_no"),
                "mentor_name": r.get("mentor_name"),
                "mentor_office": r.get("mentor_office"),
                "mentor_remark": r.get("mentor_remark"),
                "activity_points": to_int(r.get("activity_points")),
                "account_status": r.get("account_status") or "ACTIVE",
                "registered_activity_cnt": to_int(r.get("registered_activity_cnt")),
                "attended_session_cnt": to_int(r.get("attended_session_cnt")),
                "pending_leave_cnt": to_int(r.get("pending_leave_cnt")),
                "unread_required_notice_cnt": to_int(r.get("unread_required_notice_cnt")),
                "unpaid_fee_cnt": to_int(r.get("unpaid_fee_cnt")),
                "attendance_rate": att_rate,
                "personal_attendance_rate": att_rate,
            }
        )

        if cid not in breakdown_map:
            breakdown_map[cid] = {
                "class_id": cid,
                "grade_year": grade_year,
                "class_name": r.get("class_name"),
                "count": 0,
            }
        breakdown_map[cid]["count"] += 1

    grade_breakdown = sorted(breakdown_map.values(), key=lambda g: (g["grade_year"], g["class_id"]))

    return {
        "teacher_id": teacher_id,
        "teacher_name": current_user.get("real_name") or current_user.get("name"),
        "role_type": current_user.get("role_type"),
        "total_mentees": len(mentees),
        "grade_breakdown": grade_breakdown,
        "mentees": mentees,
    }


@router.get("/api/dashboard/grades-summary", summary="辅导员三届年级待办审批与阳光班费横向对比")
def get_grades_summary(
    current_user: Dict[str, Any] = Depends(require_teacher),
) -> Dict[str, Any]:
    # 使用单次分组 CTE 替代按班级循环的相关子查询，并直接 1:1 关联 class_fund_account (uk_fund_account_class)
    rows = query_all(
        """
        WITH lr_agg AS (
            SELECT
                s.class_id,
                COALESCE(SUM(CASE WHEN lr.approval_status = 'PENDING' THEN 1 ELSE 0 END), 0) AS pending_leaves,
                COALESCE(
                    SUM(
                        CASE
                            WHEN lr.approval_status = 'APPROVED'
                             AND lr.report_back_time IS NULL
                             AND lr.end_time < NOW()
                            THEN 1 ELSE 0
                        END
                    ),
                    0
                ) AS overdue_unreported_leaves
            FROM leave_request lr
            JOIN student s ON s.student_id = lr.student_id
            WHERE lr.approval_status IN ('PENDING', 'APPROVED')
            GROUP BY s.class_id
        ),
        fb_agg AS (
            SELECT cfa.class_id, COUNT(*) AS pending_budgets
            FROM fund_budget fb
            JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
            WHERE fb.approval_status = 'PENDING'
            GROUP BY cfa.class_id
        ),
        ec_agg AS (
            SELECT cfa.class_id, COUNT(*) AS pending_claims
            FROM expense_claim ec
            JOIN fund_budget fb ON fb.budget_id = ec.budget_id
            JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
            WHERE ec.audit_status = 'PENDING'
            GROUP BY cfa.class_id
        ),
        ac_agg AS (
            SELECT ap.class_id, COUNT(*) AS pending_candidates
            FROM award_candidate ac
            JOIN award_poll ap ON ap.poll_id = ac.poll_id
            WHERE ac.qualify_status = 'PENDING'
            GROUP BY ap.class_id
        ),
        mand_notice_agg AS (
            SELECT class_id, COUNT(*) AS mand_cnt
            FROM notice
            WHERE require_confirm = 1
            GROUP BY class_id
        ),
        active_stu_agg AS (
            SELECT class_id, COUNT(*) AS active_stu_cnt
            FROM student
            WHERE account_status = 'ACTIVE'
            GROUP BY class_id
        ),
        read_mand_agg AS (
            SELECT n.class_id, COUNT(*) AS read_cnt
            FROM notice n
            JOIN notice_read nr ON nr.notice_id = n.notice_id
            JOIN student s
              ON s.student_id = nr.student_id
             AND s.class_id = n.class_id
             AND s.account_status = 'ACTIVE'
            WHERE n.require_confirm = 1
            GROUP BY n.class_id
        )
        SELECT
            ci.class_id,
            ci.class_code,
            ci.class_name,
            ci.grade_year,
            ci.student_count,
            COALESCE(lr_agg.pending_leaves, 0) AS pending_leaves,
            COALESCE(lr_agg.overdue_unreported_leaves, 0) AS overdue_unreported_leaves,
            COALESCE(ec_agg.pending_claims, 0) AS pending_claims,
            COALESCE(fb_agg.pending_budgets, 0) AS pending_budgets,
            COALESCE(ac_agg.pending_candidates, 0) AS pending_candidates,
            COALESCE(cfa.current_balance, 0.00) AS fund_balance,
            GREATEST(
                COALESCE(mn.mand_cnt, 0) * COALESCE(ast.active_stu_cnt, 0) - COALESCE(rm.read_cnt, 0),
                0
            ) AS unread_required_notices
        FROM class_info ci
        LEFT JOIN class_fund_account cfa ON cfa.class_id = ci.class_id
        LEFT JOIN lr_agg ON lr_agg.class_id = ci.class_id
        LEFT JOIN ec_agg ON ec_agg.class_id = ci.class_id
        LEFT JOIN fb_agg ON fb_agg.class_id = ci.class_id
        LEFT JOIN ac_agg ON ac_agg.class_id = ci.class_id
        LEFT JOIN mand_notice_agg mn ON mn.class_id = ci.class_id
        LEFT JOIN active_stu_agg ast ON ast.class_id = ci.class_id
        LEFT JOIN read_mand_agg rm ON rm.class_id = ci.class_id
        ORDER BY ci.grade_year ASC, ci.class_id ASC
        """,
        tag="CTE 索引差集汇总2024/2025/2026三届年级待办审批、未读通知与阳光班费对比态势",
    )

    grades: List[Dict[str, Any]] = []
    for r in rows:
        grade_year = int(r["grade_year"])
        p_leaves = to_int(r.get("pending_leaves"))
        overdue_leaves = to_int(r.get("overdue_unreported_leaves"))
        p_claims = to_int(r.get("pending_claims"))
        p_budgets = to_int(r.get("pending_budgets"))
        p_candidates = to_int(r.get("pending_candidates"))
        grades.append(
            {
                "class_id": int(r["class_id"]),
                "class_code": r.get("class_code"),
                "class_name": r.get("class_name"),
                "grade_year": grade_year,
                "grade_label": f"{grade_year}级",
                "student_count": to_int(r.get("student_count")),
                "pending_leaves": p_leaves,
                "overdue_unreported_leaves": overdue_leaves,
                "pending_claims": p_claims,
                "pending_budgets": p_budgets,
                "pending_candidates": p_candidates,
                "pending_total": p_leaves + p_claims + p_budgets + p_candidates,
                "fund_balance": to_float(r.get("fund_balance"), 0.0, 2),
                "unread_required_notices": to_int(r.get("unread_required_notices")),
            }
        )

    total_overdue_leaves = sum(g["overdue_unreported_leaves"] for g in grades)
    return {
        "teacher_id": int(current_user["teacher_id"]),
        "teacher_name": current_user.get("real_name") or current_user.get("name"),
        "role_type": current_user.get("role_type"),
        "is_counselor": is_counselor_user(current_user),
        "active_class_id": resolve_user_class_id(current_user),
        "overdue_unreported_leaves": total_overdue_leaves,
        "grades": grades,
        "items": grades,
        "totals": {
            "student_count": sum(g["student_count"] for g in grades),
            "pending_leaves": sum(g["pending_leaves"] for g in grades),
            "overdue_unreported_leaves": total_overdue_leaves,
            "pending_claims": sum(g["pending_claims"] for g in grades),
            "pending_budgets": sum(g["pending_budgets"] for g in grades),
            "pending_candidates": sum(g["pending_candidates"] for g in grades),
            "pending_total": sum(g["pending_total"] for g in grades),
            "fund_balance": round(sum(g["fund_balance"] for g in grades), 2),
            "unread_required_notices": sum(g["unread_required_notices"] for g in grades),
        },
    }
