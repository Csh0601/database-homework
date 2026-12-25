"""班级数字年鉴 5 维雷达聚合、基准分母与出勤率核算服务（仅限非敏感第二课堂维度）。"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from backend.db import call_proc, query_all, query_one
from backend.services.cache_invalidator import read_cache
from backend.utils import to_float, to_int

logger = logging.getLogger(__name__)

FIVE_DIM_SPECS: Tuple[Tuple[str, str], ...] = (
    ("points", "第二课堂积分"),
    ("attendance", "活动出勤履约"),
    ("notice", "必读通知响应"),
    ("democracy", "民主评议参与"),
    ("civic_honor", "履约担当与荣誉"),
)


def clamp_score(value: float) -> float:
    return round(max(0.0, min(100.0, float(value))), 1)


def compute_civic_honor_parts(
    row: Dict[str, Any],
) -> Tuple[float, float, float, float, str]:
    """计算第 5 维履约担当与荣誉分（班费缴清 50 + 评优 35 + 班务/报名担当 15）。"""
    fee_total = to_int(row.get("fee_total_batches"))
    fee_paid = to_int(row.get("fee_paid_batches"))
    fee_score = ((fee_paid / fee_total) if fee_total > 0 else 1.0) * 50.0

    honor_score = to_float(row.get("honor_tier_score"))
    is_committee = (
        to_int(row.get("is_committee")) == 1
        if row.get("is_committee") is not None
        else row.get("committee_id") is not None
    )
    upcoming_regs = to_int(row.get("upcoming_reg_count"))

    if is_committee:
        duty_score, duty_label = 15.0, "在任班委"
    elif upcoming_regs >= 2:
        duty_score, duty_label = 10.0, f"已报未来活动 {upcoming_regs} 场"
    elif upcoming_regs == 1:
        duty_score, duty_label = 5.0, "已报未来活动 1 场"
    else:
        duty_score, duty_label = 0.0, "暂无在途报名"

    if honor_score >= 35:
        honor_label = "评优入围"
    elif honor_score >= 25:
        honor_label = "资格合格"
    elif honor_score >= 10:
        honor_label = "参评待审"
    else:
        honor_label = "未参评"

    fee_label = f"班费 {fee_paid}/{fee_total}" if fee_total > 0 else "班费免缴"
    total = clamp_score(fee_score + honor_score + duty_score)
    return total, fee_score, honor_score, duty_score, f"{fee_label} · {honor_label} · {duty_label}"


def fetch_class_benchmarks(
    class_id: int,
    *,
    tag: str = "汇总班级 5 维雷达全局基准分母（最高积分/总签到场次/必读通知/投票限额）",
) -> Dict[str, int]:
    row = (
        query_one(
            """
            SELECT
                (SELECT COALESCE(MAX(s.activity_points), 0)
                   FROM student s
                  WHERE s.class_id = %s AND s.account_status = 'ACTIVE') AS max_class_points,
                (SELECT COUNT(*)
                   FROM checkin_session cs
                   JOIN activity a ON a.activity_id = cs.activity_id
                  WHERE a.class_id = %s) AS total_sessions,
                (SELECT COUNT(*)
                   FROM notice n
                  WHERE n.class_id = %s AND n.require_confirm = 1) AS mandatory_notice_total,
                (SELECT COALESCE(SUM(ap.max_votes_per_student), 0)
                   FROM award_poll ap
                  WHERE ap.class_id = %s) AS total_vote_quota
            """,
            (class_id, class_id, class_id, class_id),
            tag=tag,
        )
        or {}
    )
    return {
        "max_class_points": to_int(row.get("max_class_points")),
        "total_sessions": to_int(row.get("total_sessions")),
        "mandatory_notice_total": to_int(row.get("mandatory_notice_total")),
        "total_vote_quota": to_int(row.get("total_vote_quota")),
    }


def resolve_effective_benchmarks(
    benchmarks: Dict[str, Any],
    cohort_rows: List[Dict[str, Any]],
) -> Dict[str, int]:
    max_class_points = max(
        to_int(benchmarks.get("max_class_points")),
        max((to_int(r.get("activity_points")) for r in cohort_rows), default=0),
    )
    return {
        "max_class_points": max_class_points,
        "total_sessions": to_int(benchmarks.get("total_sessions")),
        "mandatory_notice_total": to_int(benchmarks.get("mandatory_notice_total")),
        "total_vote_quota": to_int(benchmarks.get("total_vote_quota")),
    }


def fetch_cohort_engagement_metrics(
    class_id: Optional[int],
    *,
    extra_student_id: Optional[int] = None,
    tag: str = "聚合全班 5 维雷达指标与 CTE 班内评优窗口分层",
) -> List[Dict[str, Any]]:
    """通过单次 CTE SQL 聚合班级（或全校，当 class_id=None）在籍学生的非敏感第二课堂活跃指标。"""
    extra_sid = int(extra_student_id) if extra_student_id is not None else -1
    if class_id is not None:
        cid = int(class_id)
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
            upcoming_agg AS (
                SELECT ar.student_id, COUNT(*) AS upcoming_reg_count
                FROM activity_registration ar
                JOIN activity a ON a.activity_id = ar.activity_id
                WHERE a.class_id = %s
                  AND ar.reg_status = 'REGISTERED'
                  AND a.activity_status IN ('OPEN', 'FULL')
                GROUP BY ar.student_id
            )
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
                COALESCE(ua.upcoming_reg_count, 0) AS upcoming_reg_count
            FROM student s
            JOIN class_info ci ON ci.class_id = s.class_id
            LEFT JOIN primary_committee pc ON pc.student_id = s.student_id AND pc.rn = 1
            LEFT JOIN att_agg aa ON aa.student_id = s.student_id
            LEFT JOIN notice_agg na ON na.student_id = s.student_id
            LEFT JOIN vote_agg va ON va.student_id = s.student_id
            LEFT JOIN fee_agg fa ON fa.student_id = s.student_id
            LEFT JOIN honor_agg ha ON ha.student_id = s.student_id
            LEFT JOIN upcoming_agg ua ON ua.student_id = s.student_id
            WHERE s.class_id = %s
              AND (s.account_status = 'ACTIVE' OR s.student_id = %s)
            ORDER BY s.student_no ASC, s.student_id ASC
            """,
            (cid, cid, cid, cid, cid, cid, cid, extra_sid),
            tag=tag,
        )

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
                a.class_id,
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
            GROUP BY a.class_id, cr.student_id
        ),
        notice_agg AS (
            SELECT n.class_id, nr.student_id, COUNT(*) AS mandatory_notice_read
            FROM notice_read nr
            JOIN notice n ON n.notice_id = nr.notice_id
            WHERE n.require_confirm = 1
            GROUP BY n.class_id, nr.student_id
        ),
        vote_agg AS (
            SELECT ap.class_id, av.voter_student_id AS student_id, COUNT(*) AS poll_votes_cast
            FROM award_poll ap
            STRAIGHT_JOIN award_candidate ac ON ac.poll_id = ap.poll_id
            STRAIGHT_JOIN award_vote av ON av.candidate_id = ac.candidate_id
            GROUP BY ap.class_id, av.voter_student_id
        ),
        fee_agg AS (
            SELECT
                cfa.class_id,
                fp.student_id,
                COUNT(*) AS fee_total_batches,
                SUM(CASE WHEN fp.pay_status = 'PAID' THEN 1 ELSE 0 END) AS fee_paid_batches
            FROM fee_payment fp
            JOIN fee_collection_batch fcb ON fcb.batch_id = fp.batch_id
            JOIN class_fund_account cfa ON cfa.account_id = fcb.account_id
            GROUP BY cfa.class_id, fp.student_id
        ),
        class_poll_leaderboard AS (
            SELECT
                ap.class_id,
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
            WINDOW w_poll AS (
                PARTITION BY ac.poll_id
                ORDER BY ac.vote_count DESC, s.activity_points DESC, ac.milestone_count DESC
            )
        ),
        honor_agg AS (
            SELECT
                cpl.class_id,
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
            GROUP BY cpl.class_id, cpl.student_id
        ),
        upcoming_agg AS (
            SELECT a.class_id, ar.student_id, COUNT(*) AS upcoming_reg_count
            FROM activity_registration ar
            JOIN activity a ON a.activity_id = ar.activity_id
            WHERE ar.reg_status = 'REGISTERED'
              AND a.activity_status IN ('OPEN', 'FULL')
            GROUP BY a.class_id, ar.student_id
        )
        SELECT /*+ JOIN_ORDER(s, ci) NO_BNL(ci) */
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
            COALESCE(ua.upcoming_reg_count, 0) AS upcoming_reg_count
        FROM student s
        JOIN class_info ci ON ci.class_id = s.class_id
        LEFT JOIN primary_committee pc ON pc.student_id = s.student_id AND pc.rn = 1
        LEFT JOIN att_agg aa ON aa.class_id = s.class_id AND aa.student_id = s.student_id
        LEFT JOIN notice_agg na ON na.class_id = s.class_id AND na.student_id = s.student_id
        LEFT JOIN vote_agg va ON va.class_id = s.class_id AND va.student_id = s.student_id
        LEFT JOIN fee_agg fa ON fa.class_id = s.class_id AND fa.student_id = s.student_id
        LEFT JOIN honor_agg ha ON ha.class_id = s.class_id AND ha.student_id = s.student_id
        LEFT JOIN upcoming_agg ua ON ua.class_id = s.class_id AND ua.student_id = s.student_id
        WHERE s.account_status = 'ACTIVE' OR s.student_id = %s
        ORDER BY s.class_id ASC, s.student_no ASC, s.student_id ASC
        """,
        (extra_sid,),
        tag=tag,
    )


def compute_five_dim_radar_scores(
    row: Dict[str, Any],
    benchmarks: Dict[str, Any],
) -> Dict[str, Any]:
    """计算单名学生 5 维归一化得分（0.0–100.0）、明细文案与综合均分。"""
    max_class_points = to_int(benchmarks.get("max_class_points"))
    total_sessions = to_int(benchmarks.get("total_sessions"))
    mandatory_notice_total = to_int(benchmarks.get("mandatory_notice_total"))
    total_vote_quota = to_int(benchmarks.get("total_vote_quota"))

    stu_points = to_int(row.get("activity_points"))
    points_score = clamp_score(stu_points * 100.0 / max_class_points) if max_class_points > 0 else 0.0

    weighted_att = to_float(row.get("weighted_attendance"))
    att_score = clamp_score(weighted_att * 100.0 / total_sessions) if total_sessions > 0 else 0.0

    notice_read = to_int(row.get("mandatory_notice_read"))
    notice_score = clamp_score(notice_read * 100.0 / mandatory_notice_total) if mandatory_notice_total > 0 else 100.0

    raw_votes = row.get("poll_votes_cast")
    votes_cast = to_int(raw_votes if raw_votes is not None else row.get("votes_count"))
    democracy_score = clamp_score(votes_cast * 100.0 / total_vote_quota) if total_vote_quota > 0 else 0.0

    civic_score, _, _, _, civic_raw = compute_civic_honor_parts(row)
    overall_score = round((points_score + att_score + notice_score + democracy_score + civic_score) / 5.0, 1)

    return {
        "scores": {
            "points": points_score,
            "attendance": att_score,
            "notice": notice_score,
            "democracy": democracy_score,
            "civic_honor": civic_score,
        },
        "raw_displays": {
            "points": f"{stu_points} / {max_class_points} 分",
            "attendance": f"加权 {weighted_att:.1f} / {total_sessions} 场",
            "notice": f"{notice_read} / {mandatory_notice_total} 条必读",
            "democracy": f"{votes_cast} / {total_vote_quota} 票限额",
            "civic_honor": civic_raw,
        },
        "overall_score": overall_score,
    }


def fetch_student_attendance_rate_safe(student_id: int) -> float:
    """调用存储函数 fn_student_attendance_rate 核算个人出勤率，异常时回退为单次 LEFT JOIN 聚合。"""
    sid = int(student_id)
    try:
        row = query_one(
            "SELECT fn_student_attendance_rate(%s) AS rate",
            (sid,),
            tag="调用存储函数 fn_student_attendance_rate 核算个人出勤率",
        )
        if row and row.get("rate") is not None:
            return round(max(0.0, min(100.0, float(row["rate"]))), 2)
    except Exception as exc:
        logger.warning(
            "fn_student_attendance_rate failed for student_id=%s; falling back to SQL aggregation: %s",
            sid,
            exc,
        )

    try:
        # checkin_record 具有 UNIQUE(session_id, student_id)，单次 LEFT JOIN 即可统计总场次与出勤数
        agg = (
            query_one(
                """
                SELECT
                    COUNT(*) AS total_settled,
                    COALESCE(
                        SUM(CASE WHEN cr.attendance_status IN ('PRESENT', 'LATE', 'LEAVE') THEN 1 ELSE 0 END),
                        0
                    ) AS attended_cnt
                FROM checkin_session cs
                JOIN activity_registration ar ON ar.activity_id = cs.activity_id
                LEFT JOIN checkin_record cr
                    ON cr.session_id = cs.session_id
                   AND cr.student_id = ar.student_id
                WHERE ar.student_id = %s
                  AND ar.reg_status = 'REGISTERED'
                  AND cs.session_status = 'SETTLED'
                """,
                (sid,),
                tag="回退统计个人已结算活动出勤率",
            )
            or {}
        )
        total_settled = to_int(agg.get("total_settled"))
        attended_cnt = to_int(agg.get("attended_cnt"))
        if total_settled <= 0:
            return 100.0
        return round(min(100.0, (attended_cnt / total_settled) * 100.0), 2)
    except Exception as exc:
        logger.warning("Fallback attendance rate calculation failed: %s", exc)
        return 100.0


def fetch_class_engagement_ranking_cached(
    class_id: int,
    *,
    ttl: float = 15.0,
    tag: str = "调用存储过程 sp_student_engagement_ranking 生成综合活跃度排行",
) -> List[Dict[str, Any]]:
    """管理端专用（TEACHER / COMMITTEE）：按 class_id 缓存 sp_student_engagement_ranking 原始结果。

    注意：调用方必须严格按角色对敏感列（如 poll_votes_cast）做二次裁剪，普通 STUDENT 严禁调用本函数。
    """
    cid = int(class_id)
    cached = read_cache.get("class_engagement_ranking", cid)
    if cached is not None:
        return cached

    raw = call_proc(
        "sp_student_engagement_ranking",
        (cid,),
        out_count=0,
        tag=tag,
    )
    rows: List[Dict[str, Any]] = list(raw) if isinstance(raw, list) else []
    read_cache.set("class_engagement_ranking", cid, rows, ttl=ttl, class_id=cid)
    return rows


def fetch_student_self_engagement_row(
    class_id: int,
    student_id: int,
    *,
    include_directory_meta: bool = False,
    tag: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """普通学生单人轻量综合 CTE：精确计算与 sp_student_engagement_ranking 一致的得分与 DENSE_RANK。

    仅扫描同班积分 >= 本人的在籍学生集合，彻底跳过全班 60 人明细构造与丢弃；
    当 include_directory_meta=True 时同步联查头像色、学业导师与阳光班费缴清状态，供年鉴单人名录一次返回。
    """
    cid = int(class_id)
    sid = int(student_id)
    if include_directory_meta:
        target_extra_cols = (
            ", s.avatar_color, s.mentor_teacher_id, s.mentor_remark, "
            "mt.real_name AS mentor_name, mt.title_name AS mentor_title"
        )
        target_extra_join = "LEFT JOIN teacher mt ON mt.teacher_id = s.mentor_teacher_id"
        fee_cte = """,
        fee_self AS (
            SELECT
                COUNT(*) AS total_batches,
                COALESCE(SUM(CASE WHEN fp.pay_status = 'PAID' THEN 1 ELSE 0 END), 0) AS paid_batches
            FROM fee_payment fp
            JOIN fee_collection_batch fcb ON fcb.batch_id = fp.batch_id
            JOIN class_fund_account cfa ON cfa.account_id = fcb.account_id
            WHERE cfa.class_id = %s AND fp.student_id = %s
        )"""
        select_extra_cols = (
            ", ts.avatar_color, ts.mentor_teacher_id, ts.mentor_remark, "
            "ts.mentor_name, ts.mentor_title, "
            "fs.total_batches, fs.paid_batches"
        )
        select_extra_join = "CROSS JOIN fee_self fs"
        params: Tuple[Any, ...] = (cid, sid, cid, cid, cid, cid, cid, cid, sid, cid)
        default_tag = "普通学生年鉴单人综合 CTE 聚合活跃度排名、导师与班费缴清状态（消除全班存储过程扫描）"
    else:
        target_extra_cols = ""
        target_extra_join = ""
        fee_cte = ""
        select_extra_cols = ""
        select_extra_join = ""
        params = (cid, sid, cid, cid, cid, cid, cid, cid)
        default_tag = "普通学生视角单人轻量聚合与精确 DENSE_RANK 排名（零全班明细丢弃）"

    return query_one(
        f"""
        WITH target_stu AS (
            SELECT
                s.student_id, s.student_no, s.real_name, s.dorm_room, s.activity_points,
                COALESCE(cm.position_name, '班级成员') AS position_name
                {target_extra_cols}
            FROM student s
            LEFT JOIN committee_member cm
              ON cm.student_id = s.student_id AND cm.is_active = 1
            {target_extra_join}
            WHERE s.class_id = %s
              AND s.student_id = %s
              AND s.account_status = 'ACTIVE'
            LIMIT 1
        ),
        mand_cnt AS (
            SELECT COUNT(*) AS total_mandatory
            FROM notice
            WHERE class_id = %s AND require_confirm = 1
        ),
        peer_pool AS (
            SELECT s.student_id, s.activity_points
            FROM student s
            JOIN target_stu ts ON s.activity_points >= ts.activity_points
            WHERE s.class_id = %s AND s.account_status = 'ACTIVE'
        ),
        peer_metrics AS (
            SELECT
                p.student_id,
                p.activity_points,
                COALESCE(att.cnt, 0) AS attended_session_count,
                COALESCE(nr.cnt, 0) AS mandatory_notice_read,
                COALESCE(vt.cnt, 0) AS poll_votes_cast
            FROM peer_pool p
            LEFT JOIN LATERAL (
                SELECT COUNT(*) AS cnt
                FROM checkin_record cr
                JOIN checkin_session cs ON cs.session_id = cr.session_id
                JOIN activity a ON a.activity_id = cs.activity_id
                WHERE cr.student_id = p.student_id
                  AND a.class_id = %s
                  AND cr.attendance_status IN ('PRESENT', 'LATE')
            ) att ON TRUE
            LEFT JOIN LATERAL (
                SELECT COUNT(*) AS cnt
                FROM notice_read nr2
                JOIN notice n2 ON n2.notice_id = nr2.notice_id
                WHERE nr2.student_id = p.student_id
                  AND n2.class_id = %s
                  AND n2.require_confirm = 1
            ) nr ON TRUE
            LEFT JOIN LATERAL (
                SELECT COUNT(*) AS cnt
                FROM award_vote av
                JOIN award_candidate ac ON ac.candidate_id = av.candidate_id
                JOIN award_poll ap ON ap.poll_id = ac.poll_id
                WHERE av.voter_student_id = p.student_id
                  AND ap.class_id = %s
            ) vt ON TRUE
        ),
        peer_ranked AS (
            SELECT
                student_id,
                attended_session_count,
                mandatory_notice_read,
                poll_votes_cast,
                DENSE_RANK() OVER (
                    ORDER BY
                        activity_points DESC,
                        attended_session_count DESC,
                        mandatory_notice_read DESC,
                        poll_votes_cast DESC
                ) AS engagement_rank
            FROM peer_metrics
        ){fee_cte}
        SELECT
            ts.student_id,
            ts.student_no,
            ts.real_name,
            ts.position_name,
            ts.dorm_room,
            ts.activity_points,
            (SELECT COUNT(*)
               FROM activity_registration ar
               JOIN activity a ON a.activity_id = ar.activity_id
              WHERE ar.student_id = ts.student_id
                AND a.class_id = %s
                AND ar.reg_status = 'REGISTERED') AS registered_activity_count,
            pr.attended_session_count,
            pr.mandatory_notice_read,
            mc.total_mandatory AS mandatory_notice_total,
            ROUND(
                IF(mc.total_mandatory = 0, 100.00, pr.mandatory_notice_read * 100.0 / mc.total_mandatory),
                2
            ) AS notice_confirm_rate_pct,
            pr.poll_votes_cast,
            ROUND(
                ts.activity_points * 5.0
                + pr.attended_session_count * 6.0
                + IF(mc.total_mandatory = 0, 100.00, pr.mandatory_notice_read * 100.0 / mc.total_mandatory) * 0.25
                + pr.poll_votes_cast * 3.0,
                2
            ) AS engagement_score,
            pr.engagement_rank
            {select_extra_cols}
        FROM target_stu ts
        CROSS JOIN mand_cnt mc
        JOIN peer_ranked pr ON pr.student_id = ts.student_id
        {select_extra_join}
        """,
        params,
        tag=tag or default_tag,
    )

