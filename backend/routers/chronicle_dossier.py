"""班级数字年鉴聚合、学生个人成长档案与实践成绩单防伪核验路由。"""

from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status

from backend.auth import get_current_user, get_optional_user
from backend.db import query_all, query_one
from backend.services.cache_invalidator import read_cache
from backend.services.chronicle_service import (
    FIVE_DIM_SPECS,
    compute_five_dim_radar_scores,
    fetch_class_benchmarks,
    fetch_class_engagement_ranking_cached,
    fetch_cohort_engagement_metrics,
    fetch_student_self_engagement_row,
    resolve_effective_benchmarks,
)
from backend.utils import mask_phone, parse_json_maybe, resolve_user_class_id, to_float, to_int

router = APIRouter(prefix="/api/chronicle", tags=["Class Chronicle & Dossier"])

_CHRONICLE_CLASS_INFO_CACHE_TTL = 120.0
_CHRONICLE_OVERVIEW_CACHE_TTL = 15.0

_EMPTY_ADJACENT: Dict[str, Any] = {
    "prev_student_id": None,
    "next_student_id": None,
    "prev_student_no": None,
    "prev_real_name": None,
    "next_student_no": None,
    "next_real_name": None,
}
_VALID_CHRONICLE_TRACKS = {"ALL", "ACTIVITY", "ANNOUNCEMENT", "POLL", "FINANCE"}
_VALID_CHRONICLE_ORDERS = {"asc", "desc"}
_TEACHER_ROLE_LABELS = {
    "HEAD_TEACHER": "班主任",
    "COUNSELOR": "专职辅导员",
    "ACADEMIC_ADVISOR": "学业与竞赛导师",
}
_METRIC_BOOL_KEYS = {"is_mandatory", "has_summary", "is_featured", "is_anonymous"}
_TRANSCRIPT_SALT = "IEEE202401_TRANSCRIPT_SALT_2026"
_TRANSCRIPT_CODE_PREFIX = "IEEE-CCT-2026-"
_TRANSCRIPT_CODE_LEN = len(_TRANSCRIPT_CODE_PREFIX) + 8
_TRANSCRIPT_VERIFY_HINT = "可在系统任意页面输入核验码验证成绩单真伪"


def _fetch_student_profile(student_id: int) -> Dict[str, Any]:
    row = query_one(
        """
        SELECT
            s.student_id, s.class_id, ci.class_code, ci.class_name, ci.grade_year,
            s.student_no, s.real_name, s.gender, s.phone, s.email, s.dorm_room,
            s.political_status, s.activity_points, s.account_status, s.avatar_color,
            s.mentor_teacher_id, s.mentor_remark,
            mt.real_name AS mentor_name, mt.title_name AS mentor_title,
            cm.committee_id, cm.position_name, cm.duty_desc, cm.term_name,
            cm.is_active AS committee_is_active
        FROM student s
        JOIN class_info ci ON ci.class_id = s.class_id
        LEFT JOIN teacher mt ON mt.teacher_id = s.mentor_teacher_id
        LEFT JOIN committee_member cm ON cm.student_id = s.student_id AND cm.is_active = 1
        WHERE s.student_id = %s
        ORDER BY CASE WHEN cm.perm_scope = 'ALL' THEN 0 ELSE 1 END, cm.committee_id ASC
        LIMIT 1
        """,
        (student_id,),
        tag="查询学生成长档案基础资料、学业导师与在任班委信息",
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到学生成长档案 (student_id={student_id})",
        )
    return row


def _authorize_student_access(
    student_id: int,
    current_user: Dict[str, Any],
    *,
    committee_cross_class_detail: str,
) -> Tuple[str, Dict[str, Any]]:
    viewer_role = str(current_user.get("role") or "").upper()
    if viewer_role == "STUDENT" and to_int(current_user.get("student_id")) != int(student_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限受限：学生仅可查看本人的个人成长档案与实践成绩单",
        )
    raw_student = _fetch_student_profile(student_id)
    if viewer_role == "COMMITTEE" and int(raw_student["class_id"]) != int(current_user["class_id"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=committee_cross_class_detail,
        )
    return viewer_role, raw_student


def _fetch_dossier_cohort_metrics(
    class_id: int,
    student_id: int,
    mandatory_notice_total: int,
) -> List[Dict[str, Any]]:
    """单次全班 CTE 聚合 5 维雷达指标与综合活跃度得分（与 sp_student_engagement_ranking 公式严格一致）。"""
    cid = int(class_id)
    extra_sid = int(student_id)
    mnc_total = max(0, int(mandatory_notice_total))
    return query_all(
        """
        WITH primary_committee AS (
            SELECT
                cm.student_id,
                cm.committee_id,
                cm.position_name,
                ROW_NUMBER() OVER (
                    PARTITION BY cm.student_id
                    ORDER BY CASE WHEN cm.perm_scope = 'ALL' THEN 0 ELSE 1 END, cm.committee_id ASC
                ) AS rn
            FROM committee_member cm
            WHERE cm.is_active = 1
        ),
        att_agg AS (
            SELECT
                cr.student_id,
                SUM(CASE WHEN cr.attendance_status IN ('PRESENT', 'LATE') THEN 1 ELSE 0 END) AS attended_count,
                SUM(
                    CASE cr.attendance_status
                        WHEN 'PRESENT' THEN 1.0
                        WHEN 'LATE'    THEN 0.7
                        WHEN 'LEAVE'   THEN 0.8
                        ELSE 0.0
                    END
                ) AS weighted_attendance,
                SUM(CASE WHEN cr.attendance_status = 'PRESENT' THEN 1 ELSE 0 END) AS present_cnt,
                SUM(CASE WHEN cr.attendance_status = 'LATE'    THEN 1 ELSE 0 END) AS late_cnt,
                SUM(CASE WHEN cr.attendance_status = 'LEAVE'   THEN 1 ELSE 0 END) AS leave_cnt
            FROM checkin_record cr
            JOIN checkin_session cs ON cs.session_id = cr.session_id
            JOIN activity a ON a.activity_id = cs.activity_id
            WHERE a.class_id = %s
            GROUP BY cr.student_id
        ),
        notice_agg AS (
            SELECT nr.student_id, COUNT(*) AS mandatory_notice_read
            FROM notice_read nr
            JOIN notice n ON n.notice_id = nr.notice_id
            WHERE n.class_id = %s AND n.require_confirm = 1
            GROUP BY nr.student_id
        ),
        vote_agg AS (
            SELECT av.voter_student_id AS student_id, COUNT(*) AS poll_votes_cast
            FROM award_poll ap
            STRAIGHT_JOIN award_candidate ac ON ac.poll_id = ap.poll_id
            STRAIGHT_JOIN award_vote av ON av.candidate_id = ac.candidate_id
            WHERE ap.class_id = %s
            GROUP BY av.voter_student_id
        ),
        fee_agg AS (
            SELECT
                fp.student_id,
                COUNT(*) AS fee_total_batches,
                SUM(CASE WHEN fp.pay_status = 'PAID' THEN 1 ELSE 0 END) AS fee_paid_batches
            FROM fee_payment fp
            JOIN fee_collection_batch fcb ON fcb.batch_id = fp.batch_id
            JOIN class_fund_account cfa ON cfa.account_id = fcb.account_id
            WHERE cfa.class_id = %s
            GROUP BY fp.student_id
        ),
        class_poll_leaderboard AS (
            SELECT
                ac.student_id,
                ac.qualify_status,
                IF(
                    ac.qualify_status = 'QUALIFIED' AND RANK() OVER w_poll <= ap.award_quota,
                    1,
                    0
                ) AS is_within_quota
            FROM award_poll ap
            JOIN award_candidate ac ON ac.poll_id = ap.poll_id
            JOIN student s ON s.student_id = ac.student_id
            WHERE ap.class_id = %s
            WINDOW w_poll AS (
                PARTITION BY ac.poll_id
                ORDER BY ac.vote_count DESC, s.activity_points DESC, ac.milestone_count DESC
            )
        ),
        honor_agg AS (
            SELECT
                cpl.student_id,
                SUM(CASE WHEN cpl.is_within_quota = 1 THEN 1 ELSE 0 END) AS awards_count,
                MAX(
                    CASE
                        WHEN cpl.is_within_quota = 1 THEN 35
                        WHEN cpl.qualify_status = 'QUALIFIED' THEN 25
                        WHEN cpl.qualify_status = 'PENDING' THEN 10
                        ELSE 0
                    END
                ) AS honor_tier_score
            FROM class_poll_leaderboard cpl
            GROUP BY cpl.student_id
        ),
        reg_agg AS (
            SELECT
                ar.student_id,
                COUNT(*) AS registered_activity_count,
                SUM(CASE WHEN a.activity_status IN ('OPEN', 'FULL') THEN 1 ELSE 0 END) AS upcoming_reg_count
            FROM activity_registration ar
            JOIN activity a ON a.activity_id = ar.activity_id
            WHERE a.class_id = %s
              AND ar.reg_status = 'REGISTERED'
            GROUP BY ar.student_id
        ),
        base_metrics AS (
            SELECT
                s.student_id,
                s.class_id,
                s.student_no,
                s.real_name,
                s.account_status,
                s.activity_points,
                ci.class_code,
                ci.class_name AS class_full_name,
                pc.committee_id,
                pc.position_name,
                CASE WHEN pc.committee_id IS NOT NULL THEN 1 ELSE 0 END AS is_committee,
                COALESCE(aa.attended_count, 0) AS attended_count,
                COALESCE(aa.weighted_attendance, 0.0) AS weighted_attendance,
                COALESCE(aa.present_cnt, 0) AS present_cnt,
                COALESCE(aa.late_cnt, 0) AS late_cnt,
                COALESCE(aa.leave_cnt, 0) AS leave_cnt,
                COALESCE(na.mandatory_notice_read, 0) AS mandatory_notice_read,
                COALESCE(va.poll_votes_cast, 0) AS poll_votes_cast,
                COALESCE(va.poll_votes_cast, 0) AS votes_count,
                COALESCE(fa.fee_total_batches, 0) AS fee_total_batches,
                COALESCE(fa.fee_paid_batches, 0) AS fee_paid_batches,
                COALESCE(ha.awards_count, 0) AS awards_count,
                COALESCE(ha.honor_tier_score, 0) AS honor_tier_score,
                COALESCE(ra.registered_activity_count, 0) AS registered_activity_count,
                COALESCE(ra.upcoming_reg_count, 0) AS upcoming_reg_count,
                IF(
                    %s = 0,
                    100.00,
                    COALESCE(na.mandatory_notice_read, 0) * 100.0 / NULLIF(%s, 0)
                ) AS raw_confirm_rate
            FROM student s
            JOIN class_info ci ON ci.class_id = s.class_id
            LEFT JOIN primary_committee pc ON pc.student_id = s.student_id AND pc.rn = 1
            LEFT JOIN att_agg aa ON aa.student_id = s.student_id
            LEFT JOIN notice_agg na ON na.student_id = s.student_id
            LEFT JOIN vote_agg va ON va.student_id = s.student_id
            LEFT JOIN fee_agg fa ON fa.student_id = s.student_id
            LEFT JOIN honor_agg ha ON ha.student_id = s.student_id
            LEFT JOIN reg_agg ra ON ra.student_id = s.student_id
            WHERE s.class_id = %s
              AND (s.account_status = 'ACTIVE' OR s.student_id = %s)
        )
        SELECT
            bm.student_id,
            bm.class_id,
            bm.student_no,
            bm.real_name,
            bm.account_status,
            bm.activity_points,
            bm.class_code,
            bm.class_full_name,
            bm.committee_id,
            bm.position_name,
            bm.is_committee,
            bm.attended_count,
            bm.weighted_attendance,
            bm.present_cnt,
            bm.late_cnt,
            bm.leave_cnt,
            bm.mandatory_notice_read,
            bm.poll_votes_cast,
            bm.votes_count,
            bm.fee_total_batches,
            bm.fee_paid_batches,
            bm.awards_count,
            bm.honor_tier_score,
            bm.registered_activity_count,
            bm.upcoming_reg_count,
            ROUND(bm.raw_confirm_rate, 2) AS notice_confirm_rate_pct,
            ROUND(
                bm.activity_points * 5.0
                + bm.attended_count * 6.0
                + bm.raw_confirm_rate * 0.25
                + bm.poll_votes_cast * 3.0,
                2
            ) AS engagement_score
        FROM base_metrics bm
        ORDER BY bm.student_no ASC, bm.student_id ASC
        """,
        (cid, cid, cid, cid, cid, cid, mnc_total, mnc_total, cid, extra_sid),
        tag="单次全班综合 CTE 同步聚合 5 维雷达指标与综合活跃度得分（消除双重扫描）",
    )


def _build_engagement_snapshot_from_cohort(
    cohort_rows: List[Dict[str, Any]],
    student_id: int,
    mandatory_notice_total: int,
    fallback_points: int,
) -> Dict[str, Any]:
    """复用单次全班聚合结果按 sp_student_engagement_ranking 同口径计算活跃度得分与 DENSE_RANK。"""
    active_rows = [
        r for r in cohort_rows
        if str(r.get("account_status") or "ACTIVE").upper() == "ACTIVE"
    ]
    total_students = len(active_rows)
    target_row = next((r for r in active_rows if to_int(r.get("student_id")) == int(student_id)), None)

    if target_row is not None:
        def _rank_key(r: Dict[str, Any]) -> Tuple[int, int, int, int]:
            return (
                -to_int(r.get("activity_points")),
                -to_int(r.get("attended_count")),
                -to_int(r.get("mandatory_notice_read")),
                -to_int(r.get("poll_votes_cast")),
            )

        distinct_keys = sorted({_rank_key(r) for r in active_rows})
        rank = distinct_keys.index(_rank_key(target_row)) + 1
        percentile = (
            round(max(0.0, min(100.0, (total_students - rank + 1) * 100.0 / total_students)), 1)
            if total_students > 0
            else 100.0
        )
        return {
            "engagement_score": to_float(target_row.get("engagement_score"), ndigits=2),
            "engagement_rank": rank,
            "total_students": total_students,
            "percentile_pct": percentile,
            "registered_activity_count": to_int(target_row.get("registered_activity_count")),
            "attended_session_count": to_int(target_row.get("attended_count")),
            "mandatory_notice_read": to_int(target_row.get("mandatory_notice_read")),
            "mandatory_notice_total": int(mandatory_notice_total),
            "notice_confirm_rate_pct": to_float(target_row.get("notice_confirm_rate_pct"), ndigits=2),
            "poll_votes_cast": to_int(target_row.get("poll_votes_cast")),
        }

    return {
        "engagement_score": round(float(fallback_points) * 5.0, 2),
        "engagement_rank": total_students + 1,
        "total_students": max(total_students, 1),
        "percentile_pct": 0.0,
        "registered_activity_count": 0,
        "attended_session_count": 0,
        "mandatory_notice_read": 0,
        "mandatory_notice_total": 0,
        "notice_confirm_rate_pct": 0.0,
        "poll_votes_cast": 0,
    }


def _compute_engagement_radar_and_adjacent(
    class_id: int,
    student_id: int,
    fallback_points: int,
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    raw_benchmarks = fetch_class_benchmarks(
        class_id,
        tag="汇总班级 5 维雷达全局基准分母（最高积分/总签到场次/必读通知/投票限额）",
    )
    cohort_rows = _fetch_dossier_cohort_metrics(
        class_id=class_id,
        student_id=student_id,
        mandatory_notice_total=to_int(raw_benchmarks.get("mandatory_notice_total")),
    )
    engagement_snapshot = _build_engagement_snapshot_from_cohort(
        cohort_rows=cohort_rows,
        student_id=student_id,
        mandatory_notice_total=to_int(raw_benchmarks.get("mandatory_notice_total")),
        fallback_points=fallback_points,
    )
    effective_benchmarks = resolve_effective_benchmarks(raw_benchmarks, cohort_rows)

    adjacent_students = dict(_EMPTY_ADJACENT)
    if len(cohort_rows) > 1:
        idx = next((i for i, r in enumerate(cohort_rows) if int(r["student_id"]) == int(student_id)), -1)
        if idx >= 0:
            prev_row = cohort_rows[(idx - 1) % len(cohort_rows)]
            next_row = cohort_rows[(idx + 1) % len(cohort_rows)]
            adjacent_students = {
                "prev_student_id": int(prev_row["student_id"]),
                "next_student_id": int(next_row["student_id"]),
                "prev_student_no": str(prev_row["student_no"]),
                "prev_real_name": str(prev_row["real_name"]),
                "next_student_no": str(next_row["student_no"]),
                "next_real_name": str(next_row["real_name"]),
            }

    per_student_scores: Dict[int, Dict[str, Tuple[float, str]]] = {}
    active_cohort_ids: List[int] = []
    for r in cohort_rows:
        sid = int(r["student_id"])
        if str(r.get("account_status") or "ACTIVE").upper() == "ACTIVE":
            active_cohort_ids.append(sid)
        radar = compute_five_dim_radar_scores(r, effective_benchmarks)
        per_student_scores[sid] = {
            key: (radar["scores"][key], radar["raw_displays"][key]) for key, _ in FIVE_DIM_SPECS
        }

    baseline_ids = active_cohort_ids or list(per_student_scores.keys())
    target_scores = per_student_scores.get(int(student_id), {})
    dimensions: List[Dict[str, Any]] = []
    student_vector: List[float] = []
    class_avg_vector: List[float] = []

    for key, label in FIVE_DIM_SPECS:
        cohort_vals = [per_student_scores[sid][key][0] for sid in baseline_ids if sid in per_student_scores]
        stu_val, raw_display = target_scores.get(key, (0.0, "--"))
        class_avg = round(sum(cohort_vals) / len(cohort_vals), 1) if cohort_vals else 0.0
        class_max = round(max(cohort_vals), 1) if cohort_vals else 0.0
        dimensions.append(
            {
                "key": key,
                "label": label,
                "max": 100,
                "student_value": stu_val,
                "class_avg": class_avg,
                "class_max": class_max,
                "delta": round(stu_val - class_avg, 1),
                "raw_display": raw_display,
            }
        )
        student_vector.append(stu_val)
        class_avg_vector.append(class_avg)

    return (
        engagement_snapshot,
        {
            "dimensions": dimensions,
            "student_vector": student_vector,
            "class_avg_vector": class_avg_vector,
        },
        adjacent_students,
    )


def _fetch_activity_records(class_id: int, student_id: int) -> List[Dict[str, Any]]:
    rows = query_all(
        """
        SELECT
            a.activity_id, a.title, a.subtitle, ac.category_name, ac.badge_color,
            a.location, a.start_time, a.end_time, a.activity_status,
            a.reward_points, a.is_mandatory, ar.reg_status, ar.registered_at,
            cr_latest.session_id, cr_latest.session_title, cr_latest.attendance_status,
            cr_latest.checkin_time, COALESCE(cr_latest.points_awarded, 0) AS points_awarded,
            cr_latest.operator_note
        FROM activity a
        JOIN activity_category ac ON ac.category_id = a.category_id
        LEFT JOIN activity_registration ar
            ON ar.activity_id = a.activity_id AND ar.student_id = %s
        LEFT JOIN (
            SELECT
                cs.activity_id, cs.session_id, cs.session_title,
                cr.attendance_status, cr.checkin_time, cr.points_awarded, cr.operator_note,
                ROW_NUMBER() OVER (PARTITION BY cs.activity_id ORDER BY cs.session_id DESC) AS rn
            FROM checkin_record cr
            JOIN checkin_session cs ON cs.session_id = cr.session_id
            WHERE cr.student_id = %s
        ) cr_latest ON cr_latest.activity_id = a.activity_id AND cr_latest.rn = 1
        WHERE a.class_id = %s
          AND (ar.reg_id IS NOT NULL OR cr_latest.session_id IS NOT NULL)
        ORDER BY a.start_time DESC, a.activity_id DESC
        LIMIT 10
        """,
        (student_id, student_id, class_id),
        tag="查询学生近 10 条第二课堂活动报名与考勤履约明细",
    )
    for r in rows:
        r["is_mandatory"] = bool(to_int(r.get("is_mandatory")))
        r["points_awarded"] = to_int(r.get("points_awarded"))
        r["reward_points"] = to_int(r.get("reward_points"))
    return rows


def _fetch_fee_payments(student_id: int) -> List[Dict[str, Any]]:
    return query_all(
        """
        SELECT
            fcb.batch_id, fcb.batch_title, fcb.term_name, fcb.amount_per_student,
            fcb.due_date, fcb.batch_status, fp.paid_amount, fp.pay_status,
            fp.pay_channel, fp.paid_at, fp.remark
        FROM fee_payment fp
        JOIN fee_collection_batch fcb ON fcb.batch_id = fp.batch_id
        WHERE fp.student_id = %s
        ORDER BY fcb.due_date DESC, fcb.batch_id DESC
        """,
        (student_id,),
        tag="查询学生个人阳光班费缴纳回执明细",
    )


def _fetch_notice_records(class_id: int, student_id: int) -> List[Dict[str, Any]]:
    rows = query_all(
        """
        SELECT
            n.notice_id, n.title, n.notice_level, n.category_tag,
            n.require_confirm, n.confirm_deadline, n.is_pinned, n.published_at,
            COALESCE(
                CONCAT(t.real_name, '（', t.title_name, '）'),
                CONCAT(cstu.real_name, '（', cm.position_name, '）'),
                '班委发布'
            ) AS publisher_display_name,
            CASE WHEN nr.student_id IS NOT NULL THEN 1 ELSE 0 END AS is_read,
            nr.read_time,
            nr.confirm_remark,
            CASE
                WHEN n.require_confirm = 1 AND nr.student_id IS NULL
                 AND n.confirm_deadline IS NOT NULL AND NOW() > n.confirm_deadline
                THEN 1 ELSE 0
            END AS is_overdue
        FROM notice n
        LEFT JOIN notice_read nr ON nr.notice_id = n.notice_id AND nr.student_id = %s
        LEFT JOIN teacher t ON t.teacher_id = n.publisher_teacher_id
        LEFT JOIN committee_member cm ON cm.committee_id = n.publisher_committee_id
        LEFT JOIN student cstu ON cstu.student_id = cm.student_id
        WHERE n.class_id = %s
        ORDER BY n.is_pinned DESC, n.published_at DESC, n.notice_id DESC
        """,
        (student_id, class_id),
        tag="查询班级分级通知与学生个人回执已读状态",
    )
    for r in rows:
        for flag in ("require_confirm", "is_pinned", "is_read", "is_overdue"):
            r[flag] = bool(to_int(r.get(flag)))
    return rows


def _fetch_leave_records(student_id: int, *, can_view_private: bool) -> List[Dict[str, Any]]:
    rows = query_all(
        """
        SELECT
            lr.leave_id, lr.leave_no, lr.leave_type, lr.activity_id,
            a.title AS activity_title, lr.start_time, lr.end_time,
            lr.destination, lr.emergency_contact, lr.reason, lr.proof_file_name,
            lr.approval_status, t.real_name AS reviewer_name,
            lr.review_comment, lr.reviewed_at, lr.report_back_time, lr.created_at
        FROM leave_request lr
        LEFT JOIN activity a ON a.activity_id = lr.activity_id
        LEFT JOIN teacher t ON t.teacher_id = lr.reviewer_teacher_id
        WHERE lr.student_id = %s
        ORDER BY lr.created_at DESC, lr.leave_id DESC
        """,
        (student_id,),
        tag="查询学生请假审批与关联免签活动记录",
    )
    if not can_view_private:
        for r in rows:
            r["emergency_contact"] = None
    return rows


def _fetch_award_candidacies(student_id: int) -> List[Dict[str, Any]]:
    rows = query_all(
        """
        WITH target_polls AS (
            SELECT DISTINCT ac0.poll_id
            FROM award_candidate ac0
            WHERE ac0.student_id = %s
        ),
        poll_ranked AS (
            SELECT
                ac.poll_id, ap.poll_title, ap.term_name, ap.poll_category, ap.poll_status,
                ap.award_quota, ac.candidate_id, ac.student_id, ac.milestone_count,
                ac.honor_tags, ac.achievement_statement, ac.qualify_status,
                ac.review_remark, ac.vote_count,
                RANK() OVER w_poll AS vote_rank,
                IF(ac.qualify_status = 'QUALIFIED' AND RANK() OVER w_poll <= ap.award_quota, 1, 0) AS is_within_quota
            FROM target_polls tp
            JOIN award_poll ap ON ap.poll_id = tp.poll_id
            JOIN award_candidate ac ON ac.poll_id = ap.poll_id
            JOIN student s ON s.student_id = ac.student_id
            WINDOW w_poll AS (
                PARTITION BY ac.poll_id
                ORDER BY ac.vote_count DESC, s.activity_points DESC, ac.milestone_count DESC
            )
        )
        SELECT
            poll_id, poll_title, term_name, poll_category, poll_status, award_quota,
            candidate_id, milestone_count, honor_tags, achievement_statement,
            qualify_status, review_remark, vote_count, vote_rank, is_within_quota
        FROM poll_ranked
        WHERE student_id = %s
        ORDER BY poll_id DESC, vote_rank ASC
        """,
        (student_id, student_id),
        tag="通过 CTE 精准裁剪参选评优期次后开窗获取学生评优参选与入围记录",
    )
    for r in rows:
        for col in ("milestone_count", "vote_count", "vote_rank", "award_quota"):
            r[col] = to_int(r.get(col))
        r["is_within_quota"] = bool(to_int(r.get("is_within_quota")))
    return rows


def _fetch_poll_participation(class_id: int, student_id: int) -> List[Dict[str, Any]]:
    """按评优项目聚合个人投票进度（严格匿名：仅统计票数，绝不关联返回所投候选人）。"""
    rows = query_all(
        """
        SELECT
            ap.poll_id, ap.poll_title, ap.term_name, ap.poll_category, ap.poll_status,
            ap.award_quota, ap.max_votes_per_student, ap.is_anonymous,
            ap.start_time, ap.end_time,
            COALESCE(uv.votes_cast, 0) AS votes_cast
        FROM award_poll ap
        LEFT JOIN (
            SELECT ac.poll_id, COUNT(*) AS votes_cast
            FROM award_vote av
            JOIN award_candidate ac ON ac.candidate_id = av.candidate_id
            WHERE av.voter_student_id = %s
            GROUP BY ac.poll_id
        ) uv ON uv.poll_id = ap.poll_id
        WHERE ap.class_id = %s
        ORDER BY ap.poll_id DESC
        """,
        (student_id, class_id),
        tag="匿名合规聚合各评优项目个人投票参与进度",
    )
    result: List[Dict[str, Any]] = []
    for r in rows:
        max_votes = to_int(r.get("max_votes_per_student"))
        votes_cast = to_int(r.get("votes_cast"))
        is_anon = bool(to_int(r.get("is_anonymous")))
        result.append(
            {
                "poll_id": int(r["poll_id"]),
                "poll_title": r["poll_title"],
                "term_name": r["term_name"],
                "poll_category": r["poll_category"],
                "poll_status": r["poll_status"],
                "award_quota": to_int(r.get("award_quota")),
                "max_votes_per_student": max_votes,
                "votes_cast": votes_cast,
                "remaining_votes": max(max_votes - votes_cast, 0),
                "participation_pct": round(min(100.0, votes_cast * 100.0 / max_votes), 1) if max_votes > 0 else 0.0,
                "is_completed": max_votes > 0 and votes_cast >= max_votes,
                "is_anonymous": is_anon,
                "start_time": r.get("start_time"),
                "end_time": r.get("end_time"),
                "privacy_note": "匿名评议保护：仅展示参与进度，不公开所投候选人" if is_anon else None,
            }
        )
    return result


def _fetch_mentor_consultations(
    student_id: int,
    *,
    viewer_role: str,
    viewer_teacher_id: Optional[int],
    teacher_role_type: str,
    is_self: bool,
    student_mentor_id: Optional[int],
) -> List[Dict[str, Any]]:
    """查询该生最近 6 条已完成导师指导纪要摘要，严格受 RBAC 与私密正文隔离保护。"""
    is_assigned_mentor = (
        viewer_role == "TEACHER"
        and viewer_teacher_id is not None
        and student_mentor_id is not None
        and int(viewer_teacher_id) == int(student_mentor_id)
    )
    is_counselor_or_head = (
        viewer_role == "TEACHER"
        and teacher_role_type in {"COUNSELOR", "HEAD_TEACHER"}
    )
    # 仅学生本人、对应导师或辅导员/班主任可见；班委看同学档案与非对应学业导师均不可见
    if not (is_self or is_assigned_mentor or is_counselor_or_head):
        return []

    rows = query_all(
        """
        SELECT
            mc.consultation_id,
            mc.consultation_no,
            mc.mentor_teacher_id,
            mc.topic_category,
            mc.topic_title,
            t.real_name AS mentor_name,
            mc.completed_at,
            mc.mentor_minutes,
            mc.follow_up_action,
            mc.student_rating
        FROM mentor_consultation mc
        JOIN teacher t ON t.teacher_id = mc.mentor_teacher_id
        WHERE mc.student_id = %s
          AND mc.consultation_status = 'COMPLETED'
        ORDER BY mc.completed_at DESC, mc.consultation_id DESC
        LIMIT 6
        """,
        (student_id,),
        tag="查询学生最近 6 条已完成学业导师指导纪要摘要",
    )

    result: List[Dict[str, Any]] = []
    for r in rows:
        row_mentor_id = to_int(r.get("mentor_teacher_id"), 0)
        can_view_minutes = is_self or (
            viewer_role == "TEACHER"
            and viewer_teacher_id is not None
            and row_mentor_id == int(viewer_teacher_id)
        )
        rating_raw = r.get("student_rating")
        result.append(
            {
                "consultation_id": to_int(r.get("consultation_id")),
                "consultation_no": str(r.get("consultation_no") or ""),
                "topic_category": str(r.get("topic_category") or ""),
                "topic_title": str(r.get("topic_title") or ""),
                "mentor_name": str(r.get("mentor_name") or ""),
                "completed_at": r.get("completed_at"),
                "mentor_minutes": r.get("mentor_minutes") if can_view_minutes else None,
                "follow_up_action": r.get("follow_up_action"),
                "student_rating": to_int(rating_raw) if rating_raw is not None else None,
            }
        )
    return result


@router.get("/students/{student_id}")
def get_student_chronicle_dossier(
    student_id: int = Path(..., ge=1, description="目标学生主键 ID"),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """获取学生个人第二课堂成长档案详情与 5 维雷达对比。"""
    viewer_role, raw_student = _authorize_student_access(
        student_id,
        current_user,
        committee_cross_class_detail="权限受限：班委仅可查阅本班同学的个人成长档案，不可跨年级访问其他班级档案",
    )
    viewer_student_id = current_user.get("student_id")
    is_self = viewer_student_id is not None and int(viewer_student_id) == int(student_id)
    class_id = int(raw_student["class_id"])

    can_view_contact = viewer_role in {"TEACHER", "COMMITTEE"} or is_self
    can_view_leave_private = viewer_role == "TEACHER" or is_self
    is_committee = bool(raw_student.get("committee_id") and to_int(raw_student.get("committee_is_active")) == 1)

    viewer_tid = int(current_user["teacher_id"]) if current_user.get("teacher_id") else None
    teacher_role_type = str(current_user.get("role_type") or "").upper()
    mtid = raw_student.get("mentor_teacher_id")

    profile: Dict[str, Any] = {
        "student_id": int(raw_student["student_id"]),
        "class_id": class_id,
        "class_code": raw_student.get("class_code"),
        "class_name": raw_student.get("class_name"),
        "grade_year": int(raw_student["grade_year"]) if raw_student.get("grade_year") is not None else None,
        "student_no": str(raw_student["student_no"]),
        "real_name": str(raw_student["real_name"]),
        "gender": raw_student.get("gender"),
        "phone": raw_student.get("phone") if can_view_contact else mask_phone(raw_student.get("phone")),
        "email": raw_student.get("email"),
        "dorm_room": raw_student.get("dorm_room"),
        "political_status": raw_student.get("political_status"),
        "activity_points": to_int(raw_student.get("activity_points")),
        "avatar_color": raw_student.get("avatar_color") or "#1E40AF",
        "mentor_teacher_id": int(mtid) if mtid is not None else None,
        "mentor_name": raw_student.get("mentor_name"),
        "mentor_title": raw_student.get("mentor_title"),
        "mentor_remark": raw_student.get("mentor_remark"),
        "is_my_mentee": bool(viewer_tid is not None and mtid is not None and int(mtid) == viewer_tid),
        "is_committee": is_committee,
        "position_name": raw_student.get("position_name") if is_committee else None,
        "duty_desc": raw_student.get("duty_desc") if is_committee else None,
        "term_name": raw_student.get("term_name") if is_committee else None,
    }

    engagement_snapshot, radar_comparison, adjacent_students = _compute_engagement_radar_and_adjacent(
        class_id=class_id,
        student_id=student_id,
        fallback_points=profile["activity_points"],
    )
    if viewer_role == "STUDENT":
        adjacent_students = dict(_EMPTY_ADJACENT)

    award_candidacies = _fetch_award_candidacies(student_id=student_id)
    if viewer_role != "TEACHER":
        award_candidacies = [
            {
                **cand,
                "vote_count": None,
                "vote_rank": None,
                "is_within_quota": (
                    bool(cand.get("is_within_quota"))
                    if str(cand.get("poll_status") or "").upper() == "ENDED"
                    else False
                ),
            }
            for cand in award_candidacies
        ]

    mentor_consultations = _fetch_mentor_consultations(
        student_id=student_id,
        viewer_role=viewer_role,
        viewer_teacher_id=viewer_tid,
        teacher_role_type=teacher_role_type,
        is_self=is_self,
        student_mentor_id=int(mtid) if mtid is not None else None,
    )

    hide_poll_progress = viewer_role == "COMMITTEE" and not is_self
    return {
        "can_view_private": can_view_leave_private,
        "profile": profile,
        "engagement_snapshot": engagement_snapshot,
        "radar_comparison": radar_comparison,
        "activity_records": _fetch_activity_records(class_id=class_id, student_id=student_id),
        "fee_payments": _fetch_fee_payments(student_id=student_id),
        "notice_records": _fetch_notice_records(class_id=class_id, student_id=student_id),
        "leave_records": _fetch_leave_records(student_id=student_id, can_view_private=True) if can_view_leave_private else [],
        "mentor_consultations": mentor_consultations,
        "award_candidacies": award_candidacies,
        "poll_participation": [] if hide_poll_progress else _fetch_poll_participation(class_id=class_id, student_id=student_id),
        "adjacent_students": adjacent_students,
    }


def _parse_metrics_json(raw: Any) -> Dict[str, Any]:
    loaded = parse_json_maybe(raw, fallback_raw=False, default={})
    parsed = dict(loaded) if isinstance(loaded, dict) else {}
    for k in _METRIC_BOOL_KEYS:
        if k in parsed and parsed[k] is not None:
            parsed[k] = bool(parsed[k])
    return parsed


def _format_month_label(month_key: str) -> str:
    parts = str(month_key).split("-")
    if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
        return f"{parts[0]}年{parts[1]}月"
    return str(month_key)


def _fetch_chronicle_class_info(class_id: int) -> Dict[str, Any]:
    cid = int(class_id)
    cached = read_cache.get("chronicle_class_info", cid)
    if cached is not None:
        return cached

    row = query_one(
        """
        SELECT
            class_id, class_code, class_name, grade_year, major_name,
            department_name, student_count, advisor_summary, created_at
        FROM class_info
        WHERE class_id = %s
        """,
        (cid,),
        tag="查询班级数字年鉴基础概况 (class_info)",
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到目标班级信息 (class_id={class_id})",
        )
    row["class_id"] = int(row["class_id"])
    row["grade_year"] = int(row["grade_year"])
    row["student_count"] = int(row["student_count"])
    read_cache.set(
        "chronicle_class_info",
        cid,
        row,
        ttl=_CHRONICLE_CLASS_INFO_CACHE_TTL,
        class_id=cid,
    )
    return row


def _fetch_chronicle_timeline_events(
    class_id: int,
    order_dir: str,
    *,
    include_finance: bool = True,
    include_vote_stats: bool = True,
) -> List[Dict[str, Any]]:
    direction = "ASC" if order_dir == "ASC" else "DESC"

    if include_vote_stats:
        poll_agg_sql = """
            LEFT JOIN (
                SELECT
                    ac.poll_id,
                    COUNT(DISTINCT ac.candidate_id) AS candidate_count,
                    COUNT(av.vote_id) AS votes_cast,
                    COUNT(DISTINCT av.voter_student_id) AS voter_count
                FROM award_poll ap2
                STRAIGHT_JOIN award_candidate ac ON ac.poll_id = ap2.poll_id
                LEFT JOIN award_vote av ON av.candidate_id = ac.candidate_id
                WHERE ap2.class_id = %s
                GROUP BY ac.poll_id
            ) poll_agg ON poll_agg.poll_id = ap.poll_id
        """
        poll_vote_json = "'votes_cast', COALESCE(poll_agg.votes_cast, 0), 'voter_count', COALESCE(poll_agg.voter_count, 0),"
    else:
        poll_agg_sql = """
            LEFT JOIN (
                SELECT ac.poll_id, COUNT(*) AS candidate_count
                FROM award_poll ap2
                JOIN award_candidate ac ON ac.poll_id = ap2.poll_id
                WHERE ap2.class_id = %s
                GROUP BY ac.poll_id
            ) poll_agg ON poll_agg.poll_id = ap.poll_id
        """
        poll_vote_json = "'votes_cast', NULL, 'voter_count', NULL,"

    branches: List[str] = [
        """
        SELECT
            CONCAT('activity:', a.activity_id) AS event_key,
            'activity' AS source_table,
            a.activity_id AS source_id,
            'ACTIVITY' AS track,
            ac.category_code AS subtype,
            ac.category_name AS subtype_label,
            ac.badge_color AS badge_color,
            a.title AS title,
            COALESCE(NULLIF(TRIM(a.subtitle), ''), a.cover_tag, a.location) AS subtitle,
            COALESCE(asum.highlights, LEFT(a.description, 160)) AS excerpt,
            a.start_time AS event_time,
            DATE_FORMAT(a.start_time, '%%Y-%%m') AS month_key,
            CASE
                WHEN a.activity_status = 'ENDED' THEN 'ARCHIVED'
                WHEN acs.activity_id IS NOT NULL OR (NOW() >= a.start_time AND NOW() <= a.end_time) THEN 'ACTIVE'
                ELSE 'UPCOMING'
            END AS phase,
            a.activity_status AS status_code,
            pub_stu.real_name AS actor_name,
            pub_cm.position_name AS actor_role,
            pub_cm.student_id AS actor_student_id,
            CASE WHEN a.is_mandatory = 1 OR asum.summary_id IS NOT NULL OR a.activity_status = 'FULL' THEN 1 ELSE 0 END AS is_milestone,
            'activities' AS target_module,
            JSON_OBJECT(
                'location', a.location, 'cover_tag', a.cover_tag,
                'current_participants', a.current_participants, 'max_participants', a.max_participants,
                'actual_participants', asum.actual_participants, 'attendance_rate', asum.attendance_rate,
                'satisfaction_score', asum.satisfaction_score, 'actual_expense', COALESCE(asum.actual_expense, 0.00),
                'reward_points', a.reward_points,
                'is_mandatory', IF(a.is_mandatory = 1, TRUE, FALSE),
                'has_summary', IF(asum.summary_id IS NOT NULL, TRUE, FALSE),
                'end_time', DATE_FORMAT(a.end_time, '%%Y-%%m-%%d %%H:%%i:%%s')
            ) AS metrics_json
        FROM activity a
        JOIN activity_category ac ON ac.category_id = a.category_id
        JOIN committee_member pub_cm ON pub_cm.committee_id = a.publisher_id
        JOIN student pub_stu ON pub_stu.student_id = pub_cm.student_id
        LEFT JOIN activity_summary asum ON asum.activity_id = a.activity_id
        LEFT JOIN (
            SELECT DISTINCT cs.activity_id
            FROM checkin_session cs
            JOIN activity a2 ON a2.activity_id = cs.activity_id
            WHERE a2.class_id = %s AND cs.session_status = 'ACTIVE'
        ) acs ON acs.activity_id = a.activity_id
        WHERE a.class_id = %s AND a.activity_status <> 'CANCELLED'
        """,
        """
        SELECT
            CONCAT('announcement:', ca.announcement_id) AS event_key,
            'class_announcement' AS source_table,
            ca.announcement_id AS source_id,
            'ANNOUNCEMENT' AS track,
            ca.announcement_type AS subtype,
            CASE ca.announcement_type
                WHEN 'RULE' THEN '班级章程'
                WHEN 'HONOR' THEN '荣誉喜报'
                WHEN 'PUBLICITY' THEN '评优财务公示'
                WHEN 'SUMMARY_BULLETIN' THEN '学期简报'
                ELSE '班级公告'
            END AS subtype_label,
            CASE ca.announcement_type
                WHEN 'HONOR' THEN '#B6822A'
                WHEN 'RULE' THEN '#1E3A5F'
                WHEN 'PUBLICITY' THEN '#0F766E'
                WHEN 'SUMMARY_BULLETIN' THEN '#B41F3A'
                ELSE '#475569'
            END AS badge_color,
            ca.title AS title,
            CONCAT(
                CASE ca.announcement_type
                    WHEN 'RULE' THEN '班级章程'
                    WHEN 'HONOR' THEN '荣誉喜报'
                    WHEN 'PUBLICITY' THEN '评优财务公示'
                    WHEN 'SUMMARY_BULLETIN' THEN '学期简报'
                    ELSE '班级公告'
                END,
                ' · 浏览 ', ca.view_count, ' 次'
            ) AS subtitle,
            ca.summary_excerpt AS excerpt,
            ca.published_at AS event_time,
            DATE_FORMAT(ca.published_at, '%%Y-%%m') AS month_key,
            'ARCHIVED' AS phase,
            CASE WHEN ca.is_featured = 1 THEN 'FEATURED' ELSE 'PUBLISHED' END AS status_code,
            auth_stu.real_name AS actor_name,
            auth_cm.position_name AS actor_role,
            auth_cm.student_id AS actor_student_id,
            CASE WHEN ca.is_featured = 1 OR ca.announcement_type IN ('HONOR', 'RULE') THEN 1 ELSE 0 END AS is_milestone,
            'announcements' AS target_module,
            JSON_OBJECT(
                'announcement_type', ca.announcement_type,
                'is_featured', IF(ca.is_featured = 1, TRUE, FALSE),
                'view_count', ca.view_count
            ) AS metrics_json
        FROM class_announcement ca
        JOIN committee_member auth_cm ON auth_cm.committee_id = ca.author_committee_id
        JOIN student auth_stu ON auth_stu.student_id = auth_cm.student_id
        WHERE ca.class_id = %s
        """,
        f"""
        SELECT
            CONCAT('poll:', ap.poll_id) AS event_key,
            'award_poll' AS source_table,
            ap.poll_id AS source_id,
            'POLL' AS track,
            'AWARD_POLL' AS subtype,
            ap.poll_category AS subtype_label,
            CASE ap.poll_status WHEN 'ENDED' THEN '#B6822A' WHEN 'VOTING' THEN '#B41F3A' ELSE '#475569' END AS badge_color,
            ap.poll_title AS title,
            CONCAT(ap.term_name, ' · 差额推荐 ', ap.award_quota, ' 名 · 限投 ', ap.max_votes_per_student, ' 票') AS subtitle,
            LEFT(ap.description, 180) AS excerpt,
            CASE WHEN ap.poll_status = 'ENDED' THEN ap.end_time ELSE ap.start_time END AS event_time,
            DATE_FORMAT(CASE WHEN ap.poll_status = 'ENDED' THEN ap.end_time ELSE ap.start_time END, '%%Y-%%m') AS month_key,
            CASE ap.poll_status WHEN 'ENDED' THEN 'ARCHIVED' WHEN 'VOTING' THEN 'ACTIVE' ELSE 'UPCOMING' END AS phase,
            ap.poll_status AS status_code,
            poll_stu.real_name AS actor_name,
            poll_cm.position_name AS actor_role,
            poll_cm.student_id AS actor_student_id,
            1 AS is_milestone,
            'voting' AS target_module,
            JSON_OBJECT(
                'term_name', ap.term_name, 'poll_category', ap.poll_category,
                'award_quota', ap.award_quota, 'max_votes_per_student', ap.max_votes_per_student,
                'is_anonymous', IF(ap.is_anonymous = 1, TRUE, FALSE),
                'candidate_count', COALESCE(poll_agg.candidate_count, 0),
                {poll_vote_json}
                'supervisor_name', sup_t.real_name,
                'start_time', DATE_FORMAT(ap.start_time, '%%Y-%%m-%%d %%H:%%i:%%s'),
                'end_time', DATE_FORMAT(ap.end_time, '%%Y-%%m-%%d %%H:%%i:%%s')
            ) AS metrics_json
        FROM award_poll ap
        JOIN committee_member poll_cm ON poll_cm.committee_id = ap.creator_id
        JOIN student poll_stu ON poll_stu.student_id = poll_cm.student_id
        LEFT JOIN teacher sup_t ON sup_t.teacher_id = ap.supervisor_teacher_id
        {poll_agg_sql}
        WHERE ap.class_id = %s
        """,
    ]
    params: List[Any] = [class_id, class_id, class_id, class_id, class_id]

    if include_finance:
        branches.extend(
            [
                """
                SELECT
                    CASE ft.ref_type
                        WHEN 'OPENING' THEN CONCAT('finance:opening:', ft.trans_id)
                        ELSE CONCAT('finance:expense:', ft.trans_id)
                    END AS event_key,
                    'fund_transaction' AS source_table,
                    ft.trans_id AS source_id,
                    'FINANCE' AS track,
                    CASE ft.ref_type
                        WHEN 'OPENING' THEN 'OPENING'
                        ELSE 'EXPENSE_CLAIM'
                    END AS subtype,
                    CASE ft.ref_type
                        WHEN 'OPENING' THEN '期初结转'
                        ELSE '报销核销'
                    END AS subtype_label,
                    CASE ft.ref_type
                        WHEN 'OPENING' THEN '#0F766E'
                        ELSE '#B41F3A'
                    END AS badge_color,
                    CASE ft.ref_type
                        WHEN 'OPENING' THEN CONCAT('阳光班费专户期初结转入账 ¥', FORMAT(ft.amount, 2))
                        ELSE COALESCE(ec.claim_title, ft.summary)
                    END AS title,
                    CASE ft.ref_type
                        WHEN 'OPENING' THEN CONCAT(ft.trans_no, ' · ', ft.counterparty)
                        ELSE CONCAT(
                            '支出 ¥', FORMAT(ft.amount, 2),
                            ' · 结余 ¥', FORMAT(ft.balance_after, 2),
                            ' · ', COALESCE(fb.budget_category, '专项支出')
                        )
                    END AS subtitle,
                    ft.summary AS excerpt,
                    ft.trans_time AS event_time,
                    DATE_FORMAT(ft.trans_time, '%%Y-%%m') AS month_key,
                    'ARCHIVED' AS phase,
                    CASE ft.ref_type
                        WHEN 'OPENING' THEN 'INCOME'
                        ELSE 'EXPENSE'
                    END AS status_code,
                    CASE ft.ref_type
                        WHEN 'OPENING' THEN mgr_stu.real_name
                        ELSE COALESCE(app_stu.real_name, ft.counterparty)
                    END AS actor_name,
                    CASE ft.ref_type
                        WHEN 'OPENING' THEN mgr_cm.position_name
                        ELSE COALESCE(app_cm.position_name, '报销经办人')
                    END AS actor_role,
                    CASE ft.ref_type
                        WHEN 'OPENING' THEN mgr_cm.student_id
                        ELSE ec.applicant_id
                    END AS actor_student_id,
                    CASE
                        WHEN ft.ref_type = 'OPENING' OR ft.amount >= 400.00 THEN 1
                        ELSE 0
                    END AS is_milestone,
                    'finance' AS target_module,
                    CASE ft.ref_type
                        WHEN 'OPENING' THEN JSON_OBJECT(
                            'trans_no', ft.trans_no, 'trans_type', ft.trans_type,
                            'amount', ft.amount, 'balance_after', ft.balance_after,
                            'counterparty', ft.counterparty
                        )
                        ELSE JSON_OBJECT(
                            'trans_no', ft.trans_no, 'trans_type', ft.trans_type,
                            'claim_id', ec.claim_id, 'claim_no', ec.claim_no,
                            'budget_title', fb.budget_title, 'budget_category', fb.budget_category,
                            'vendor_name', ft.counterparty, 'auditor_name', aud_t.real_name,
                            'amount', ft.amount, 'balance_after', ft.balance_after
                        )
                    END AS metrics_json
                FROM fund_transaction ft
                JOIN class_fund_account cfa ON cfa.account_id = ft.account_id
                LEFT JOIN committee_member mgr_cm
                    ON ft.ref_type = 'OPENING' AND mgr_cm.committee_id = cfa.manager_id
                LEFT JOIN student mgr_stu ON mgr_stu.student_id = mgr_cm.student_id
                LEFT JOIN expense_claim ec
                    ON ft.ref_type = 'EXPENSE_CLAIM' AND ec.claim_id = ft.ref_id
                LEFT JOIN fund_budget fb ON fb.budget_id = ec.budget_id
                LEFT JOIN student app_stu ON app_stu.student_id = ec.applicant_id
                LEFT JOIN committee_member app_cm
                    ON app_cm.student_id = app_stu.student_id AND app_cm.is_active = 1
                LEFT JOIN teacher aud_t ON aud_t.teacher_id = ec.auditor_teacher_id
                WHERE cfa.class_id = %s
                  AND ft.ref_type IN ('OPENING', 'EXPENSE_CLAIM')
                """,
                """
                SELECT
                    CONCAT('finance:fee_batch:', fcb.batch_id) AS event_key,
                    'fee_collection_batch' AS source_table,
                    fcb.batch_id AS source_id,
                    'FINANCE' AS track,
                    'FEE_BATCH' AS subtype,
                    '班费收缴批次' AS subtype_label,
                    '#0F766E' AS badge_color,
                    fcb.batch_title AS title,
                    CONCAT(
                        '已缴 ', fcb.paid_count, '/', fcb.total_target_count,
                        ' 人 · 累计实收 ¥', FORMAT(COALESCE(fp_sum.collected_amount, 0.00), 2)
                    ) AS subtitle,
                    CONCAT(
                        fcb.term_name, ' · 人均 ¥', FORMAT(fcb.amount_per_student, 2),
                        ' · 截止 ', DATE_FORMAT(fcb.due_date, '%%Y-%%m-%%d'),
                        ' · 直入', cfa.account_name
                    ) AS excerpt,
                    fcb.created_at AS event_time,
                    DATE_FORMAT(fcb.created_at, '%%Y-%%m') AS month_key,
                    CASE WHEN fcb.batch_status = 'CLOSED' THEN 'ARCHIVED' ELSE 'ACTIVE' END AS phase,
                    fcb.batch_status AS status_code,
                    bat_stu.real_name AS actor_name,
                    bat_cm.position_name AS actor_role,
                    bat_cm.student_id AS actor_student_id,
                    1 AS is_milestone,
                    'finance' AS target_module,
                    JSON_OBJECT(
                        'batch_id', fcb.batch_id, 'term_name', fcb.term_name,
                        'amount_per_student', fcb.amount_per_student,
                        'total_target_count', fcb.total_target_count,
                        'paid_count', fcb.paid_count,
                        'unpaid_count', GREATEST(fcb.total_target_count - fcb.paid_count, 0),
                        'collection_rate_pct', ROUND(fcb.paid_count * 100.0 / fcb.total_target_count, 1),
                        'collected_amount', COALESCE(fp_sum.collected_amount, 0.00),
                        'due_date', DATE_FORMAT(fcb.due_date, '%%Y-%%m-%%d'),
                        'latest_paid_at', DATE_FORMAT(fp_sum.latest_paid_at, '%%Y-%%m-%%d %%H:%%i:%%s')
                    ) AS metrics_json
                FROM fee_collection_batch fcb
                JOIN class_fund_account cfa ON cfa.account_id = fcb.account_id
                JOIN committee_member bat_cm ON bat_cm.committee_id = fcb.creator_id
                JOIN student bat_stu ON bat_stu.student_id = bat_cm.student_id
                LEFT JOIN (
                    SELECT
                        fp.batch_id,
                        SUM(fp.paid_amount) AS collected_amount,
                        MAX(fp.paid_at) AS latest_paid_at
                    FROM fee_payment fp
                    JOIN fee_collection_batch fcb2 ON fcb2.batch_id = fp.batch_id
                    JOIN class_fund_account cfa2 ON cfa2.account_id = fcb2.account_id
                    WHERE cfa2.class_id = %s AND fp.pay_status = 'PAID'
                    GROUP BY fp.batch_id
                ) fp_sum ON fp_sum.batch_id = fcb.batch_id
                WHERE cfa.class_id = %s
                """,
            ]
        )
        params.extend([class_id, class_id, class_id])

    union_body = "\nUNION ALL\n".join(branches)
    # 省略 MySQL 外层带 TEXT/JSON 列的 filesort，由 Python 在 ~0.05ms 内对百行级结果精准排序
    rows = query_all(
        union_body,
        tuple(params),
        tag="多源 UNION ALL 显式列投影实时聚合班级数字年鉴学期大事记时间轴",
    )

    events = [
        {
            "event_key": str(r["event_key"]),
            "source_table": str(r["source_table"]),
            "source_id": int(r["source_id"]),
            "track": str(r["track"]),
            "subtype": str(r["subtype"]),
            "subtype_label": str(r["subtype_label"]),
            "badge_color": str(r["badge_color"]),
            "title": str(r["title"]),
            "subtitle": str(r.get("subtitle") or ""),
            "excerpt": str(r.get("excerpt") or ""),
            "event_time": r["event_time"],
            "month_key": str(r["month_key"]),
            "phase": str(r["phase"]),
            "status_code": str(r["status_code"]),
            "actor_name": str(r.get("actor_name") or ""),
            "actor_role": str(r.get("actor_role") or ""),
            "actor_student_id": int(r["actor_student_id"]) if r.get("actor_student_id") is not None else None,
            "is_milestone": bool(to_int(r.get("is_milestone"))),
            "target_module": str(r["target_module"]),
            "metrics": _parse_metrics_json(r.get("metrics_json")),
        }
        for r in rows
    ]
    events.sort(
        key=lambda e: (str(e.get("event_time") or ""), e["event_key"]),
        reverse=(direction != "ASC"),
    )
    return events


def _fetch_chronicle_milestone_kpis(
    class_id: int,
    all_events: List[Dict[str, Any]],
    *,
    include_finance: bool = True,
    include_votes: bool = True,
) -> Dict[str, Any]:
    vote_cte = (
        """
        SELECT COUNT(*) AS total_votes_cast
        FROM award_poll ap
        STRAIGHT_JOIN award_candidate ac ON ac.poll_id = ap.poll_id
        STRAIGHT_JOIN award_vote av ON av.candidate_id = ac.candidate_id
        WHERE ap.class_id = %s
        """
        if include_votes
        else "SELECT NULL AS total_votes_cast"
    )
    fund_cte = (
        """
        SELECT current_balance, total_income, total_expense
        FROM class_fund_account
        WHERE class_id = %s
        LIMIT 1
        """
        if include_finance
        else "SELECT NULL AS current_balance, NULL AS total_income, NULL AS total_expense"
    )

    params: List[Any] = [class_id, class_id, class_id, class_id, class_id]
    if include_votes:
        params.append(class_id)
    if include_finance:
        params.append(class_id)
    params.extend([class_id, class_id])

    row = query_one(
        f"""
        WITH active_cs AS (
            SELECT DISTINCT cs.activity_id
            FROM checkin_session cs
            JOIN activity a2 ON a2.activity_id = cs.activity_id
            WHERE a2.class_id = %s AND cs.session_status = 'ACTIVE'
        ),
        act_agg AS (
            SELECT
                COALESCE(SUM(CASE WHEN a.activity_status = 'ENDED' THEN 1 ELSE 0 END), 0) AS archived_activity_count,
                COALESCE(SUM(CASE
                    WHEN a.activity_status IN ('OPEN', 'FULL')
                     AND (acs.activity_id IS NOT NULL OR (NOW() >= a.start_time AND NOW() <= a.end_time))
                    THEN 1 ELSE 0 END), 0) AS active_activity_count,
                COALESCE(SUM(CASE
                    WHEN a.activity_status IN ('OPEN', 'FULL')
                     AND NOT (acs.activity_id IS NOT NULL OR (NOW() >= a.start_time AND NOW() <= a.end_time))
                    THEN 1 ELSE 0 END), 0) AS upcoming_activity_count,
                COALESCE(SUM(CASE WHEN a.activity_status <> 'CANCELLED' THEN a.current_participants ELSE 0 END), 0) AS total_activity_person_times,
                ROUND(AVG(asum.attendance_rate), 2) AS avg_attendance_rate,
                ROUND(AVG(asum.satisfaction_score), 2) AS avg_satisfaction_score
            FROM activity a
            LEFT JOIN active_cs acs ON acs.activity_id = a.activity_id
            LEFT JOIN activity_summary asum ON asum.activity_id = a.activity_id
            WHERE a.class_id = %s
        ),
        stu_agg AS (
            SELECT
                COALESCE(SUM(activity_points), 0) AS total_points_awarded,
                COALESCE(SUM(CASE WHEN account_status = 'ACTIVE' THEN 1 ELSE 0 END), 0) AS active_student_cnt
            FROM student
            WHERE class_id = %s
        ),
        ann_agg AS (
            SELECT
                COUNT(*) AS announcement_count,
                COALESCE(SUM(CASE WHEN announcement_type = 'HONOR' THEN 1 ELSE 0 END), 0) AS honor_bulletin_count
            FROM class_announcement
            WHERE class_id = %s
        ),
        poll_agg AS (
            SELECT COUNT(*) AS poll_count FROM award_poll WHERE class_id = %s
        ),
        vote_agg AS ({vote_cte}),
        fund_agg AS ({fund_cte}),
        notice_agg AS (
            SELECT COUNT(*) AS mandatory_notice_cnt
            FROM notice
            WHERE class_id = %s AND require_confirm = 1
        ),
        read_agg AS (
            SELECT COUNT(*) AS mandatory_read_cnt
            FROM notice_read nr
            JOIN notice n ON n.notice_id = nr.notice_id
            JOIN student s ON s.student_id = nr.student_id
            WHERE n.class_id = %s AND n.require_confirm = 1 AND s.account_status = 'ACTIVE'
        )
        SELECT
            act_agg.archived_activity_count,
            act_agg.active_activity_count,
            act_agg.upcoming_activity_count,
            act_agg.total_activity_person_times,
            act_agg.avg_attendance_rate,
            act_agg.avg_satisfaction_score,
            stu_agg.total_points_awarded,
            stu_agg.active_student_cnt,
            ann_agg.announcement_count,
            ann_agg.honor_bulletin_count,
            poll_agg.poll_count,
            vote_agg.total_votes_cast,
            fund_agg.current_balance AS fund_current_balance,
            fund_agg.total_income AS fund_total_income,
            fund_agg.total_expense AS fund_total_expense,
            notice_agg.mandatory_notice_cnt,
            read_agg.mandatory_read_cnt
        FROM act_agg
        CROSS JOIN stu_agg
        CROSS JOIN ann_agg
        CROSS JOIN poll_agg
        CROSS JOIN vote_agg
        CROSS JOIN notice_agg
        CROSS JOIN read_agg
        LEFT JOIN fund_agg ON 1 = 1
        """,
        tuple(params),
        tag="合并 CTE 单次扫描汇总班级数字年鉴核心里程碑 KPI",
    ) or {}

    expected_reads = to_int(row.get("mandatory_notice_cnt")) * to_int(row.get("active_student_cnt"))
    notice_confirm_rate_pct = (
        round(min(100.0, to_int(row.get("mandatory_read_cnt")) * 100.0 / expected_reads), 2)
        if expected_reads > 0
        else 100.0
    )
    event_times = [str(e["event_time"]) for e in all_events if e.get("event_time")]

    return {
        "total_events": len(all_events),
        "archived_activity_count": to_int(row.get("archived_activity_count")),
        "upcoming_activity_count": to_int(row.get("upcoming_activity_count")),
        "active_activity_count": to_int(row.get("active_activity_count")),
        "total_activity_person_times": to_int(row.get("total_activity_person_times")),
        "avg_attendance_rate": to_float(row.get("avg_attendance_rate"), ndigits=2),
        "avg_satisfaction_score": to_float(row.get("avg_satisfaction_score"), ndigits=2),
        "total_points_awarded": to_int(row.get("total_points_awarded")),
        "announcement_count": to_int(row.get("announcement_count")),
        "honor_bulletin_count": to_int(row.get("honor_bulletin_count")),
        "poll_count": to_int(row.get("poll_count")),
        "total_votes_cast": to_int(row.get("total_votes_cast")) if include_votes else None,
        "fund_current_balance": to_float(row.get("fund_current_balance"), ndigits=2) if include_finance else None,
        "fund_total_income": to_float(row.get("fund_total_income"), ndigits=2) if include_finance else None,
        "fund_total_expense": to_float(row.get("fund_total_expense"), ndigits=2) if include_finance else None,
        "notice_confirm_rate_pct": notice_confirm_rate_pct,
        "span_start": min(event_times) if event_times else None,
        "span_end": max(event_times) if event_times else None,
    }


def _build_monthly_pulse(
    class_id: int,
    all_events: List[Dict[str, Any]],
    *,
    mask_finance: bool = False,
) -> List[Dict[str, Any]]:
    finance_rows = (
        []
        if mask_finance
        else query_all(
            """
            WITH monthly AS (
                SELECT
                    ft.trans_ym AS month_key,
                    ROUND(COALESCE(SUM(CASE WHEN ft.trans_type = 'INCOME' THEN ft.amount ELSE 0.00 END), 0.00), 2) AS income_amount,
                    ROUND(COALESCE(SUM(CASE WHEN ft.trans_type = 'EXPENSE' THEN ft.amount ELSE 0.00 END), 0.00), 2) AS expense_amount
                FROM class_fund_account cfa
                JOIN fund_transaction ft ON ft.account_id = cfa.account_id
                WHERE cfa.class_id = %s
                GROUP BY ft.trans_ym
            )
            SELECT
                month_key,
                income_amount,
                expense_amount,
                ROUND(
                    SUM(income_amount - expense_amount) OVER (
                        ORDER BY month_key ASC
                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                    ),
                    2
                ) AS closing_balance
            FROM monthly
            ORDER BY month_key ASC
            """,
            (class_id,),
            tag="利用 STORED 生成列 trans_ym 覆盖索引与窗口函数按月聚合阳光班费收支与月末结余脉冲曲线",
        )
    )
    finance_by_month: Dict[str, Tuple[float, float, float]] = {
        str(r["month_key"]): (
            to_float(r.get("income_amount"), ndigits=2),
            to_float(r.get("expense_amount"), ndigits=2),
            to_float(r.get("closing_balance"), ndigits=2),
        )
        for r in finance_rows
    }

    counts_by_month: Dict[str, Dict[str, int]] = {}
    for ev in all_events:
        mk = str(ev.get("month_key") or "")
        if not mk:
            continue
        bucket = counts_by_month.setdefault(mk, {"ACTIVITY": 0, "ANNOUNCEMENT": 0, "POLL": 0, "FINANCE": 0})
        trk = str(ev.get("track") or "")
        if trk in bucket:
            bucket[trk] += 1

    last_balance = 0.0
    pulse: List[Dict[str, Any]] = []
    for mk in sorted(set(counts_by_month) | set(finance_by_month)):
        cnt = counts_by_month.get(mk, {"ACTIVITY": 0, "ANNOUNCEMENT": 0, "POLL": 0, "FINANCE": 0})
        base = {
            "month_key": mk,
            "label": _format_month_label(mk),
            "activity_count": cnt["ACTIVITY"],
            "announcement_count": cnt["ANNOUNCEMENT"],
            "poll_count": cnt["POLL"],
        }
        if mask_finance:
            pulse.append(
                {
                    **base,
                    "finance_events": 0,
                    "total_events": cnt["ACTIVITY"] + cnt["ANNOUNCEMENT"] + cnt["POLL"],
                    "income_amount": None,
                    "expense_amount": None,
                    "closing_balance": None,
                }
            )
        else:
            fin_entry = finance_by_month.get(mk)
            if fin_entry is not None:
                inc, exp, last_balance = fin_entry
            else:
                inc, exp = 0.0, 0.0
            fin_c = cnt["FINANCE"]
            pulse.append(
                {
                    **base,
                    "finance_events": fin_c,
                    "total_events": cnt["ACTIVITY"] + cnt["ANNOUNCEMENT"] + cnt["POLL"] + fin_c,
                    "income_amount": inc,
                    "expense_amount": exp,
                    "closing_balance": last_balance,
                }
            )
    return pulse


def _fetch_honor_hall(class_id: int, *, include_ongoing_and_votes: bool = True) -> Dict[str, Any]:
    featured_honors = query_all(
        """
        SELECT
            ca.announcement_id, ca.announcement_type, ca.title, ca.summary_excerpt,
            ca.content, ca.is_featured, ca.view_count, ca.published_at,
            s.real_name AS author_name, cm.position_name AS author_position,
            cm.student_id AS author_student_id
        FROM class_announcement ca
        JOIN committee_member cm ON cm.committee_id = ca.author_committee_id
        JOIN student s ON s.student_id = cm.student_id
        WHERE ca.class_id = %s AND ca.announcement_type = 'HONOR'
        ORDER BY ca.is_featured DESC, ca.published_at DESC, ca.announcement_id DESC
        """,
        (class_id,),
        tag="查询班级荣誉喜报专栏 (class_announcement WHERE announcement_type = 'HONOR')",
    )
    for h in featured_honors:
        h["announcement_id"] = int(h["announcement_id"])
        h["author_student_id"] = int(h["author_student_id"])
        h["is_featured"] = bool(to_int(h.get("is_featured")))
        h["view_count"] = to_int(h.get("view_count"))

    status_filter = "" if include_ongoing_and_votes else "AND ap.poll_status = 'ENDED'"
    award_winners = query_all(
        f"""
        WITH class_poll_leaderboard AS (
            SELECT
                ap.poll_id, ap.poll_title, ap.term_name, ap.poll_category, ap.poll_status,
                ap.award_quota, ac.candidate_id, ac.student_id, s.student_no, s.real_name,
                s.avatar_color, s.mentor_teacher_id, s.mentor_remark, s.political_status,
                s.activity_points, ac.milestone_count, ac.honor_tags, ac.achievement_statement,
                ac.qualify_status, ac.vote_count,
                RANK() OVER w_poll AS vote_rank,
                IF(ac.qualify_status = 'QUALIFIED' AND RANK() OVER w_poll <= ap.award_quota, 1, 0) AS is_within_quota
            FROM award_poll ap
            JOIN award_candidate ac ON ac.poll_id = ap.poll_id
            JOIN student s ON s.student_id = ac.student_id
            WHERE ap.class_id = %s {status_filter}
            WINDOW w_poll AS (
                PARTITION BY ac.poll_id
                ORDER BY ac.vote_count DESC, s.activity_points DESC, ac.milestone_count DESC
            )
        )
        SELECT
            cpl.poll_id, cpl.poll_title, cpl.term_name, cpl.poll_category, cpl.poll_status,
            cpl.award_quota, cpl.candidate_id, cpl.student_id, cpl.student_no, cpl.real_name,
            cpl.avatar_color, cpl.mentor_teacher_id, cpl.mentor_remark,
            mt.real_name AS mentor_name, mt.title_name AS mentor_title,
            COALESCE(cm.position_name, '班级成员') AS position_name,
            cpl.political_status, cpl.activity_points, cpl.milestone_count,
            cpl.honor_tags, cpl.achievement_statement, cpl.qualify_status,
            cpl.vote_count, cpl.vote_rank, cpl.is_within_quota
        FROM class_poll_leaderboard cpl
        LEFT JOIN teacher mt ON mt.teacher_id = cpl.mentor_teacher_id
        LEFT JOIN committee_member cm ON cm.student_id = cpl.student_id AND cm.is_active = 1
        WHERE cpl.is_within_quota = 1
        ORDER BY cpl.poll_id ASC, cpl.vote_rank ASC, cpl.candidate_id ASC
        """,
        (class_id,),
        tag="通过 CTE 班内过滤与窗口函数获取评优荣誉殿堂当选与领跑名单",
    )
    for w in award_winners:
        for col in ("poll_id", "award_quota", "candidate_id", "student_id", "activity_points", "milestone_count"):
            w[col] = to_int(w.get(col))
        w["vote_count"] = to_int(w.get("vote_count")) if include_ongoing_and_votes else None
        w["vote_rank"] = to_int(w.get("vote_rank")) if include_ongoing_and_votes else None
        w["is_within_quota"] = bool(to_int(w.get("is_within_quota")))
        w["avatar_color"] = w.get("avatar_color") or "#1E40AF"

    return {"featured_honors": featured_honors, "award_winners": award_winners}


def _fetch_governance_roster(class_id: int, *, can_view_contact: bool) -> Dict[str, Any]:
    teachers = query_all(
        """
        SELECT
            t.teacher_id, t.class_id, t.teacher_no, t.real_name, t.role_type,
            t.title_name, t.phone, t.email, t.office_room, t.research_area,
            COALESCE(ms.mentee_count, 0) AS mentee_count
        FROM teacher t
        LEFT JOIN (
            SELECT mentor_teacher_id, COUNT(*) AS mentee_count
            FROM student
            WHERE class_id = %s AND mentor_teacher_id IS NOT NULL
            GROUP BY mentor_teacher_id
        ) ms ON ms.mentor_teacher_id = t.teacher_id
        WHERE t.class_id = %s
           OR t.role_type = 'COUNSELOR'
           OR t.teacher_id = 2
           OR ms.mentee_count IS NOT NULL
        ORDER BY
            CASE t.role_type
                WHEN 'COUNSELOR' THEN 1
                WHEN 'HEAD_TEACHER' THEN 2
                WHEN 'ACADEMIC_ADVISOR' THEN 3
                ELSE 4
            END,
            t.teacher_id ASC
        """,
        (class_id, class_id),
        tag="查询本年级辅导员、班主任与学业导师团队名录（单次聚合 mentee_count）",
    )
    for t in teachers:
        t["teacher_id"] = int(t["teacher_id"])
        t["class_id"] = int(t["class_id"])
        t["mentee_count"] = to_int(t.get("mentee_count"))
        t["role_label"] = _TEACHER_ROLE_LABELS.get(str(t.get("role_type") or ""), "指导教师")
        if not can_view_contact:
            t["phone"] = mask_phone(t.get("phone"))

    committee = query_all(
        """
        SELECT
            cm.committee_id, cm.student_id, s.student_no, s.real_name, s.avatar_color,
            s.dorm_room, s.political_status, s.activity_points,
            s.mentor_teacher_id, s.mentor_remark,
            mt.real_name AS mentor_name, mt.title_name AS mentor_title,
            cm.position_name, cm.perm_scope, cm.term_name, cm.appointed_date,
            cm.duty_desc, cm.is_active
        FROM committee_member cm
        JOIN student s ON s.student_id = cm.student_id
        LEFT JOIN teacher mt ON mt.teacher_id = s.mentor_teacher_id
        WHERE s.class_id = %s AND cm.is_active = 1
        ORDER BY
            CASE cm.perm_scope
                WHEN 'ALL' THEN 1
                WHEN 'FINANCE' THEN 2
                WHEN 'ACADEMIC' THEN 3
                WHEN 'ACTIVITY' THEN 4
                WHEN 'PUBLICITY' THEN 5
                ELSE 6
            END,
            cm.committee_id ASC
        """,
        (class_id,),
        tag="查询在任班委分工与治理名录（仅安全公开列）",
    )
    for c in committee:
        c["committee_id"] = int(c["committee_id"])
        c["student_id"] = int(c["student_id"])
        c["activity_points"] = to_int(c.get("activity_points"))
        c["is_active"] = bool(to_int(c.get("is_active")))
        c["avatar_color"] = c.get("avatar_color") or "#1E40AF"

    return {"teachers": teachers, "committee": committee}


def _apply_teacher_mentee_flags(
    directory: List[Dict[str, Any]],
    viewer_teacher_id: Optional[int],
) -> None:
    """根据当前登录教师 ID 实时刷新 student_directory 中的 is_my_mentee 标记，避免跨教师共享缓存串台。"""
    tid = int(viewer_teacher_id) if viewer_teacher_id is not None else None
    for item in directory:
        mtid = item.get("mentor_teacher_id")
        item["is_my_mentee"] = bool(tid is not None and mtid is not None and int(mtid) == tid)


def _fetch_student_directory(
    class_id: int,
    *,
    viewer_teacher_id: Optional[int] = None,
    only_student_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    # 普通学生视角：使用单次综合 CTE 跳过全班 60 人存储过程扫描，绝不读取或复用管理端全班缓存
    if only_student_id is not None:
        self_row = fetch_student_self_engagement_row(
            class_id=class_id,
            student_id=int(only_student_id),
            include_directory_meta=True,
        )
        if not self_row:
            return []
        total_b = to_int(self_row.get("total_batches"))
        paid_b = to_int(self_row.get("paid_batches"))
        mtid_raw = self_row.get("mentor_teacher_id")
        mtid = int(mtid_raw) if mtid_raw is not None else None
        return [
            {
                "student_id": int(self_row["student_id"]),
                "student_no": str(self_row["student_no"]),
                "real_name": str(self_row["real_name"]),
                "avatar_color": self_row.get("avatar_color") or "#1E40AF",
                "position_name": str(self_row.get("position_name") or "班级成员"),
                "dorm_room": str(self_row.get("dorm_room") or ""),
                "mentor_teacher_id": mtid,
                "mentor_name": self_row.get("mentor_name"),
                "mentor_title": self_row.get("mentor_title"),
                "mentor_remark": self_row.get("mentor_remark"),
                "is_my_mentee": False,
                "activity_points": to_int(self_row.get("activity_points")),
                "engagement_score": to_float(self_row.get("engagement_score"), ndigits=2),
                "engagement_rank": to_int(self_row.get("engagement_rank")),
                "fee_paid": bool(total_b == 0 or paid_b >= total_b),
            }
        ]

    rows = fetch_class_engagement_ranking_cached(
        class_id,
        ttl=_CHRONICLE_OVERVIEW_CACHE_TTL,
        tag="调用存储过程 sp_student_engagement_ranking 生成全班年鉴成长名录",
    )
    meta_rows = query_all(
        """
        SELECT
            s.student_id, s.avatar_color, s.mentor_teacher_id, s.mentor_remark,
            mt.real_name AS mentor_name, mt.title_name AS mentor_title,
            COALESCE(fp_agg.total_batches, 0) AS total_batches,
            COALESCE(fp_agg.paid_batches, 0) AS paid_batches
        FROM student s
        LEFT JOIN teacher mt ON mt.teacher_id = s.mentor_teacher_id
        LEFT JOIN (
            SELECT
                fp.student_id,
                COUNT(*) AS total_batches,
                SUM(CASE WHEN fp.pay_status = 'PAID' THEN 1 ELSE 0 END) AS paid_batches
            FROM fee_payment fp
            JOIN fee_collection_batch fcb ON fcb.batch_id = fp.batch_id
            JOIN class_fund_account cfa ON cfa.account_id = fcb.account_id
            WHERE cfa.class_id = %s
            GROUP BY fp.student_id
        ) fp_agg ON fp_agg.student_id = s.student_id
        WHERE s.class_id = %s AND s.account_status = 'ACTIVE'
        """,
        (class_id, class_id),
        tag="补充查询学生学业导师、头像主题色与阳光班费缴清状态",
    )
    meta_by_sid: Dict[int, Dict[str, Any]] = {}
    for m in meta_rows:
        total_b = to_int(m.get("total_batches"))
        paid_b = to_int(m.get("paid_batches"))
        mtid = m.get("mentor_teacher_id")
        meta_by_sid[int(m["student_id"])] = {
            "avatar_color": m.get("avatar_color") or "#1E40AF",
            "fee_paid": total_b == 0 or paid_b >= total_b,
            "mentor_teacher_id": int(mtid) if mtid is not None else None,
            "mentor_name": m.get("mentor_name"),
            "mentor_title": m.get("mentor_title"),
            "mentor_remark": m.get("mentor_remark"),
        }

    default_meta = {
        "avatar_color": "#1E40AF",
        "fee_paid": True,
        "mentor_teacher_id": None,
        "mentor_name": None,
        "mentor_title": None,
        "mentor_remark": None,
    }
    directory: List[Dict[str, Any]] = []
    for r in rows:
        sid = int(r["student_id"])
        meta = meta_by_sid.get(sid, default_meta)
        mtid = meta["mentor_teacher_id"]
        directory.append(
            {
                "student_id": sid,
                "student_no": str(r["student_no"]),
                "real_name": str(r["real_name"]),
                "avatar_color": meta["avatar_color"],
                "position_name": str(r.get("position_name") or "班级成员"),
                "dorm_room": str(r.get("dorm_room") or ""),
                "mentor_teacher_id": mtid,
                "mentor_name": meta["mentor_name"],
                "mentor_title": meta["mentor_title"],
                "mentor_remark": meta["mentor_remark"],
                "is_my_mentee": bool(viewer_teacher_id is not None and mtid is not None and int(mtid) == int(viewer_teacher_id)),
                "activity_points": to_int(r.get("activity_points")),
                "engagement_score": to_float(r.get("engagement_score"), ndigits=2),
                "engagement_rank": to_int(r.get("engagement_rank")),
                "fee_paid": bool(meta["fee_paid"]),
            }
        )
    return directory


@router.get("/overview")
def get_class_chronicle_overview(
    request: Request,
    class_id: Optional[int] = Query(default=None, ge=1, description="目标班级主键 ID（默认跟随当前登录角色/教师所选年级）"),
    track: str = Query("ALL", description="时间轴轨道筛选：ALL / ACTIVITY / ANNOUNCEMENT / POLL / FINANCE"),
    order: str = Query("desc", description="时间轴排序方向：desc（最新在前）或 asc（时间正序）"),
    include_upcoming: bool = Query(True, description="是否包含尚未开始的未来活动/评优规划节点"),
    include_expense_items: bool = Query(True, description="是否包含单笔班费报销核销节点"),
    timeline_limit: Optional[int] = Query(default=None, ge=1, le=500, description="时间轴分页返回条数（可选，不传时返回完整列表）"),
    timeline_offset: int = Query(default=0, ge=0, description="时间轴分页偏移量（默认 0）"),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """获取班级数字年鉴全景聚合视图（按角色执行财务与评优实时票数隔离，带 15s 短 TTL 隔离读缓存）。"""
    track_norm = (track or "ALL").strip().upper()
    if track_norm not in _VALID_CHRONICLE_TRACKS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的 track 参数 '{track}'，允许值：ALL, ACTIVITY, ANNOUNCEMENT, POLL, FINANCE",
        )

    order_norm = (order or "desc").strip().lower()
    if order_norm not in _VALID_CHRONICLE_ORDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的 order 参数 '{order}'，允许值：desc, asc",
        )

    viewer_role = str(current_user.get("role") or "").upper()
    viewer_sid = current_user.get("student_id")
    is_student_viewer = viewer_role == "STUDENT"
    is_teacher = viewer_role == "TEACHER"

    if getattr(request.state, "x_class_id", None) is not None:
        target_class_id = int(request.state.x_class_id)
    elif is_teacher and class_id is not None:
        target_class_id = int(class_id)
    else:
        user_class_id = resolve_user_class_id(current_user)
        if class_id is not None and int(class_id) != user_class_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="权限受限：仅指导教师可跨年级切换班级数字年鉴，学生与班委仅可查阅本班年鉴",
            )
        target_class_id = user_class_id

    viewer_tid = int(current_user["teacher_id"]) if current_user.get("teacher_id") else None
    role_scope = "TEACHER" if is_teacher else ("COMMITTEE" if viewer_role == "COMMITTEE" else "STUDENT")
    student_scope_id = int(viewer_sid) if (is_student_viewer and viewer_sid is not None) else None

    overview_cache_key = (
        target_class_id,
        role_scope,
        track_norm,
        order_norm,
        bool(include_upcoming),
        bool(include_expense_items),
        timeline_limit,
        timeline_offset,
        student_scope_id,
    )
    cached_payload = read_cache.get("chronicle_overview", overview_cache_key)
    if cached_payload is not None:
        if is_teacher:
            _apply_teacher_mentee_flags(cached_payload.get("student_directory") or [], viewer_tid)
        return cached_payload

    base_cache_key = (target_class_id, role_scope, student_scope_id)
    base_bundle = read_cache.get("chronicle_overview_base", base_cache_key)
    if base_bundle is None:
        class_info = _fetch_chronicle_class_info(target_class_id)
        all_events_desc = _fetch_chronicle_timeline_events(
            class_id=target_class_id,
            order_dir="DESC",
            include_finance=not is_student_viewer,
            include_vote_stats=is_teacher,
        )
        milestone_kpis = _fetch_chronicle_milestone_kpis(
            class_id=target_class_id,
            all_events=all_events_desc,
            include_finance=not is_student_viewer,
            include_votes=is_teacher,
        )
        monthly_pulse = _build_monthly_pulse(
            class_id=target_class_id,
            all_events=all_events_desc,
            mask_finance=is_student_viewer,
        )
        honor_hall = _fetch_honor_hall(class_id=target_class_id, include_ongoing_and_votes=is_teacher)
        governance_roster = _fetch_governance_roster(class_id=target_class_id, can_view_contact=True)

        if viewer_role in {"COMMITTEE", "TEACHER"}:
            student_directory = _fetch_student_directory(class_id=target_class_id, viewer_teacher_id=viewer_tid)
        elif is_student_viewer and viewer_sid is not None:
            student_directory = _fetch_student_directory(class_id=target_class_id, only_student_id=int(viewer_sid))
        else:
            student_directory = []

        base_bundle = {
            "class_info": class_info,
            "all_events_desc": all_events_desc,
            "milestone_kpis": milestone_kpis,
            "monthly_pulse": monthly_pulse,
            "honor_hall": honor_hall,
            "governance_roster": governance_roster,
            "student_directory": student_directory,
        }
        read_cache.set(
            "chronicle_overview_base",
            base_cache_key,
            base_bundle,
            ttl=_CHRONICLE_OVERVIEW_CACHE_TTL,
            class_id=target_class_id,
        )

    all_events = (
        list(reversed(base_bundle["all_events_desc"]))
        if order_norm == "asc"
        else base_bundle["all_events_desc"]
    )
    scoped_events = [
        ev
        for ev in all_events
        if (include_upcoming or ev["phase"] != "UPCOMING")
        and (include_expense_items or not (ev["track"] == "FINANCE" and ev["subtype"] == "EXPENSE_CLAIM"))
    ]
    track_counts = {
        "ALL": len(scoped_events),
        "ACTIVITY": sum(1 for ev in scoped_events if ev["track"] == "ACTIVITY"),
        "ANNOUNCEMENT": sum(1 for ev in scoped_events if ev["track"] == "ANNOUNCEMENT"),
        "POLL": sum(1 for ev in scoped_events if ev["track"] == "POLL"),
        "FINANCE": sum(1 for ev in scoped_events if ev["track"] == "FINANCE"),
    }
    filtered_timeline_events = (
        scoped_events if track_norm == "ALL" else [ev for ev in scoped_events if ev["track"] == track_norm]
    )
    timeline_total = len(filtered_timeline_events)
    if timeline_limit is not None:
        timeline_events = filtered_timeline_events[timeline_offset : timeline_offset + timeline_limit]
    elif timeline_offset > 0:
        timeline_events = filtered_timeline_events[timeline_offset:]
    else:
        timeline_events = filtered_timeline_events

    student_directory_out = base_bundle["student_directory"]
    if is_teacher:
        _apply_teacher_mentee_flags(student_directory_out, viewer_tid)

    payload: Dict[str, Any] = {
        "class_info": base_bundle["class_info"],
        "timeline_events": timeline_events,
        "timeline_total": timeline_total,
        "track_counts": track_counts,
        "milestone_kpis": base_bundle["milestone_kpis"],
        "monthly_pulse": base_bundle["monthly_pulse"],
        "honor_hall": base_bundle["honor_hall"],
        "governance_roster": base_bundle["governance_roster"],
        "student_directory": student_directory_out,
        "can_view_full_directory": viewer_role in {"COMMITTEE", "TEACHER"},
    }
    read_cache.set(
        "chronicle_overview",
        overview_cache_key,
        payload,
        ttl=_CHRONICLE_OVERVIEW_CACHE_TTL,
        class_id=target_class_id,
    )
    return payload


def _compute_transcript_code(
    *,
    student_id: int,
    name: str,
    attended_count: int,
    fee_paid: bool,
    awards_count: int,
) -> str:
    payload = (
        f"{int(student_id)}|{str(name).strip()}|{int(attended_count)}"
        f"|{1 if fee_paid else 0}|{int(awards_count)}|{_TRANSCRIPT_SALT}"
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8].upper()
    return f"{_TRANSCRIPT_CODE_PREFIX}{digest}"


def _format_transcript_record(
    r: Dict[str, Any],
    effective_benchmarks: Dict[str, int],
    *,
    code: Optional[str] = None,
) -> Dict[str, Any]:
    sid = int(r["student_id"])
    name = str(r["real_name"])
    attended_count = to_int(r.get("attended_count"))
    fee_total = to_int(r.get("fee_total_batches"))
    fee_paid = fee_total == 0 or to_int(r.get("fee_paid_batches")) >= fee_total
    awards_count = to_int(r.get("awards_count"))
    radar = compute_five_dim_radar_scores(r, effective_benchmarks)

    cert_code = code or _compute_transcript_code(
        student_id=sid,
        name=name,
        attended_count=attended_count,
        fee_paid=fee_paid,
        awards_count=awards_count,
    )
    return {
        "code": cert_code,
        "student": {
            "student_id": sid,
            "student_no": str(r["student_no"]),
            "name": name,
            "class_name": str(r.get("class_code") or "IEEE202401"),
            "class_full_name": str(r.get("class_full_name") or ""),
            "role_title": str(r["position_name"]) if r.get("position_name") else "班级成员",
        },
        "metrics": {
            "attended_count": attended_count,
            "fee_paid": fee_paid,
            "awards_count": awards_count,
            "votes_count": to_int(r.get("votes_count")),
            "overall_score": radar["overall_score"],
            "activity_points": to_int(r.get("activity_points")),
            "radar_summary": radar["scores"],
        },
    }


@router.get("/students/{student_id}/transcript-cert")
def get_student_transcript_cert(
    student_id: int = Path(..., ge=1, description="目标学生主键 ID"),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """签发学生官方第二课堂实践成绩单确定性 SHA-256 防伪核验凭证。"""
    _, raw_student = _authorize_student_access(
        student_id,
        current_user,
        committee_cross_class_detail="权限受限：班委仅可查看与签发本班同学的实践成绩单，不可跨年级访问其他班级",
    )
    class_id = int(raw_student["class_id"])
    raw_benchmarks = fetch_class_benchmarks(class_id, tag="聚合实践成绩单班级五维基准分母")
    rows = fetch_cohort_engagement_metrics(
        class_id,
        extra_student_id=student_id,
        tag="实时聚合班级学生实践成绩单指标与荣誉核验数据",
    )
    target_row = next((r for r in rows if int(r["student_id"]) == int(student_id)), None)
    if not target_row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到目标学生的实践成绩单数据 (student_id={student_id})",
        )

    effective_benchmarks = resolve_effective_benchmarks(raw_benchmarks, rows)
    target = _format_transcript_record(target_row, effective_benchmarks)
    return {
        "code": target["code"],
        "issued_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "student": target["student"],
        "metrics": target["metrics"],
        "verify_hint": _TRANSCRIPT_VERIFY_HINT,
    }


@router.get("/verify/{code}")
def verify_student_transcript_cert(
    code: str = Path(..., min_length=1, max_length=64, description="官方实践成绩单防伪核验码"),
    current_user: Optional[Dict[str, Any]] = Depends(get_optional_user),
) -> Dict[str, Any]:
    """公开核验学生官方实践成绩单防伪码真伪（仅返回脱敏后的成绩单公开摘要）。"""
    normalized_code = (code or "").strip().upper()
    verified_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if len(normalized_code) == _TRANSCRIPT_CODE_LEN and normalized_code.startswith(_TRANSCRIPT_CODE_PREFIX):
        rows = fetch_cohort_engagement_metrics(
            None,
            tag="单次聚合全校在籍学生实践成绩单指标与荣誉核验数据",
        )
        for r in rows:
            fee_total = to_int(r.get("fee_total_batches"))
            fee_paid = fee_total == 0 or to_int(r.get("fee_paid_batches")) >= fee_total
            candidate_code = _compute_transcript_code(
                student_id=int(r["student_id"]),
                name=str(r["real_name"]),
                attended_count=to_int(r.get("attended_count")),
                fee_paid=fee_paid,
                awards_count=to_int(r.get("awards_count")),
            )
            if candidate_code == normalized_code:
                matched_cid = int(r["class_id"])
                cohort_rows = [item for item in rows if int(item["class_id"]) == matched_cid]
                raw_benchmarks = fetch_class_benchmarks(matched_cid, tag="聚合实践成绩单班级五维基准分母")
                rec = _format_transcript_record(
                    r,
                    resolve_effective_benchmarks(raw_benchmarks, cohort_rows),
                    code=candidate_code,
                )
                return {
                    "valid": True,
                    "code": normalized_code,
                    "verified_at": verified_at,
                    "student": rec["student"],
                    "metrics": rec["metrics"],
                    "message": "核验通过：该实践成绩单与当前班级档案完全一致",
                }

    return {
        "valid": False,
        "code": normalized_code,
        "verified_at": verified_at,
        "message": "未找到匹配的成绩单记录，请检查核验码是否正确或成绩单已更新",
    }
