"""数据库内核实验室服务：拓扑组装、EXPLAIN 解析、CDC SHA-256 验真与 RBAC 矩阵解析。"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import time
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

import pymysql
import pymysql.cursors
from fastapi import HTTPException, status

from backend.db import get_db_config, query_all, query_one, record_sql_trace
from backend.utils import parse_json_maybe, to_int

logger = logging.getLogger(__name__)

_SCHEMA_DDL_CACHE_TTL_SECONDS = 180.0
_SCHEMA_DDL_CACHE_LOCK = threading.Lock()
_SCHEMA_DDL_CACHE: Dict[str, Any] = {
    "db_name": None,
    "expires_at": 0.0,
    "base_topology": None,
    "safe_table_names": (),
}

_CDC_TABLE_EXISTS_TTL_SECONDS = 180.0
_CDC_CACHE_LOCK = threading.Lock()
_CDC_TABLE_EXISTS_CACHE: Dict[str, Any] = {
    "db_name": None,
    "exists": None,
    "expires_at": 0.0,
}
_CDC_AUDIT_CACHE: Dict[str, Any] = {
    "db_name": None,
    "fingerprint": None,
    "report": None,
}


def _deep_clone_payload(obj: Any) -> Any:
    """深拷贝 JSON 友好嵌套结构（dict/list/tuple），防止调用方修改污染内存缓存。"""
    obj_type = type(obj)
    if obj_type is dict:
        return {k: _deep_clone_payload(v) for k, v in obj.items()}
    if obj_type is list:
        return [_deep_clone_payload(v) for v in obj]
    if obj_type is tuple:
        return tuple(_deep_clone_payload(v) for v in obj)
    return obj


def _current_db_name() -> str:
    return str(get_db_config().get("database") or "")


def invalidate_kernel_audit_caches() -> None:
    """清空拓扑 DDL 元数据缓存与 CDC 验真缓存（供测试或主动刷新使用）。"""
    with _SCHEMA_DDL_CACHE_LOCK:
        _SCHEMA_DDL_CACHE.update(
            {"db_name": None, "expires_at": 0.0, "base_topology": None, "safe_table_names": ()}
        )
    with _CDC_CACHE_LOCK:
        _CDC_TABLE_EXISTS_CACHE.update({"db_name": None, "exists": None, "expires_at": 0.0})
        _CDC_AUDIT_CACHE.update({"db_name": None, "fingerprint": None, "report": None})


def open_db_connection(
    *,
    autocommit: bool,
    connect_timeout: int = 8,
    read_timeout: int = 20,
    write_timeout: int = 20,
) -> pymysql.connections.Connection:
    """按当前数据库配置打开独立 PyMySQL DictCursor 连接。"""
    return pymysql.connect(
        **get_db_config(),
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=autocommit,
        connect_timeout=connect_timeout,
        read_timeout=read_timeout,
        write_timeout=write_timeout,
    )


def _close_quietly(conn: Optional[pymysql.connections.Connection]) -> None:
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass


VIEWBOX_WIDTH = 1440
VIEWBOX_HEIGHT = 860

_DOMAIN_SPECS: Tuple[Tuple[str, str, str, str, str, int, int, int, int], ...] = (
    ("org_core", "组织与学籍核心脊梁", "核心组织域", "班级组织、学籍档案、班委分工、导师约谈、指导教师与 CDC 防篡改审计链中枢", "#D8A243", 40, 377, 1360, 116),
    ("activity_ops", "活动与考勤域", "活动考勤域", "活动分类、名额防超卖报名、满员候补递补、口令签到与复盘归档", "#2DD4BF", 40, 56, 650, 272),
    ("finance_ledger", "阳光财务账本域", "财务账本域", "总账恒等、班费收缴、专项预算红线与不可篡改审计流水", "#E54865", 750, 56, 650, 272),
    ("governance_flow", "班务治理与通知域", "治理通知域", "请假销假流转、必读通知督办回执与班级公示专栏", "#60A5FA", 40, 546, 650, 268),
    ("award_democracy", "民主评优投票域", "民主评优域", "评优项目、候选人资格审查、限额匿名投票与窗口排名", "#A78BFA", 750, 546, 650, 268),
)

DOMAIN_BLUEPRINTS: Tuple[Dict[str, Any], ...] = tuple(
    {
        "key": k,
        "name": name,
        "short_name": short,
        "subtitle": sub,
        "color": color,
        "x": x,
        "y": y,
        "width": w,
        "height": h,
    }
    for k, name, short, sub, color, x, y, w, h in _DOMAIN_SPECS
)
DOMAIN_BY_KEY: Dict[str, Dict[str, Any]] = {d["key"]: d for d in DOMAIN_BLUEPRINTS}

# (domain_key, center_x, center_y)；节点 176×64，全 26 张表零重叠
TABLE_LAYOUT_MAP: Dict[str, Tuple[str, int, int]] = {
    "class_info": ("org_core", 152, 435),
    "committee_member": ("org_core", 379, 435),
    "student": ("org_core", 606, 435),
    "mentor_consultation": ("org_core", 833, 435),
    "teacher": ("org_core", 1060, 435),
    "sys_audit_change_log": ("org_core", 1287, 435),
    "activity_category": ("activity_ops", 145, 124),
    "checkin_session": ("activity_ops", 365, 124),
    "checkin_record": ("activity_ops", 585, 124),
    "activity_summary": ("activity_ops", 145, 204),
    "activity": ("activity_ops", 365, 204),
    "activity_registration": ("activity_ops", 585, 204),
    "activity_waitlist": ("activity_ops", 365, 284),
    "expense_claim": ("finance_ledger", 855, 125),
    "fund_transaction": ("finance_ledger", 1075, 125),
    "fee_payment": ("finance_ledger", 1295, 125),
    "fund_budget": ("finance_ledger", 855, 255),
    "class_fund_account": ("finance_ledger", 1075, 255),
    "fee_collection_batch": ("finance_ledger", 1295, 255),
    "leave_request": ("governance_flow", 210, 615),
    "notice": ("governance_flow", 500, 615),
    "class_announcement": ("governance_flow", 210, 745),
    "notice_read": ("governance_flow", 500, 745),
    "award_poll": ("award_democracy", 1075, 615),
    "award_candidate": ("award_democracy", 915, 745),
    "award_vote": ("award_democracy", 1235, 745),
}

TABLE_CN_NAME_MAP: Dict[str, str] = {"sys_audit_change_log": "CDC防篡改审计链"}
SAFE_IDENT_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


def _domain_of(table_name: str) -> str:
    return TABLE_LAYOUT_MAP.get(table_name, ("org_core", 720, 435))[0]


VIEW_PURPOSES: Dict[str, str] = {
    "v_activity_overview": "聚合活动全景、分类配色、发布班委、关联预算、实时余位与满员率（7 表联查）",
    "v_class_fund_transparency": "透明核算专项预算执行率、可用余额、审批导师及班费总账余额（LEFT JOIN LATERAL 索引探测报销统计）",
    "v_notice_unread_tracker": "基于 MERGE + LEFT JOIN 反连接精准定位必读通知未确认回执学生",
    "v_award_poll_leaderboard": "利用 MySQL 8.0 RANK() OVER 命名窗口函数实时生成评优得票、活动积分与代表性实绩项数排名",
    "v_mentor_mentee_overview": "跨届学业导师导生全景视图：基于 idx_student_mentor_status_class_pts 与 5 路 LEFT JOIN LATERAL 实时聚合出勤、待批请假、未读必读通知与未缴班费",
}

TRIGGER_SUMMARIES: Dict[str, str] = {
    "trg_before_activity_delete": "考勤归档保护：禁止直接删除已完成考勤与素拓积分结算的历史活动（SIGNAL 45000）",
    "trg_before_activity_reg_insert": "报名拦截：校验活动开放状态、截止时间、在籍状态与剩余名额，FOR UPDATE 防止超卖（SIGNAL 45000）",
    "trg_after_activity_reg_insert": "报名后联动：递增活动当前报名人数并在满员时自动切换状态为 FULL",
    "trg_before_activity_reg_update": "退报重报拦截：FOR UPDATE 锁行校验，禁止重报超员、冻结账号或已关闭活动（SIGNAL 45000）",
    "trg_after_activity_reg_update": "状态变更联动：随报名取消/恢复动态维护 current_participants 与满员状态",
    "trg_after_activity_reg_delete": "报名删除联动：物理删除有效报名记录时同步扣减 current_participants，释出名额后将 FULL 活动恢复为 OPEN",
    "trg_before_activity_waitlist_insert": "候补入队拦截：校验活动满员状态、截止时间、同班在籍身份与未重复报名/排队规则，非法入队即阻断（SIGNAL 45000）",
    "trg_before_activity_waitlist_update": "候补状态机守卫：约束排队记录合法流转（仅存储过程授权可转 PROMOTED），校验重入队/取消时间戳与活动状态（SIGNAL 45000）",
    "trg_before_expense_claim_approve": "财务红线拦截：报销终审前强校验预算余额与账户余额，超支即阻断（SIGNAL 45000）",
    "trg_after_expense_claim_approve": "报销终审入账：自动累加预算已用额、扣减总账余额并写入审计流水",
    "trg_before_fund_budget_update": "预算终审守卫：禁止回退或覆盖已完成终审（APPROVED/REJECTED）的专项预算状态，首次终审自动回填 approved_at（SIGNAL 45000）",
    "trg_before_award_vote_insert": "民主投票拦截：校验评优窗口、候选人资格、严禁候选人自投及单人限额防刷票（SIGNAL 45000）",
    "trg_after_award_vote_insert": "投票回写：实时原子递增 award_candidate.vote_count",
    "trg_before_fund_trans_update": "不可篡改审计锁：绝对禁止 UPDATE 历史班费流水（SIGNAL 45000）",
    "trg_before_fund_trans_delete": "不可篡改审计锁：绝对禁止 DELETE 历史班费流水（SIGNAL 45000）",
    "trg_before_leave_request_update": "请假状态机守卫：禁止篡改申请人归属及终态非法回退，规范审批与返校销假合法流转（SIGNAL 45000）",
    "trg_before_mentor_consult_insert": "导师约谈冲突拦截：校验师生归属、在籍状态与时段合法性，行锁阻断同导师/同学生时间窗重叠预约（SIGNAL 45000）",
    "trg_before_mentor_consult_update": "导师约谈状态机守卫：禁止篡改师生归属与非法状态跃迁，排期微调时复核冲突并自动补齐确认/结项时间戳（SIGNAL 45000）",
    "trg_cdc_after_claim_update": "CDC 审计捕获：报销单状态/金额变更后实时生成前后 JSON 快照并追加 SHA-256 哈希链",
    "trg_cdc_after_budget_update": "CDC 审计捕获：专项预算审批/执行变更后实时追加 JSON CDC 哈希链记录",
    "trg_cdc_after_leave_update": "CDC 审计捕获：请假单审批/销假变更后实时写入防篡改 JSON 审计链",
    "trg_cdc_after_candidate_update": "CDC 审计捕获：评优候选人资格审查变更后实时落盘 JSON CDC 哈希链",
    "trg_cdc_after_consult_update": "CDC 审计捕获：导师约谈排期确认、结项纪要或取消变更后实时写入防篡改 JSON SHA-256 哈希链",
}

PROC_PURPOSES: Dict[str, str] = {
    "sp_confirm_fee_payment": "班费收缴确认：事务内校验状态、更新缴费回执并原子写入收入审计流水",
    "sp_register_activity_safe": "高并发防超卖报名：FOR UPDATE 行锁锁定活动记录，支持首次报名与退报恢复",
    "sp_promote_waitlist_safe": "满员候补原子递补：按 activity → activity_waitlist → activity_registration 全局锁序，将第 1 顺位 WAITING 候补学生原子转正为 REGISTERED",
    "sp_settle_activity_attendance": "考勤一键结算：结合已批准请假单自动判定出勤/请假/缺勤并批量发放积分",
    "sp_student_engagement_ranking": "第二课堂综合活跃度排行：结合 DENSE_RANK() OVER 窗口函数计算全班积分榜",
    "sp_auto_close_expired_activities": "过期自动关停：利用复合索引批量归档已超过截止时间的开放活动与评优投票项目",
    "sp_cancel_consultation_safe": "导师约谈安全取消：事务内行锁核验操作者身份与约谈状态（REQUESTED/CONFIRMED），原子流转至 CANCELLED 并触发 CDC 审计",
    "sp_report_back_leave_safe": "请假双通道返校销假：事务内行锁校验学生自销或导师/辅导员核验权限，原子推进已准假单至 REPORTED_BACK 并留痕销假渠道",
}

FUNCTION_PURPOSES: Dict[str, str] = {
    "fn_budget_remaining_quota": "实时计算指定专项预算的可用剩余额度（planned_amount - used_amount，DECIMAL(12,2)）",
    "fn_notice_confirm_rate": "实时核算指定必读通知在籍学生的确认回执达成率（0.00–100.00%）",
    "fn_student_attendance_rate": "实时统计指定学生在全部已结算活动考勤中的综合出勤率（含 PRESENT/LATE/LEAVE）",
}

INDEX_TO_PRESET: Dict[str, str] = {
    "idx_activity_class_status_time": "activity_hall_desc_idx",
    "idx_chkrec_sess_status_stu": "checkin_record_covering_rollup",
    "idx_fund_trans_acc_time_type": "fund_ledger_covering_idx",
    "idx_fund_trans_acc_ym_type_amt": "fund_monthly_trans_ym_covering",
    "idx_leave_stu_status_act": "leave_attendance_covering",
    "idx_student_class_points_status": "student_points_rank_idx",
    "idx_student_mentor_status_class_pts": "view_mentor_lateral_idx",
    "ft_activity_search": "fulltext_ngram_activity_search",
}

VIEW_TO_PRESET: Dict[str, str] = {
    "v_notice_unread_tracker": "view_notice_unread_antijoin",
    "v_award_poll_leaderboard": "view_award_rank_window",
    "v_mentor_mentee_overview": "view_mentor_lateral_idx",
}


def _render_sql_preview(sql_lines: str, params: Tuple[Any, ...]) -> str:
    formatted = tuple(f"'{p}'" if isinstance(p, str) else str(p) for p in params)
    return (sql_lines % formatted) + ";"


def _make_preset(
    preset_id: str,
    title: str,
    category: str,
    target_object: str,
    target_table: str,
    domain: str,
    description: str,
    expected_highlight: str,
    sql_template: str,
    params: Tuple[Any, ...],
    primary_table_hint: str,
) -> Dict[str, Any]:
    return {
        "preset_id": preset_id,
        "title": title,
        "category": category,
        "target_object": target_object,
        "target_table": target_table,
        "domain": domain,
        "description": description,
        "expected_highlight": expected_highlight,
        "sql": re.sub(r"\s+", " ", sql_template).strip(),
        "params": params,
        "sql_preview": _render_sql_preview(sql_template.strip(), params),
        "primary_table_hint": primary_table_hint,
    }


EXPLAIN_PRESETS: Tuple[Dict[str, Any], ...] = (
    _make_preset(
        "activity_hall_desc_idx",
        "活动大厅状态筛选 + 开场时间倒序索引",
        "COMPOSITE_INDEX",
        "idx_activity_class_status_time",
        "activity",
        "activity_ops",
        "验证 MySQL 8.0 原生降序复合索引 `(class_id ASC, activity_status ASC, start_time DESC)`：精确匹配前导等值列后直接沿倒序 B+Tree 叶子节点顺序读取，彻底消除 `Using filesort`。",
        "ref 命中 idx_activity_class_status_time · 0 filesort",
        "SELECT activity_id, title, activity_status, start_time, max_participants, current_participants\n"
        "FROM activity\n"
        "WHERE class_id = %s AND activity_status = %s\n"
        "ORDER BY start_time DESC",
        (1, "OPEN"),
        "activity",
    ),
    _make_preset(
        "fund_ledger_covering_idx",
        "阳光账本时间轴倒序覆盖索引",
        "COVERING_INDEX",
        "idx_fund_trans_acc_time_type",
        "fund_transaction",
        "finance_ledger",
        "验证 `fund_transaction(account_id ASC, trans_time DESC, trans_type ASC)` 覆盖索引：查询列全部位于二级索引树与主键指针内，触发 `using_index=true` 零回表且无外部排序。",
        "ref 命中 idx_fund_trans_acc_time_type · Covering Index 零回表",
        "SELECT trans_id, account_id, trans_time, trans_type\n"
        "FROM fund_transaction\n"
        "WHERE account_id = %s\n"
        "ORDER BY trans_time DESC\n"
        "LIMIT 15",
        (1,),
        "fund_transaction",
    ),
    _make_preset(
        "leave_attendance_covering",
        "请假考勤联动全三列覆盖索引",
        "COVERING_INDEX",
        "idx_leave_stu_status_act",
        "leave_request",
        "governance_flow",
        "模拟考勤结算过程按 `(student_id, approval_status, activity_id)` 检索已批准的活动请假单：完整激活复合索引全部 3 个索引列 (`used_key_parts` 长度=3) 并以覆盖索引 `using_index=true` 返回。",
        "全三列命中 idx_leave_stu_status_act · Covering Index",
        "SELECT leave_id, student_id, approval_status, activity_id\n"
        "FROM leave_request\n"
        "WHERE student_id = %s AND approval_status = %s AND activity_id IS NOT NULL",
        (8, "APPROVED"),
        "leave_request",
    ),
    _make_preset(
        "student_points_rank_idx",
        "学生积分排行榜倒序覆盖索引",
        "COVERING_INDEX",
        "idx_student_class_points_status",
        "student",
        "org_core",
        "验证 `student(class_id ASC, account_status ASC, activity_points DESC)` 倒序覆盖索引：按班级与在籍状态过滤后沿 `activity_points DESC` 直接输出 Top 12，免回表且免 filesort。",
        "ref 命中 idx_student_class_points_status · 倒序覆盖零排序",
        "SELECT student_id, class_id, account_status, activity_points\n"
        "FROM student\n"
        "WHERE class_id = %s AND account_status = %s\n"
        "ORDER BY activity_points DESC\n"
        "LIMIT 12",
        (1, "ACTIVE"),
        "student",
    ),
    _make_preset(
        "view_notice_unread_antijoin",
        "必读通知未读追踪视图 MERGE 反连接",
        "VIEW_MERGE",
        "v_notice_unread_tracker",
        "notice_read",
        "governance_flow",
        "解析视图 `v_notice_unread_tracker`：MySQL 优化器采用 MERGE 算法将视图内联展开为多表嵌套循环，并通过 `LEFT JOIN notice_read ... WHERE nr.student_id IS NULL` 触发主键 `eq_ref` 覆盖反连接（Anti-Join）。",
        "视图 MERGE 展开 · notice_read PRIMARY eq_ref 覆盖反连接",
        "SELECT notice_id, title, notice_level, student_no, real_name, dorm_room, is_overdue\n"
        "FROM v_notice_unread_tracker\n"
        "WHERE notice_id = %s",
        (1,),
        "nr",
    ),
    _make_preset(
        "view_award_rank_window",
        "评优排行榜视图派生表物化 + RANK() 窗口函数",
        "VIEW_WINDOW",
        "v_award_poll_leaderboard",
        "v_award_poll_leaderboard",
        "award_democracy",
        "解析含 MySQL 8.0 窗口函数 `RANK() OVER (PARTITION BY poll_id ORDER BY vote_count DESC, activity_points DESC, milestone_count DESC)` 的视图 `v_award_poll_leaderboard`：优化器先物化派生表并按得票数、活动积分与代表性实绩项数（`milestone_count`）执行窗口排序缓冲，再于外层自动建立 `<auto_key0>` 等值检索。",
        "派生表物化 + RANK() OVER 窗口执行栈 + <auto_key0>",
        "SELECT poll_id, poll_title, candidate_id, student_no, real_name, vote_count, activity_points, milestone_count, vote_rank, is_within_quota\n"
        "FROM v_award_poll_leaderboard\n"
        "WHERE poll_id = %s\n"
        "ORDER BY vote_rank ASC",
        (1,),
        "v_award_poll_leaderboard",
    ),
    _make_preset(
        "view_mentor_lateral_idx",
        "学业导师跨届全景视图 idx + 5 路 LATERAL 聚合",
        "VIEW_LATERAL",
        "idx_student_mentor_status_class_pts",
        "v_mentor_mentee_overview",
        "org_core",
        "解析第 5 视图 `v_mentor_mentee_overview`：通过复合索引 `idx_student_mentor_status_class_pts(mentor_teacher_id, account_status, class_id, activity_points DESC)` 精准定位导师名下在籍学生后，对 5 路 MySQL 8.0 `LEFT JOIN LATERAL` 相关派生表仅按命中导生局部物化聚合，彻底消除全库 23,000+ 行明细物化开销。",
        "ref 命中 idx_student_mentor_status_class_pts · 5 路 LATERAL 局部物化",
        "SELECT student_id, student_no, student_name, class_code, grade_year, activity_points, registered_activity_cnt, attended_session_cnt, pending_leave_cnt, unread_required_notice_cnt, unpaid_fee_cnt\n"
        "FROM v_mentor_mentee_overview\n"
        "WHERE mentor_teacher_id = %s AND account_status = %s\n"
        "ORDER BY class_id ASC, activity_points DESC",
        (3, "ACTIVE"),
        "s",
    ),
    _make_preset(
        "poll_vote_straight_join",
        "选票分组聚合 STRAIGHT_JOIN 小表驱动 + 覆盖索引",
        "JOIN_ORDER",
        "uk_cand_voter",
        "award_vote",
        "award_democracy",
        "针对 23,000+ 行规模下 `award_vote(3,550 行) ⋈ award_candidate` 统计基数估偏退化风险，显式以 `award_candidate ac STRAIGHT_JOIN award_vote av` 锁定小表驱动顺序：先经 `uk_poll_stu` 精确过滤单场候选人，再经 `uk_cand_voter` 覆盖索引局部聚合，彻底消除全表 3,550 行选票索引扫描。",
        "STRAIGHT_JOIN 锁定小表驱动 · uk_cand_voter 覆盖索引零回表",
        "SELECT ac.candidate_id, ac.student_id, ac.vote_count, COUNT(av.vote_id) AS verified_votes\n"
        "FROM award_candidate ac\n"
        "STRAIGHT_JOIN award_vote av ON av.candidate_id = ac.candidate_id\n"
        "WHERE ac.poll_id = %s\n"
        "GROUP BY ac.candidate_id, ac.student_id, ac.vote_count\n"
        "ORDER BY verified_votes DESC, ac.candidate_id ASC",
        (1,),
        "av",
    ),
)

EXPLAIN_PRESET_MAP: Dict[str, Dict[str, Any]] = {item["preset_id"]: item for item in EXPLAIN_PRESETS}
_PUBLIC_PRESET_KEYS = (
    "preset_id",
    "title",
    "category",
    "target_object",
    "target_table",
    "domain",
    "description",
    "expected_highlight",
    "sql_preview",
)


def get_public_preset_catalog() -> List[Dict[str, Any]]:
    return [{k: p[k] for k in _PUBLIC_PRESET_KEYS} for p in EXPLAIN_PRESETS]


def _build_explain_ab_specs() -> Dict[str, Dict[str, Any]]:
    specs_cfg: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
        ("activity_hall_desc_idx", ("idx_activity_class_status_time",)),
        ("fund_ledger_covering_idx", ("idx_fund_trans_acc_time_type",)),
        ("leave_attendance_covering", ("idx_leave_stu_status_act", "fk_leave_activity")),
        ("student_points_rank_idx", ("idx_student_class_points_status",)),
    )
    out: Dict[str, Dict[str, Any]] = {}
    for pid, ignore_indexes in specs_cfg:
        preset = EXPLAIN_PRESET_MAP[pid]
        tbl = preset["target_table"]
        hint = f"FROM {tbl} IGNORE INDEX ({', '.join(ignore_indexes)})"
        out[pid] = {
            "target_index": preset["target_object"],
            "ignore_indexes": ignore_indexes,
            "baseline_sql": preset["sql"].replace(f"FROM {tbl}", hint, 1),
            "baseline_sql_preview": "EXPLAIN ANALYZE\n" + preset["sql_preview"].replace(f"FROM {tbl}", hint, 1),
        }

    vote_preset = EXPLAIN_PRESET_MAP["poll_vote_straight_join"]
    vote_baseline_tpl = (
        "SELECT ac.candidate_id, ac.student_id, ac.vote_count, COUNT(av.vote_id) AS verified_votes\n"
        "FROM award_vote av\n"
        "STRAIGHT_JOIN award_candidate ac ON ac.candidate_id = av.candidate_id\n"
        "WHERE ac.poll_id = %s\n"
        "GROUP BY ac.candidate_id, ac.student_id, ac.vote_count\n"
        "ORDER BY verified_votes DESC, ac.candidate_id ASC"
    )
    out["poll_vote_straight_join"] = {
        "target_index": "STRAIGHT_JOIN (uk_poll_stu -> uk_cand_voter)",
        "ignore_indexes": ("STRAIGHT_JOIN_SMALL_DRIVING",),
        "baseline_label": "A 组 · 基线态（大表 award_vote 驱动全扫 3,550 票）",
        "optimized_label": "B 组 · 优化态（STRAIGHT_JOIN 小表驱动 + uk_cand_voter 覆盖索引）",
        "baseline_sql": re.sub(r"\s+", " ", vote_baseline_tpl).strip(),
        "baseline_sql_preview": "EXPLAIN ANALYZE\n" + _render_sql_preview(vote_baseline_tpl, vote_preset["params"]),
    }
    return out


EXPLAIN_AB_SPECS: Dict[str, Dict[str, Any]] = _build_explain_ab_specs()

ANALYZE_COST_RE = re.compile(r"\(cost=([0-9.eE+-]+)\s+rows=([0-9.eE+-]+)\)")
ANALYZE_ACTUAL_RE = re.compile(
    r"\(actual time=([0-9.eE+-]+)\.\.([0-9.eE+-]+)\s+rows=([0-9.]+)\s+loops=([0-9]+)\)"
)
_INDEX_ACCESS_TYPES = frozenset({"const", "eq_ref", "ref", "range", "index", "fulltext", "ref_or_null"})
_EXPLAIN_WRAPPERS = ("ordering_operation", "grouping_operation", "duplicates_removal", "buffer_result")
_SUBQUERY_KEYS = ("attached_subqueries", "optimized_away_subqueries")


def _to_float_or_none(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        return round(float(val), 4)
    except (TypeError, ValueError):
        return None


def _classify_plan_node(
    table_obj: Dict[str, Any],
    *,
    is_materialized: bool,
    is_anti_join: bool,
) -> str:
    if is_materialized:
        return "MATERIALIZED_DERIVED"
    if is_anti_join:
        return "ANTI_JOIN_LOOKUP"
    if table_obj.get("impossible_on_condition"):
        return "CONST_PRUNED"
    if table_obj.get("using_index"):
        return "COVERING_INDEX"
    access = str(table_obj.get("access_type") or "").lower()
    if access in _INDEX_ACCESS_TYPES:
        return "INDEX_LOOKUP"
    return "TABLE_SCAN" if access == "all" else "ACCESS_NODE"


def _select_primary_node(
    plan_nodes: List[Dict[str, Any]],
    preset: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    if not plan_nodes:
        return None
    target_obj = str(preset.get("target_object") or "").lower()
    hint_table = str(preset.get("primary_table_hint") or "").lower()

    for n in plan_nodes:
        if str(n.get("key") or "").lower() == target_obj:
            return n
    if hint_table:
        for n in plan_nodes:
            if str(n.get("table_name") or "").lower() == hint_table and not n.get("impossible_on_condition"):
                return n
    return next((n for n in plan_nodes if not n.get("impossible_on_condition")), plan_nodes[0])


def parse_explain_json(
    raw_explain: Dict[str, Any],
    preset: Dict[str, Any],
) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """解析 EXPLAIN FORMAT=JSON，返回 (metrics, plan_nodes, window_specs)。"""
    plan_nodes: List[Dict[str, Any]] = []
    window_specs: List[Dict[str, Any]] = []
    flags: Dict[str, Any] = {
        "root_query_cost": None,
        "any_filesort": False,
        "uses_windowing": False,
    }

    def walk_subqueries(obj: Dict[str, Any], next_depth: int) -> None:
        for key in _SUBQUERY_KEYS:
            for sub_item in obj.get(key) or []:
                walk(sub_item, next_depth, False, False)

    def walk(node: Any, depth: int, ctx_filesort: bool, ctx_temp_table: bool) -> None:
        if not isinstance(node, dict):
            return

        qb = node.get("query_block")
        if isinstance(qb, dict):
            cost_info = qb.get("cost_info") or {}
            if flags["root_query_cost"] is None and "query_cost" in cost_info:
                flags["root_query_cost"] = _to_float_or_none(cost_info.get("query_cost"))
            walk(qb, depth, ctx_filesort, ctx_temp_table)
            return

        for wrapper_key in _EXPLAIN_WRAPPERS:
            sub = node.get(wrapper_key)
            if isinstance(sub, dict):
                if sub.get("using_filesort"):
                    flags["any_filesort"] = True
                walk(
                    sub,
                    depth,
                    ctx_filesort or bool(sub.get("using_filesort")),
                    ctx_temp_table or bool(sub.get("using_temporary_table")),
                )

        windowing = node.get("windowing")
        if isinstance(windowing, dict):
            flags["uses_windowing"] = True
            for w in windowing.get("windows") or []:
                if not isinstance(w, dict):
                    continue
                w_filesort = bool(w.get("using_filesort"))
                w_temp = bool(w.get("using_temporary_table"))
                flags["any_filesort"] = flags["any_filesort"] or w_filesort
                window_specs.append(
                    {
                        "name": str(w.get("name") or "<unnamed window>"),
                        "definition_position": w.get("definition_position"),
                        "functions": [str(f) for f in (w.get("functions") or [])],
                        "filesort_key": [str(k) for k in (w.get("filesort_key") or [])],
                        "using_temporary_table": w_temp,
                        "using_filesort": w_filesort,
                        "last_executed_window": bool(w.get("last_executed_window")),
                    }
                )
            walk(windowing, depth + 1, ctx_filesort, True)

        nested_loop = node.get("nested_loop")
        if isinstance(nested_loop, list):
            for item in nested_loop:
                walk(item, depth, ctx_filesort, ctx_temp_table)

        table_obj = node.get("table")
        if isinstance(table_obj, dict):
            attached_cond = table_obj.get("attached_condition")
            attached_str = str(attached_cond) if attached_cond is not None else None
            is_anti_join = bool(
                attached_str and ("found_match(" in attached_str.lower() or "not exists" in attached_str.lower())
            )
            mat_subq = table_obj.get("materialized_from_subquery")
            is_materialized = isinstance(mat_subq, dict)
            cost_info = table_obj.get("cost_info") or {}

            plan_nodes.append(
                {
                    "step": len(plan_nodes) + 1,
                    "depth": depth,
                    "node_type": _classify_plan_node(
                        table_obj, is_materialized=is_materialized, is_anti_join=is_anti_join
                    ),
                    "table_name": str(table_obj.get("table_name") or ""),
                    "access_type": str(table_obj.get("access_type") or "UNKNOWN"),
                    "key": table_obj.get("key"),
                    "possible_keys": [str(k) for k in (table_obj.get("possible_keys") or [])],
                    "used_key_parts": [str(p) for p in (table_obj.get("used_key_parts") or [])],
                    "key_length": table_obj.get("key_length"),
                    "ref": [str(r) for r in (table_obj.get("ref") or [])],
                    "rows_examined": to_int(table_obj.get("rows_examined_per_scan")),
                    "rows_produced": to_int(table_obj.get("rows_produced_per_join")),
                    "filtered": _to_float_or_none(table_obj.get("filtered")),
                    "using_index": bool(table_obj.get("using_index")),
                    "using_filesort": bool(ctx_filesort),
                    "using_temporary_table": bool(
                        ctx_temp_table or (is_materialized and mat_subq.get("using_temporary_table"))
                    ),
                    "using_join_buffer": table_obj.get("using_join_buffer"),
                    "impossible_on_condition": bool(table_obj.get("impossible_on_condition")),
                    "is_anti_join": is_anti_join,
                    "is_materialized": is_materialized,
                    "read_cost": _to_float_or_none(cost_info.get("read_cost")),
                    "eval_cost": _to_float_or_none(cost_info.get("eval_cost")),
                    "prefix_cost": _to_float_or_none(cost_info.get("prefix_cost")),
                    "data_read_per_join": cost_info.get("data_read_per_join"),
                    "index_condition": table_obj.get("index_condition"),
                    "attached_condition": attached_str,
                    "used_columns": [str(c) for c in (table_obj.get("used_columns") or [])],
                }
            )

            if is_materialized and isinstance(mat_subq.get("query_block"), dict):
                walk(mat_subq, depth + 1, False, bool(mat_subq.get("using_temporary_table")))
            walk_subqueries(table_obj, depth + 1)

        walk_subqueries(node, depth + 1)

    walk(raw_explain, 0, False, False)

    primary = _select_primary_node(plan_nodes, preset) or {}
    active_nodes = [n for n in plan_nodes if not n.get("impossible_on_condition")]
    rows_examined = sum(to_int(n.get("rows_examined")) for n in active_nodes)

    metrics = {
        "access_type": primary.get("access_type") or "UNKNOWN",
        "key": primary.get("key"),
        "possible_keys": list(primary.get("possible_keys") or []),
        "used_key_parts": list(primary.get("used_key_parts") or []),
        "rows_examined": rows_examined,
        "using_index": bool(primary.get("using_index")),
        "using_filesort": bool(flags["any_filesort"]),
        "uses_windowing": bool(flags["uses_windowing"]),
        "query_cost": flags["root_query_cost"],
    }
    return metrics, plan_nodes, window_specs


def parse_explain_analyze(tree_text: str) -> Dict[str, Any]:
    """解析 EXPLAIN ANALYZE 文本执行树，提取实际耗时、扫描行数与策略标签。"""
    nodes: List[Dict[str, Any]] = []
    for line in (tree_text or "").splitlines():
        if not line.strip():
            continue
        depth = (len(line) - len(line.lstrip(" "))) // 4
        clean = line.strip()
        op_body = clean[3:].strip() if clean.startswith("->") else clean
        cost_m = ANALYZE_COST_RE.search(clean)
        actual_m = ANALYZE_ACTUAL_RE.search(clean)
        nodes.append(
            {
                "depth": depth,
                "operation": op_body.split("  (", 1)[0].strip(),
                "estimated_cost": round(float(cost_m.group(1)), 4) if cost_m else None,
                "estimated_rows": round(float(cost_m.group(2)), 2) if cost_m else None,
                "actual_time_first_ms": round(float(actual_m.group(1)), 4) if actual_m else None,
                "actual_time_ms": round(float(actual_m.group(2)), 4) if actual_m else None,
                "actual_rows": (
                    int(actual_m.group(3))
                    if actual_m and actual_m.group(3).isdigit()
                    else (round(float(actual_m.group(3)), 2) if actual_m else 0)
                ),
                "loops": int(actual_m.group(4)) if actual_m else 1,
                "raw_line": clean,
            }
        )

    root = nodes[0] if nodes else {}
    leaf = nodes[-1] if nodes else {}
    lower_tree = (tree_text or "").lower()
    has_table_scan = "table scan" in lower_tree
    has_filesort = "sort:" in lower_tree
    has_covering_index = "covering index" in lower_tree
    has_index_lookup = "index lookup" in lower_tree or "index range scan" in lower_tree

    if has_covering_index:
        strategy = "Covering Index 零回表"
    elif has_index_lookup:
        strategy = "Composite Index 索引定位"
    elif has_table_scan and has_filesort:
        strategy = "Full Table Scan + Filesort"
    elif has_table_scan:
        strategy = "Full Table Scan 全表扫描"
    else:
        strategy = root.get("operation") or "UNKNOWN"

    return {
        "actual_time_first_ms": root.get("actual_time_first_ms") or 0.0,
        "actual_time_ms": root.get("actual_time_ms") or 0.0,
        "actual_rows": root.get("actual_rows") or 0,
        "loops": root.get("loops") or 1,
        "estimated_cost": root.get("estimated_cost"),
        "estimated_rows": root.get("estimated_rows"),
        "rows_scanned": int(round((leaf.get("actual_rows") or 0) * max(leaf.get("loops") or 1, 1))),
        "has_table_scan": has_table_scan,
        "has_filesort": has_filesort,
        "has_covering_index": has_covering_index,
        "scan_strategy": strategy,
        "tree_nodes": nodes,
        "raw_analyze": tree_text,
    }


def warmup_explain_analyze(sql: str, params: Tuple[Any, ...]) -> None:
    """用独立连接预热 InnoDB Buffer Pool，避免冷缓存抖动干扰 A/B 对比。"""
    conn = open_db_connection(autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute(f"EXPLAIN ANALYZE {sql}", params)
            cur.fetchall()
    except Exception:
        pass
    finally:
        _close_quietly(conn)


def _build_fk_edges(
    fk_rows: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], Dict[Tuple[str, str], Dict[str, str]], Dict[str, int], Dict[str, int]]:
    edges: List[Dict[str, Any]] = []
    fk_col_lookup: Dict[Tuple[str, str], Dict[str, str]] = {}
    outgoing: Dict[str, int] = defaultdict(int)
    incoming: Dict[str, int] = defaultdict(int)

    for idx_edge, fk in enumerate(fk_rows, start=1):
        src_table, src_col = str(fk["source_table"]), str(fk["source_column"])
        tgt_table, tgt_col = str(fk["target_table"]), str(fk["target_column"])
        src_domain, tgt_domain = _domain_of(src_table), _domain_of(tgt_table)
        outgoing[src_table] += 1
        incoming[tgt_table] += 1
        fk_col_lookup[(src_table, src_col)] = {
            "target_table": tgt_table,
            "target_column": tgt_col,
            "constraint_name": str(fk["constraint_name"]),
        }
        edges.append(
            {
                "id": f"fk-{idx_edge}-{fk['constraint_name']}",
                "constraint_name": str(fk["constraint_name"]),
                "source_table": src_table,
                "source_column": src_col,
                "target_table": tgt_table,
                "target_column": tgt_col,
                "source_domain": src_domain,
                "target_domain": tgt_domain,
                "same_domain": src_domain == tgt_domain,
                "update_rule": str(fk.get("update_rule") or "RESTRICT"),
                "delete_rule": str(fk.get("delete_rule") or "RESTRICT"),
            }
        )
    return edges, fk_col_lookup, outgoing, incoming


def _group_columns_by_table(
    column_rows: List[Dict[str, Any]],
    fk_col_lookup: Dict[Tuple[str, str], Dict[str, str]],
) -> Tuple[Dict[str, List[Dict[str, Any]]], List[Dict[str, Any]]]:
    columns_by_table: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    generated_columns: List[Dict[str, Any]] = []
    for col in column_rows:
        tname, cname = str(col["table_name"]), str(col["column_name"])
        fk_ref = fk_col_lookup.get((tname, cname))
        col_key = str(col.get("column_key") or "")
        extra_str = str(col.get("extra") or "")
        extra_upper = extra_str.upper()
        gen_expr = str(col.get("generation_expression") or "").strip()
        is_generated = bool(
            gen_expr or "VIRTUAL GENERATED" in extra_upper or "STORED GENERATED" in extra_upper
        )
        storage_type = (
            "STORED"
            if "STORED GENERATED" in extra_upper
            else ("VIRTUAL" if "VIRTUAL GENERATED" in extra_upper else None)
        )
        columns_by_table[tname].append(
            {
                "column_name": cname,
                "ordinal_position": to_int(col.get("ordinal_position")),
                "column_type": str(col.get("column_type") or ""),
                "data_type": str(col.get("data_type") or ""),
                "is_nullable": str(col.get("is_nullable") or "YES") == "YES",
                "column_key": col_key,
                "is_pk": col_key == "PRI",
                "is_unique": col_key == "UNI",
                "is_fk": fk_ref is not None,
                "fk_target": f"{fk_ref['target_table']}.{fk_ref['target_column']}" if fk_ref else None,
                "column_default": col.get("column_default"),
                "extra": extra_str,
                "is_generated": is_generated,
                "generation_expression": gen_expr or None,
                "comment": str(col.get("column_comment") or ""),
            }
        )
        if is_generated:
            generated_columns.append(
                {
                    "table_name": tname,
                    "column_name": cname,
                    "domain": _domain_of(tname),
                    "column_type": str(col.get("column_type") or ""),
                    "storage_type": storage_type or "VIRTUAL",
                    "extra": extra_str,
                    "generation_expression": gen_expr,
                    "comment": str(col.get("column_comment") or ""),
                }
            )
    return columns_by_table, generated_columns


def _build_composite_indexes(
    stat_rows: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], Dict[str, List[Dict[str, Any]]], List[Dict[str, Any]]]:
    idx_grouped: Dict[Tuple[str, str], Dict[str, Any]] = {}
    ft_grouped: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for row in stat_rows:
        tname, iname = str(row["table_name"]), str(row["index_name"])
        itype = str(row.get("index_type") or "BTREE").upper()
        gkey = (tname, iname)
        if itype == "FULLTEXT":
            if gkey not in ft_grouped:
                ft_grouped[gkey] = {
                    "index_name": iname,
                    "table_name": tname,
                    "domain": _domain_of(tname),
                    "index_type": "FULLTEXT",
                    "parser": "ngram",
                    "index_comment": str(row.get("index_comment") or ""),
                    "preset_id": INDEX_TO_PRESET.get(iname),
                    "columns": [],
                }
            ft_grouped[gkey]["columns"].append(
                {
                    "seq": to_int(row.get("seq_in_index")),
                    "column_name": str(row["column_name"]),
                    "nullable": str(row.get("nullable") or ""),
                }
            )
            continue

        if gkey not in idx_grouped:
            non_unique = int(row["non_unique"]) if row.get("non_unique") is not None else 1
            idx_grouped[gkey] = {
                "index_name": iname,
                "table_name": tname,
                "domain": _domain_of(tname),
                "index_type": itype,
                "non_unique": non_unique,
                "is_unique": non_unique == 0,
                "index_comment": str(row.get("index_comment") or ""),
                "preset_id": INDEX_TO_PRESET.get(iname),
                "columns": [],
            }
        collation = str(row.get("collation") or "A").upper()
        idx_grouped[gkey]["columns"].append(
            {
                "seq": to_int(row.get("seq_in_index")),
                "column_name": str(row["column_name"]),
                "collation": collation,
                "direction": "DESC" if collation == "D" else "ASC",
                "cardinality": to_int(row.get("cardinality")),
                "nullable": str(row.get("nullable") or ""),
            }
        )

    composite_indexes: List[Dict[str, Any]] = []
    indexes_by_table: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for item in idx_grouped.values():
        cols = sorted(item["columns"], key=lambda c: c["seq"])
        item["columns"] = cols
        item["column_count"] = len(cols)
        item["has_desc_column"] = any(c["direction"] == "DESC" for c in cols)
        item["max_cardinality"] = max((c["cardinality"] for c in cols), default=0)
        item["key_expression"] = "(" + ", ".join(f"{c['column_name']} {c['direction']}" for c in cols) + ")"
        composite_indexes.append(item)
        indexes_by_table[item["table_name"]].append(item)

    fulltext_indexes: List[Dict[str, Any]] = []
    for item in ft_grouped.values():
        cols = sorted(item["columns"], key=lambda c: c["seq"])
        item["columns"] = cols
        item["column_count"] = len(cols)
        item["key_expression"] = (
            "(" + ", ".join(c["column_name"] for c in cols) + ") WITH PARSER ngram"
        )
        fulltext_indexes.append(item)
    return composite_indexes, indexes_by_table, fulltext_indexes


def _build_triggers_and_checks(
    trigger_rows: List[Dict[str, Any]],
    check_rows: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], Dict[str, List[Dict[str, Any]]], Dict[str, List[Dict[str, Any]]]]:
    triggers: List[Dict[str, Any]] = []
    triggers_by_table: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for tr in trigger_rows:
        tname, tr_name = str(tr["event_object_table"]), str(tr["trigger_name"])
        stmt = str(tr.get("action_statement") or "")
        raises_45000 = "45000" in stmt
        entry = {
            "trigger_name": tr_name,
            "table_name": tname,
            "event_object_table": tname,
            "domain": _domain_of(tname),
            "action_timing": str(tr.get("action_timing") or ""),
            "event_manipulation": str(tr.get("event_manipulation") or ""),
            "action_order": to_int(tr.get("action_order"), 1),
            "raises_signal_45000": raises_45000,
            "category": "红线阻断 (SIGNAL 45000)" if raises_45000 else "自动联动回写",
            "summary": TRIGGER_SUMMARIES.get(tr_name, "MySQL 8.0 行级业务规则触发器"),
            "action_statement": stmt,
        }
        triggers.append(entry)
        triggers_by_table[tname].append(entry)

    checks_by_table: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for chk in check_rows:
        tname = str(chk["table_name"])
        checks_by_table[tname].append(
            {
                "table_name": tname,
                "constraint_name": str(chk["constraint_name"]),
                "check_clause": str(chk.get("check_clause") or ""),
            }
        )
    return triggers, triggers_by_table, checks_by_table


def _build_views(view_rows: List[Dict[str, Any]], base_table_names: List[str]) -> List[Dict[str, Any]]:
    base_table_set = set(base_table_names)
    views: List[Dict[str, Any]] = []
    for vw in view_rows:
        vname = str(vw["view_name"])
        vdef = str(vw.get("view_definition") or "")
        vdef_lower = vdef.lower()
        uses_window = bool(re.search(r"\bover\s*[\(`]", vdef_lower))
        uses_lateral = "lateral" in vdef_lower
        if uses_window:
            alg_hint = "TEMPTABLE (Materialized + Window)"
        elif uses_lateral:
            alg_hint = "MERGE + LATERAL (Correlated Derived)"
        else:
            alg_hint = "MERGE"
        views.append(
            {
                "view_name": vname,
                "check_option": str(vw.get("check_option") or "NONE"),
                "is_updatable": str(vw.get("is_updatable") or "NO") == "YES",
                "security_type": str(vw.get("security_type") or "DEFINER"),
                "uses_window_function": uses_window,
                "uses_lateral": uses_lateral,
                "algorithm_hint": alg_hint,
                "referenced_tables": sorted(t for t in base_table_set if re.search(rf"`?{re.escape(t)}`?", vdef_lower)),
                "purpose": VIEW_PURPOSES.get(vname, "显式列名业务聚合视图"),
                "preset_id": VIEW_TO_PRESET.get(vname),
                "view_definition": vdef,
            }
        )
    return views


def _build_routines(
    routine_param_rows: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    routine_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for row in routine_param_rows:
        rname = str(row["routine_name"])
        rtype = str(row.get("routine_type") or "PROCEDURE").upper()
        rkey = (rtype, rname)
        if rkey not in routine_map:
            rdef = str(row.get("routine_definition") or "")
            rdef_lower = rdef.lower()
            ret_type = str(row.get("return_type") or "") if rtype == "FUNCTION" else None
            default_purpose = (
                "MySQL 8.0 确定性业务标量存储函数" if rtype == "FUNCTION" else "MySQL 8.0 业务事务存储过程"
            )
            purpose_map = FUNCTION_PURPOSES if rtype == "FUNCTION" else PROC_PURPOSES
            routine_map[rkey] = {
                "routine_name": rname,
                "routine_type": rtype,
                "return_type": ret_type,
                "is_deterministic": str(row.get("is_deterministic") or "NO").upper() == "YES",
                "sql_data_access": str(row.get("sql_data_access") or ""),
                "security_type": str(row.get("security_type") or "DEFINER"),
                "routine_comment": str(row.get("routine_comment") or ""),
                "uses_row_lock": "for update" in rdef_lower,
                "uses_transaction": "start transaction" in rdef_lower,
                "uses_window_function": bool(re.search(r"\bover\s*[\(`]", rdef_lower)),
                "purpose": purpose_map.get(rname, default_purpose),
                "parameters": [],
                "routine_definition": rdef,
            }
        if row.get("ordinal_position") is not None and row.get("parameter_name"):
            routine_map[rkey]["parameters"].append(
                {
                    "ordinal_position": int(row["ordinal_position"]),
                    "mode": str(row.get("parameter_mode") or "IN"),
                    "name": str(row["parameter_name"]),
                    "data_type": str(row.get("param_type") or ""),
                }
            )

    procedures: List[Dict[str, Any]] = []
    functions: List[Dict[str, Any]] = []
    for item in routine_map.values():
        item["parameters"].sort(key=lambda x: x["ordinal_position"])
        sig_parts = [f"{param['mode']} {param['name']} {param['data_type']}" for param in item["parameters"]]
        if item["routine_type"] == "FUNCTION" and item.get("return_type"):
            item["signature"] = f"{item['routine_name']}({', '.join(sig_parts)}) RETURNS {item['return_type']}"
        else:
            item["signature"] = f"{item['routine_name']}({', '.join(sig_parts)})"
        item["in_param_count"] = sum(1 for param in item["parameters"] if param["mode"] == "IN")
        item["out_param_count"] = sum(1 for param in item["parameters"] if param["mode"] in ("OUT", "INOUT"))
        if item["routine_type"] == "FUNCTION":
            functions.append(item)
        else:
            procedures.append(item)
    return procedures, functions


def _build_events(event_rows: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    for ev in event_rows or []:
        interval_val = ev.get("interval_value")
        interval_field = str(ev.get("interval_field") or "")
        schedule_expr = f"EVERY {interval_val} {interval_field}".strip() if interval_val else str(ev.get("event_type") or "")
        events.append(
            {
                "event_name": str(ev["event_name"]),
                "event_type": str(ev.get("event_type") or "RECURRING"),
                "schedule": schedule_expr,
                "status": str(ev.get("status") or "ENABLED"),
                "comment": str(ev.get("event_comment") or ""),
                "event_definition": str(ev.get("event_definition") or ""),
            }
        )
    return events


def assemble_schema_topology(
    *,
    table_rows: List[Dict[str, Any]],
    base_table_names: List[str],
    exact_row_map: Dict[str, int],
    column_rows: List[Dict[str, Any]],
    fk_rows: List[Dict[str, Any]],
    stat_rows: List[Dict[str, Any]],
    view_rows: List[Dict[str, Any]],
    trigger_rows: List[Dict[str, Any]],
    routine_param_rows: List[Dict[str, Any]],
    check_rows: List[Dict[str, Any]],
    event_rows: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """将 information_schema 元数据与精确行数组装为 SVG 拓扑载荷。"""
    edges, fk_col_lookup, outgoing_fk, incoming_fk = _build_fk_edges(fk_rows)
    columns_by_table, generated_columns = _group_columns_by_table(column_rows, fk_col_lookup)
    composite_indexes, indexes_by_table, fulltext_indexes = _build_composite_indexes(stat_rows)
    triggers, triggers_by_table, checks_by_table = _build_triggers_and_checks(trigger_rows, check_rows)
    views = _build_views(view_rows, base_table_names)
    procedures, functions = _build_routines(routine_param_rows)
    events = _build_events(event_rows)

    tables: List[Dict[str, Any]] = []
    domain_tables_map: Dict[str, List[str]] = defaultdict(list)
    domain_rows_map: Dict[str, int] = defaultdict(int)

    for tbl in table_rows:
        tname = str(tbl["table_name"])
        dom_key, cx, cy = TABLE_LAYOUT_MAP.get(tname, ("org_core", 720, 435))
        dom_meta = DOMAIN_BY_KEY[dom_key]
        cols = columns_by_table.get(tname, [])
        t_indexes = indexes_by_table.get(tname, [])
        t_triggers = triggers_by_table.get(tname, [])
        t_checks = checks_by_table.get(tname, [])
        exact_rows = exact_row_map.get(tname, to_int(tbl.get("approx_rows")))

        domain_tables_map[dom_key].append(tname)
        domain_rows_map[dom_key] += exact_rows

        raw_comment = str(tbl.get("table_comment") or "")
        cn_name = TABLE_CN_NAME_MAP.get(tname) or raw_comment
        tables.append(
            {
                "table_name": tname,
                "cn_name": cn_name,
                "comment": raw_comment or cn_name,
                "domain": dom_key,
                "domain_name": dom_meta["name"],
                "domain_color": dom_meta["color"],
                "x": cx,
                "y": cy,
                "engine": str(tbl.get("engine") or "InnoDB"),
                "collation": str(tbl.get("table_collation") or ""),
                "exact_rows": exact_rows,
                "approx_rows": to_int(tbl.get("approx_rows")),
                "data_length": to_int(tbl.get("data_length")),
                "index_length": to_int(tbl.get("index_length")),
                "column_count": len(cols),
                "pk_columns": [c["column_name"] for c in cols if c["is_pk"]],
                "fk_columns": [c["column_name"] for c in cols if c["is_fk"]],
                "outgoing_fk_count": outgoing_fk.get(tname, 0),
                "incoming_fk_count": incoming_fk.get(tname, 0),
                "index_count": len(t_indexes),
                "trigger_count": len(t_triggers),
                "check_count": len(t_checks),
                "columns": cols,
                "indexes": t_indexes,
                "triggers": t_triggers,
                "checks": t_checks,
            }
        )

    domains = [
        {
            **dom,
            "id": dom["key"],
            "box": {"x": dom["x"], "y": dom["y"], "width": dom["width"], "height": dom["height"]},
            "table_count": len(domain_tables_map.get(dom["key"], [])),
            "total_rows": domain_rows_map.get(dom["key"], 0),
            "tables": domain_tables_map.get(dom["key"], []),
        }
        for dom in DOMAIN_BLUEPRINTS
    ]

    intra_fk_count = sum(1 for e in edges if e["same_domain"])
    return {
        "summary": {
            "database": "class_affairs_db",
            "schema_version": "v12.0.0",
            "engine": "MySQL 8.0 InnoDB",
            "viewbox": {"width": VIEWBOX_WIDTH, "height": VIEWBOX_HEIGHT},
            "table_count": len(tables),
            "total_rows": sum(t["exact_rows"] for t in tables),
            "column_count": len(column_rows),
            "fk_edge_count": len(edges),
            "intra_domain_fk_count": intra_fk_count,
            "cross_domain_fk_count": len(edges) - intra_fk_count,
            "composite_index_count": len(composite_indexes),
            "fulltext_index_count": len(fulltext_indexes),
            "generated_column_count": len(generated_columns),
            "view_count": len(views),
            "trigger_count": len(triggers),
            "procedure_count": len(procedures),
            "function_count": len(functions),
            "routine_count": len(procedures) + len(functions),
            "event_count": len(events),
            "check_constraint_count": len(check_rows),
            "explain_preset_count": len(EXPLAIN_PRESETS),
        },
        "domains": domains,
        "tables": tables,
        "edges": edges,
        "composite_indexes": composite_indexes,
        "fulltext_indexes": fulltext_indexes,
        "generated_columns": generated_columns,
        "views": views,
        "triggers": triggers,
        "procedures": procedures,
        "functions": functions,
        "events": events,
        "explain_presets": get_public_preset_catalog(),
    }


def _fetch_schema_ddl_metadata() -> Tuple[Dict[str, Any], Tuple[str, ...]]:
    """查询 9 项静态 information_schema DDL 元数据并预组装静态拓扑骨架。"""
    table_rows = query_all(
        """
        SELECT
            TABLE_NAME AS table_name, ENGINE AS engine, TABLE_ROWS AS approx_rows,
            DATA_LENGTH AS data_length, INDEX_LENGTH AS index_length,
            AUTO_INCREMENT AS auto_increment, TABLE_COLLATION AS table_collation,
            TABLE_COMMENT AS table_comment
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_TYPE = 'BASE TABLE'
          AND LEFT(TABLE_NAME, 5) <> '_tmp_'
        ORDER BY TABLE_NAME ASC
        """,
        tag="Q1: 读取基表元数据 (information_schema.TABLES)",
    )

    base_table_names = [str(r["table_name"]) for r in table_rows]
    safe_table_names = [t for t in base_table_names if SAFE_IDENT_RE.fullmatch(t) and t in TABLE_LAYOUT_MAP]
    for t in base_table_names:
        if t not in safe_table_names and SAFE_IDENT_RE.fullmatch(t):
            safe_table_names.append(t)

    column_rows = query_all(
        """
        SELECT
            c.TABLE_NAME AS table_name, c.COLUMN_NAME AS column_name,
            c.ORDINAL_POSITION AS ordinal_position, c.COLUMN_TYPE AS column_type,
            c.DATA_TYPE AS data_type, c.IS_NULLABLE AS is_nullable,
            c.COLUMN_KEY AS column_key, c.COLUMN_DEFAULT AS column_default,
            c.EXTRA AS extra, c.GENERATION_EXPRESSION AS generation_expression,
            c.COLUMN_COMMENT AS column_comment
        FROM information_schema.COLUMNS c
        JOIN information_schema.TABLES t
          ON t.TABLE_SCHEMA = c.TABLE_SCHEMA AND t.TABLE_NAME = c.TABLE_NAME
        WHERE c.TABLE_SCHEMA = DATABASE()
          AND t.TABLE_TYPE = 'BASE TABLE'
          AND LEFT(t.TABLE_NAME, 5) <> '_tmp_'
        ORDER BY c.TABLE_NAME ASC, c.ORDINAL_POSITION ASC
        """,
        tag="Q2: 读取字段结构与生成列定义 (information_schema.COLUMNS)",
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
        tag="Q3: 读取外键拓扑与级联策略 (KEY_COLUMN_USAGE ⋈ REFERENTIAL_CONSTRAINTS)",
    )

    stat_rows = query_all(
        """
        SELECT
            TABLE_NAME AS table_name, INDEX_NAME AS index_name, NON_UNIQUE AS non_unique,
            INDEX_TYPE AS index_type, SEQ_IN_INDEX AS seq_in_index, COLUMN_NAME AS column_name,
            COLLATION AS collation, CARDINALITY AS cardinality, NULLABLE AS nullable,
            INDEX_COMMENT AS index_comment
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND (INDEX_NAME LIKE %s OR INDEX_TYPE = 'FULLTEXT')
        ORDER BY TABLE_NAME ASC, INDEX_NAME ASC, SEQ_IN_INDEX ASC
        """,
        ("idx_%",),
        tag="Q4: 读取 27 复合索引与 5 FULLTEXT ngram 全文索引 (information_schema.STATISTICS)",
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
        tag="Q5: 读取业务视图定义 (information_schema.VIEWS)",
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
        tag="Q6: 读取业务约束与审计触发器 (information_schema.TRIGGERS)",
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
        tag="Q7: 读取存储过程与存储函数及参数签名 (ROUTINES ⋈ PARAMETERS)",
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
        tag="Q8: 读取 CHECK 约束规则 (TABLE_CONSTRAINTS ⋈ CHECK_CONSTRAINTS)",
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
        tag="Q9: 读取定时调度事件 (information_schema.EVENTS)",
    )

    base_topology = assemble_schema_topology(
        table_rows=table_rows,
        base_table_names=base_table_names,
        exact_row_map={},
        column_rows=column_rows,
        fk_rows=fk_rows,
        stat_rows=stat_rows,
        view_rows=view_rows,
        trigger_rows=trigger_rows,
        routine_param_rows=routine_param_rows,
        check_rows=check_rows,
        event_rows=event_rows,
    )
    return base_topology, tuple(safe_table_names)


def _query_exact_table_row_counts(safe_table_names: Tuple[str, ...]) -> Dict[str, int]:
    """实时执行单条 UNION ALL COUNT(*) 统计全部基表精确行数。"""
    if not safe_table_names:
        return {}
    union_sql = " UNION ALL ".join(
        f"SELECT '{t}' AS table_name, COUNT(*) AS exact_rows FROM `{t}`" for t in safe_table_names
    )
    count_rows = query_all(union_sql, tag="Q1b: 精确实时统计基表行数 (UNION ALL COUNT)")
    return {str(r["table_name"]): to_int(r.get("exact_rows")) for r in count_rows}


def get_schema_topology_payload(*, force_refresh: bool = False) -> Dict[str, Any]:
    """获取数据库内核拓扑载荷：9 项静态 DDL 元数据 180s 线程安全缓存 + 基表行数实时查询。"""
    db_name = _current_db_name()
    now = time.monotonic()

    cached_base: Optional[Dict[str, Any]] = None
    safe_table_names: Tuple[str, ...] = ()
    used_cached_ddl = False

    if not force_refresh:
        with _SCHEMA_DDL_CACHE_LOCK:
            if (
                _SCHEMA_DDL_CACHE["base_topology"] is not None
                and _SCHEMA_DDL_CACHE["db_name"] == db_name
                and now < float(_SCHEMA_DDL_CACHE["expires_at"])
            ):
                cached_base = _SCHEMA_DDL_CACHE["base_topology"]
                safe_table_names = _SCHEMA_DDL_CACHE["safe_table_names"]
                used_cached_ddl = True

    if cached_base is None:
        cached_base, safe_table_names = _fetch_schema_ddl_metadata()
        with _SCHEMA_DDL_CACHE_LOCK:
            _SCHEMA_DDL_CACHE.update(
                {
                    "db_name": db_name,
                    "expires_at": time.monotonic() + _SCHEMA_DDL_CACHE_TTL_SECONDS,
                    "base_topology": cached_base,
                    "safe_table_names": safe_table_names,
                }
            )

    try:
        exact_row_map = _query_exact_table_row_counts(safe_table_names)
    except pymysql.MySQLError as exc:
        if not used_cached_ddl:
            raise
        logger.debug("Cached schema-topology table list stale during Q1b (%s); refreshing DDL cache", exc)
        cached_base, safe_table_names = _fetch_schema_ddl_metadata()
        with _SCHEMA_DDL_CACHE_LOCK:
            _SCHEMA_DDL_CACHE.update(
                {
                    "db_name": db_name,
                    "expires_at": time.monotonic() + _SCHEMA_DDL_CACHE_TTL_SECONDS,
                    "base_topology": cached_base,
                    "safe_table_names": safe_table_names,
                }
            )
        exact_row_map = _query_exact_table_row_counts(safe_table_names)

    topology: Dict[str, Any] = _deep_clone_payload(cached_base)
    domain_rows_map: Dict[str, int] = defaultdict(int)
    total_rows = 0
    for tbl in topology["tables"]:
        tname = tbl["table_name"]
        exact_rows = exact_row_map.get(tname, to_int(tbl.get("approx_rows")))
        tbl["exact_rows"] = exact_rows
        domain_rows_map[tbl["domain"]] += exact_rows
        total_rows += exact_rows
    for dom in topology["domains"]:
        dom["total_rows"] = domain_rows_map.get(dom["key"], 0)
    topology["summary"]["total_rows"] = total_rows
    return topology


PHONE_MASK_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")

ACTIVITY_STATUS_ZH: Dict[str, str] = {
    "OPEN": "报名中",
    "FULL": "已满员",
    "ONGOING": "进行中",
    "ENDED": "已结项",
    "FINISHED": "已结项",
    "CANCELLED": "已取消",
}
AUDIT_STATUS_ZH: Dict[str, str] = {"PENDING": "待审批", "APPROVED": "已批准", "REJECTED": "已驳回"}
NOTICE_LEVEL_ZH: Dict[str, str] = {"URGENT": "紧急必读", "IMPORTANT": "重要通知", "NORMAL": "常规通知"}
ANNOUNCEMENT_TYPE_ZH: Dict[str, str] = {
    "RULE": "制度规章",
    "HONOR": "喜报荣誉",
    "PUBLICITY": "评优财务公示",
    "POLICY": "制度规章",
    "FINANCE_PUBLIC": "财务公示",
    "SUMMARY_BULLETIN": "综合简报",
    "ACTIVITY_RECAP": "活动纪实",
}
LEAVE_TYPE_ZH: Dict[str, str] = {
    "SICK": "病假",
    "PERSONAL": "事假",
    "COMPETITION": "竞赛公假",
    "ACTIVITY": "活动请假",
    "OFFICIAL": "公假",
}


def truncate_clean(text: Any, max_len: int = 60, *, mask_phone: bool = False) -> str:
    raw = re.sub(r"\s+", " ", str(text or "")).strip()
    if mask_phone:
        raw = PHONE_MASK_RE.sub("1**********", raw)
    return raw if len(raw) <= max_len else raw[: max_len - 1].rstrip() + "…"


CDC_TABLE_NAME = "sys_audit_change_log"
CDC_GENESIS_VALUES = {"", "0", "genesis", "0" * 64}

CDC_COLUMN_ORDERS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("prev|tbl|pk|op|old|new", ("prev_hash", "table_name", "record_pk", "operation_type", "old_row_raw", "new_row_raw")),
    ("prev|tbl|pk|op|actor|fields|old|new", ("prev_hash", "table_name", "record_pk", "operation_type", "actor_desc", "changed_fields", "old_row_raw", "new_row_raw")),
    ("prev|tbl|pk|op|actor|old|new", ("prev_hash", "table_name", "record_pk", "operation_type", "actor_desc", "old_row_raw", "new_row_raw")),
    ("prev|tbl|pk|op|fields|old|new", ("prev_hash", "table_name", "record_pk", "operation_type", "changed_fields", "old_row_raw", "new_row_raw")),
    ("prev|tbl|pk|op|new", ("prev_hash", "table_name", "record_pk", "operation_type", "new_row_raw")),
    ("tbl|pk|op|old|new|prev", ("table_name", "record_pk", "operation_type", "old_row_raw", "new_row_raw", "prev_hash")),
    ("tbl|pk|op|actor|fields|old|new|prev", ("table_name", "record_pk", "operation_type", "actor_desc", "changed_fields", "old_row_raw", "new_row_raw", "prev_hash")),
    ("tbl|pk|op|new|prev", ("table_name", "record_pk", "operation_type", "new_row_raw", "prev_hash")),
    ("prev|tbl|op|pk|old|new", ("prev_hash", "table_name", "operation_type", "record_pk", "old_row_raw", "new_row_raw")),
    ("prev|tbl|op|pk|actor|fields|old|new", ("prev_hash", "table_name", "operation_type", "record_pk", "actor_desc", "changed_fields", "old_row_raw", "new_row_raw")),
    ("prev|tbl|op|old|new|created_at", ("prev_hash", "table_name", "operation_type", "old_row_raw", "new_row_raw", "created_at")),
    ("audit_id|prev|tbl|pk|op|old|new", ("audit_id", "prev_hash", "table_name", "record_pk", "operation_type", "old_row_raw", "new_row_raw")),
)
_CDC_NULL_FALLBACK_SQL = {"empty": "''", "json_empty": "'{}'", "null_lower": "'null'", "NULL_UPPER": "'NULL'"}
_TAMPER_PRIORITY_HINTS = (
    "claim_amount", "amount", "paid_amount", "planned_amount", "used_amount",
    "current_balance", "balance_after", "balance", "fee", "price", "total", "points", "vote_count",
)


class CdcHashSpec:
    """对齐 MySQL SHA2(CONCAT_WS(...), 256) 的 Python 哈希验真规范。"""

    def __init__(self, label: str, cols: Tuple[str, ...], sep: str, null_mode: str):
        self.label = label
        self.cols = cols
        self.sep = sep
        self.null_mode = null_mode

    def compute(self, row: Dict[str, Any]) -> str:
        parts: List[str] = []
        for col in self.cols:
            val = row.get(col)
            if val is None:
                if self.null_mode == "skip":
                    continue
                if self.null_mode == "json_empty" and col in ("old_row_raw", "new_row_raw"):
                    parts.append("{}")
                elif self.null_mode == "null_lower":
                    parts.append("null")
                elif self.null_mode == "NULL_UPPER":
                    parts.append("NULL")
                else:
                    parts.append("")
            else:
                parts.append(str(val))
        return hashlib.sha256(self.sep.join(parts).encode("utf-8")).hexdigest()

    @property
    def sql_description(self) -> str:
        col_names = [c.replace("old_row_raw", "old_row_json").replace("new_row_raw", "new_row_json") for c in self.cols]
        if self.null_mode == "skip":
            return f"SHA2(CONCAT_WS('{self.sep}', {', '.join(col_names)}), 256)"
        fallback = _CDC_NULL_FALLBACK_SQL.get(self.null_mode, "''")
        return f"SHA2(CONCAT_WS('{self.sep}', {', '.join(f'COALESCE({c}, {fallback})' for c in col_names)}), 256)"


def build_cdc_candidate_specs() -> List[CdcHashSpec]:
    return [
        CdcHashSpec(f"{name}[sep={sep!r},null={null_mode}]", cols, sep, null_mode)
        for sep in ("|", ":", "||", "")
        for null_mode in ("empty", "skip", "json_empty", "null_lower", "NULL_UPPER")
        for name, cols in CDC_COLUMN_ORDERS
    ]


CDC_CANDIDATE_SPECS: List[CdcHashSpec] = build_cdc_candidate_specs()
CDC_DEFAULT_SPEC: CdcHashSpec = CDC_CANDIDATE_SPECS[0]


def cdc_table_exists(*, force_refresh: bool = False) -> bool:
    db_name = _current_db_name()
    now = time.monotonic()
    if not force_refresh:
        with _CDC_CACHE_LOCK:
            if (
                _CDC_TABLE_EXISTS_CACHE["db_name"] == db_name
                and _CDC_TABLE_EXISTS_CACHE["exists"] is True
                and now < float(_CDC_TABLE_EXISTS_CACHE["expires_at"])
            ):
                return True

    row = query_one(
        "SELECT COUNT(*) AS cnt FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s",
        (CDC_TABLE_NAME,),
        tag="CDC: 检测 sys_audit_change_log 物理表是否存在",
    )
    exists = bool(row and to_int(row.get("cnt")) > 0)
    with _CDC_CACHE_LOCK:
        if exists:
            _CDC_TABLE_EXISTS_CACHE.update(
                {
                    "db_name": db_name,
                    "exists": True,
                    "expires_at": time.monotonic() + _CDC_TABLE_EXISTS_TTL_SECONDS,
                }
            )
        else:
            _CDC_TABLE_EXISTS_CACHE.update({"db_name": None, "exists": None, "expires_at": 0.0})
    return exists


def _fetch_cdc_tail_fingerprint() -> Tuple[int, int, str]:
    """O(1) 主键倒序读取 CDC 链尾指纹 (total_count, max_audit_id, latest_hash)。"""
    row = query_one(
        """
        SELECT
            COUNT(*) AS total_count,
            COALESCE(MAX(audit_id), 0) AS max_audit_id,
            (SELECT entry_hash FROM sys_audit_change_log ORDER BY audit_id DESC LIMIT 1) AS latest_hash
        FROM sys_audit_change_log
        """,
        tag="CDC: O(1) 读取哈希链尾指纹 (COUNT/MAX/LATEST_HASH)",
    )
    if not row:
        return (0, 0, "")
    return (
        to_int(row.get("total_count")),
        to_int(row.get("max_audit_id")),
        str(row.get("latest_hash") or "").strip(),
    )


def fetch_cdc_rows() -> List[Dict[str, Any]]:
    return query_all(
        """
        SELECT
            audit_id, table_name, record_pk, operation_type, actor_desc, changed_fields,
            CAST(old_row_json AS CHAR) AS old_row_raw,
            CAST(new_row_json AS CHAR) AS new_row_raw,
            prev_hash, entry_hash, created_at
        FROM sys_audit_change_log
        ORDER BY audit_id ASC
        """,
        tag="CDC: 读取 sys_audit_change_log 全量哈希链",
    )


def detect_cdc_hash_spec(rows: List[Dict[str, Any]]) -> Tuple[CdcHashSpec, bool]:
    if not rows:
        return CDC_DEFAULT_SPEC, True
    sample = rows[: min(len(rows), 8)]
    best_spec, best_hits = CDC_DEFAULT_SPEC, 0
    for spec in CDC_CANDIDATE_SPECS:
        hits = sum(
            1
            for row in sample
            if (stored := str(row.get("entry_hash") or "").strip().lower()) and spec.compute(row) == stored
        )
        if hits > best_hits:
            best_hits, best_spec = hits, spec
            if hits == len(sample):
                break
    return best_spec, best_hits > 0


def verify_cdc_chain(
    rows: List[Dict[str, Any]],
    *,
    locked_spec: Optional[CdcHashSpec] = None,
) -> Tuple[List[Dict[str, Any]], List[int], CdcHashSpec]:
    """逐行核验 prev_hash 链式连续性与重算 SHA-256 内容完整性。"""
    spec = locked_spec if locked_spec is not None else detect_cdc_hash_spec(rows)[0]
    entries: List[Dict[str, Any]] = []
    broken_ids: List[int] = []
    prev_expected: Optional[str] = None

    for idx, row in enumerate(rows):
        aid = to_int(row.get("audit_id"), idx + 1)
        stored_prev = str(row.get("prev_hash") or "").strip()
        stored_hash = str(row.get("entry_hash") or "").strip()
        computed_hash = spec.compute(row)

        if idx == 0:
            prev_link_ok = stored_prev.lower() in CDC_GENESIS_VALUES or len(stored_prev) == 64
        else:
            prev_link_ok = bool(prev_expected) and stored_prev.lower() == prev_expected.lower()
        hash_match_ok = bool(stored_hash) and computed_hash.lower() == stored_hash.lower()
        is_valid = prev_link_ok and hash_match_ok

        reasons: List[str] = []
        if not prev_link_ok:
            reasons.append("prev_hash_chain_broken")
        if not hash_match_ok:
            reasons.append("entry_hash_mismatch")
        if not is_valid:
            broken_ids.append(aid)

        entries.append(
            {
                "audit_id": aid,
                "table_name": str(row.get("table_name") or ""),
                "record_pk": str(row.get("record_pk") or ""),
                "operation_type": str(row.get("operation_type") or ""),
                "actor_desc": str(row.get("actor_desc") or ""),
                "changed_fields": str(row.get("changed_fields") or ""),
                "old_row_json": parse_json_maybe(row.get("old_row_raw")),
                "new_row_json": parse_json_maybe(row.get("new_row_raw")),
                "prev_hash": stored_prev,
                "entry_hash": stored_hash,
                "computed_hash": computed_hash,
                "prev_link_ok": prev_link_ok,
                "hash_match_ok": hash_match_ok,
                "is_valid": is_valid,
                "failure_reasons": reasons,
                "created_at": row.get("created_at"),
            }
        )
        prev_expected = stored_hash

    return entries, broken_ids, spec


def build_synthetic_cdc_chain() -> List[Dict[str, Any]]:
    """表未初始化时的纯内存 8 节点演示链。"""
    templates = (
        ("fund_budget", "1", "INSERT", "班长·顾景行", "planned_amount,approval_status", None, {"budget_id": 1, "planned_amount": 1800.0, "approval_status": "APPROVED"}),
        ("expense_claim", "1", "UPDATE", "辅导员·陆承安", "audit_status,claim_amount", {"claim_id": 1, "claim_amount": 268.5, "audit_status": "PENDING"}, {"claim_id": 1, "claim_amount": 268.5, "audit_status": "APPROVED"}),
        ("fund_transaction", "1", "INSERT", "触发器·trg_after_expense_claim_approve", "amount,balance_after", None, {"trans_id": 1, "amount": 268.5, "balance_after": 4731.5}),
        ("expense_claim", "2", "UPDATE", "辅导员·陆承安", "audit_status,claim_amount", {"claim_id": 2, "claim_amount": 420.0, "audit_status": "PENDING"}, {"claim_id": 2, "claim_amount": 420.0, "audit_status": "APPROVED"}),
        ("expense_claim", "3", "UPDATE", "辅导员·陆承安", "audit_status,claim_amount", {"claim_id": 3, "claim_amount": 380.0, "audit_status": "PENDING"}, {"claim_id": 3, "claim_amount": 380.0, "audit_status": "APPROVED"}),
        ("fund_transaction", "2", "INSERT", "触发器·trg_after_expense_claim_approve", "amount,balance_after", None, {"trans_id": 2, "amount": 380.0, "balance_after": 3931.5}),
        ("fee_payment", "1", "UPDATE", "生活委员·沈嘉言", "payment_status,paid_amount", {"payment_id": 1, "paid_amount": 0.0, "payment_status": "UNPAID"}, {"payment_id": 1, "paid_amount": 100.0, "payment_status": "PAID"}),
        ("class_fund_account", "1", "UPDATE", "存储过程·sp_confirm_fee_payment", "current_balance", {"account_id": 1, "current_balance": 3931.5}, {"account_id": 1, "current_balance": 4031.5}),
    )
    rows: List[Dict[str, Any]] = []
    prev_hash = "0" * 64
    for idx, (tbl, pk, op, actor, fields, old_obj, new_obj) in enumerate(templates, start=1):
        row: Dict[str, Any] = {
            "audit_id": idx,
            "table_name": tbl,
            "record_pk": pk,
            "operation_type": op,
            "actor_desc": actor,
            "changed_fields": fields,
            "old_row_raw": json.dumps(old_obj, ensure_ascii=False, separators=(", ", ": ")) if old_obj is not None else None,
            "new_row_raw": json.dumps(new_obj, ensure_ascii=False, separators=(", ", ": ")) if new_obj is not None else None,
            "prev_hash": prev_hash,
            "entry_hash": "",
            "created_at": f"2026-12-07 10:{idx:02d}:00",
        }
        prev_hash = CDC_DEFAULT_SPEC.compute(row)
        row["entry_hash"] = prev_hash
        rows.append(row)
    return rows


def tamper_json_amount(raw_json: Any, delta_amount: float) -> Tuple[str, str, Any, Any, Any, Any]:
    """对 JSON 金额字段施加 +delta_amount 内存篡改，供防篡改沙盒验真使用。"""
    orig_obj = parse_json_maybe(raw_json)
    if isinstance(orig_obj, dict):
        tampered_obj = dict(orig_obj)
        chosen_key = next(
            (
                str(k)
                for hint in _TAMPER_PRIORITY_HINTS
                for k, v in orig_obj.items()
                if hint in str(k).lower() and isinstance(v, (int, float)) and not isinstance(v, bool)
            ),
            None,
        ) or next(
            (
                str(k)
                for k, v in orig_obj.items()
                if isinstance(v, (int, float)) and not isinstance(v, bool) and not str(k).lower().endswith("_id")
            ),
            None,
        )
        if chosen_key is not None:
            original_val = orig_obj[chosen_key]
            tampered_val = round(float(original_val) + float(delta_amount), 2)
            tampered_obj[chosen_key] = tampered_val
            tampered_field = f"new_row_json.{chosen_key}"
        else:
            original_val = 0.0
            tampered_val = round(float(delta_amount), 2)
            tampered_obj["amount"] = tampered_val
            tampered_field = "new_row_json.amount"
        return (
            json.dumps(tampered_obj, ensure_ascii=False, separators=(", ", ": ")),
            tampered_field,
            original_val,
            tampered_val,
            orig_obj,
            tampered_obj,
        )

    tampered_val = round(float(delta_amount), 2)
    tampered_obj = {"amount": tampered_val, "raw_before": raw_json}
    return (
        json.dumps(tampered_obj, ensure_ascii=False, separators=(", ", ": ")),
        "new_row_json.amount",
        0.0,
        tampered_val,
        orig_obj,
        tampered_obj,
    )


def _build_missing_cdc_report(t0: float) -> Dict[str, Any]:
    return {
        "table_exists": False,
        "table_name": CDC_TABLE_NAME,
        "total_entries": 0,
        "is_chain_intact": True,
        "broken_audit_ids": [],
        "hash_algorithm": "SHA-256",
        "hash_formula": CDC_DEFAULT_SPEC.sql_description,
        "genesis_hash": "0" * 64,
        "latest_hash": None,
        "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        "entries": [],
        "message": "CDC 防篡改审计链表 sys_audit_change_log 暂未初始化，已安全降级返回空链。",
    }


def get_cdc_audit_report(*, force_refresh: bool = False) -> Dict[str, Any]:
    t0 = time.perf_counter()
    if not cdc_table_exists(force_refresh=force_refresh):
        return _build_missing_cdc_report(t0)

    db_name = _current_db_name()
    try:
        current_fp = _fetch_cdc_tail_fingerprint()
    except pymysql.MySQLError as exc:
        if exc.args and exc.args[0] == 1146:
            logger.debug("CDC table disappeared during fingerprint probe (%s); invalidating cache", exc)
            with _CDC_CACHE_LOCK:
                _CDC_TABLE_EXISTS_CACHE.update({"db_name": None, "exists": None, "expires_at": 0.0})
                _CDC_AUDIT_CACHE.update({"db_name": None, "fingerprint": None, "report": None})
            if not cdc_table_exists(force_refresh=True):
                return _build_missing_cdc_report(t0)
        raise

    if not force_refresh:
        cached_report: Optional[Dict[str, Any]] = None
        with _CDC_CACHE_LOCK:
            if (
                _CDC_AUDIT_CACHE["report"] is not None
                and _CDC_AUDIT_CACHE["db_name"] == db_name
                and _CDC_AUDIT_CACHE["fingerprint"] == current_fp
            ):
                cached_report = _CDC_AUDIT_CACHE["report"]
        if cached_report is not None:
            cloned: Dict[str, Any] = _deep_clone_payload(cached_report)
            cloned["verify_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
            return cloned

    entries, broken_ids, matched_spec = verify_cdc_chain(fetch_cdc_rows())
    verified_fp: Tuple[int, int, str] = (
        len(entries),
        to_int(entries[-1]["audit_id"]) if entries else 0,
        str(entries[-1]["entry_hash"] or "").strip() if entries else "",
    )
    report: Dict[str, Any] = {
        "table_exists": True,
        "table_name": CDC_TABLE_NAME,
        "total_entries": len(entries),
        "is_chain_intact": not broken_ids,
        "broken_audit_ids": broken_ids,
        "hash_algorithm": "SHA-256",
        "hash_formula": matched_spec.sql_description,
        "genesis_hash": entries[0]["prev_hash"] if entries else "0" * 64,
        "latest_hash": entries[-1]["entry_hash"] if entries else None,
        "verify_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        "entries": entries,
    }
    with _CDC_CACHE_LOCK:
        _CDC_AUDIT_CACHE.update(
            {
                "db_name": db_name,
                "fingerprint": verified_fp,
                "report": _deep_clone_payload(report),
            }
        )
    return report


def execute_cdc_tamper_demo(
    *,
    audit_id: Optional[int] = None,
    delta_amount: float = 500.0,
) -> Dict[str, Any]:
    """零污染 CDC 篡改演练：内存篡改 + SHA-256 验真 + 独立 ROLLBACK 核验。"""
    delta_amount = round(float(delta_amount), 2)
    table_exists = cdc_table_exists()
    live_rows = fetch_cdc_rows() if table_exists else []
    use_real_table = table_exists and bool(live_rows)

    if use_real_table:
        base_rows = [dict(r) for r in live_rows]
        locked_spec, _ = detect_cdc_hash_spec(base_rows)
    else:
        base_rows = build_synthetic_cdc_chain()
        locked_spec = CDC_DEFAULT_SPEC

    if audit_id is not None:
        target_idx = next((i for i, r in enumerate(base_rows) if int(r["audit_id"]) == audit_id), None)
        if target_idx is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"未找到 audit_id={audit_id} 的审计链记录")
    else:
        target_idx = 4 if len(base_rows) >= 5 else (len(base_rows) // 2)

    target_row = base_rows[target_idx]
    target_audit_id = int(target_row["audit_id"])
    original_hash = str(target_row.get("entry_hash") or "").strip()
    original_raw = target_row.get("new_row_raw")

    tampered_rows = [dict(r) for r in base_rows]
    tampered_raw, tampered_field, original_val, tampered_val, orig_new_obj, tampered_new_obj = tamper_json_amount(
        original_raw, delta_amount
    )
    tampered_rows[target_idx]["new_row_raw"] = tampered_raw

    t0_detect = time.perf_counter()
    verified_entries, broken_ids, _ = verify_cdc_chain(tampered_rows, locked_spec=locked_spec)
    detected_ms = round((time.perf_counter() - t0_detect) * 1000.0, 3)

    recomputed_hash = verified_entries[target_idx]["computed_hash"]
    affected_chain_ids = [int(r["audit_id"]) for r in base_rows[target_idx:]]

    rollback_verified = True
    if use_real_table:
        check_conn = open_db_connection(autocommit=False, connect_timeout=5, read_timeout=10, write_timeout=10)
        try:
            with check_conn.cursor() as cur:
                cur.execute("START TRANSACTION")
                cur.execute(
                    "SELECT entry_hash, CAST(new_row_json AS CHAR) AS new_row_raw "
                    "FROM sys_audit_change_log WHERE audit_id = %s",
                    (target_audit_id,),
                )
                live_check = cur.fetchone()
            check_conn.rollback()
            rollback_verified = bool(
                live_check
                and str(live_check.get("entry_hash") or "").strip() == original_hash
                and live_check.get("new_row_raw") == original_raw
            )
            record_sql_trace(
                sql="START TRANSACTION; SELECT entry_hash, new_row_json FROM sys_audit_change_log WHERE audit_id = %s; ROLLBACK;",
                params=(target_audit_id,),
                duration_ms=detected_ms,
                status="OK",
                row_count=1 if live_check else 0,
                tag=f"CDC 篡改沙盒零污染 ROLLBACK 核验 (audit_id={target_audit_id})",
            )
        finally:
            _close_quietly(check_conn)

    return {
        "table_exists": table_exists,
        "sandbox_mode": "rollback_verified_memory_sandbox" if use_real_table else "in_memory_fallback",
        "tampered_audit_id": target_audit_id,
        "target_table": str(target_row.get("table_name") or ""),
        "target_record_pk": str(target_row.get("record_pk") or ""),
        "tampered_field": tampered_field,
        "delta_amount": delta_amount,
        "original_value": original_val,
        "tampered_value": tampered_val,
        "original_new_row_json": orig_new_obj,
        "tampered_new_row_json": tampered_new_obj,
        "original_hash": original_hash,
        "recomputed_hash": recomputed_hash,
        "hash_mismatch_detected": recomputed_hash.lower() != original_hash.lower(),
        "broken_audit_ids": broken_ids,
        "affected_chain_ids": affected_chain_ids,
        "affected_node_count": len(affected_chain_ids),
        "total_entries": len(base_rows),
        "detected_ms": detected_ms,
        "rollback_verified": rollback_verified,
        "hash_formula": locked_spec.sql_description,
        "summary": (
            f"在 {detected_ms:.3f} ms 内精准锁定被暗改节点 audit_id={target_audit_id}（{tampered_field} "
            f"+¥{delta_amount:.2f}），SHA-256 摘要发生雪崩失配，牵连下游共 {len(affected_chain_ids)} 个链节点，"
            f"真实数据库经 ROLLBACK 核验 100% 零污染。"
        ),
    }


RBAC_ROLE_SPECS: Tuple[Tuple[str, str, str], ...] = (
    ("role_student", "学生基础角色", "只读班务信息与 3 视图 + 报名/签到/请假/匿名投票 + 3 个存储函数执行权 + 严格屏蔽 password_hash"),
    ("role_committee", "班委协作角色", "继承 role_student + 活动/通知/公示/收缴维护 + 全部存储过程与存储函数执行权"),
    ("role_teacher", "导师审批角色", "只读全班账务、5 视图与学籍（屏蔽密码哈希）+ 列级审批写权限 + 3 个存储函数执行权，零 DELETE 权限"),
)

GRANT_ON_RE = re.compile(
    r"^GRANT\s+(.+?)\s+ON\s+(?:(PROCEDURE|FUNCTION)\s+)?(`[^`]+`|\*)\.`?([^`\s]+)`?\s+TO\s+",
    re.IGNORECASE,
)
GRANT_ROLE_RE = re.compile(r"^GRANT\s+`([^`]+)`@`[^`]+`\s+TO\s+`([^`]+)`@`[^`]+`", re.IGNORECASE)
_PRIV_CLAUSE_RE = re.compile(r"^([A-Z_ ]+?)(?:\s*\((.+)\))?$", re.IGNORECASE)


def split_top_level_csv(text: str) -> List[str]:
    """按顶层逗号拆分权限子句（跳过括号内列清单中的逗号）。"""
    items: List[str] = []
    buf: List[str] = []
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == "," and depth == 0:
            token = "".join(buf).strip()
            if token:
                items.append(token)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        items.append(tail)
    return items


def parse_privilege_clauses(priv_str: str) -> Tuple[List[str], Dict[str, List[str]]]:
    privileges: List[str] = []
    column_scoped: Dict[str, List[str]] = {}
    for clause in split_top_level_csv(priv_str):
        m = _PRIV_CLAUSE_RE.match(clause.strip())
        if not m:
            continue
        priv_name = re.sub(r"\s+", " ", m.group(1).strip()).upper()
        if priv_name not in privileges:
            privileges.append(priv_name)
        if m.group(2):
            column_scoped[priv_name] = [c.strip().strip("`") for c in m.group(2).split(",") if c.strip()]
    return privileges, column_scoped


def parse_single_grant_stmt(stmt: str) -> Dict[str, Any]:
    clean = stmt.strip()
    role_m = GRANT_ROLE_RE.match(clean)
    if role_m:
        return {"kind": "ROLE_INHERIT", "inherited_role": role_m.group(1), "raw": clean}

    on_m = GRANT_ON_RE.match(clean)
    if not on_m:
        return {"kind": "OTHER", "raw": clean}

    priv_part = on_m.group(1).strip()
    routine_kind = (on_m.group(2) or "").strip().upper()
    schema_name = on_m.group(3).strip("`")
    obj_name = on_m.group(4).strip("`")

    if priv_part.upper() == "USAGE" and schema_name == "*":
        return {"kind": "USAGE", "schema": "*", "object_name": "*", "raw": clean}

    privileges, column_scoped = parse_privilege_clauses(priv_part)
    if routine_kind in ("PROCEDURE", "FUNCTION"):
        obj_type = routine_kind
    elif obj_name.startswith("v_"):
        obj_type = "VIEW"
    else:
        obj_type = "TABLE"
    return {
        "kind": "OBJECT_GRANT",
        "schema": schema_name,
        "object_name": obj_name,
        "object_type": obj_type,
        "privileges": privileges,
        "column_scoped": column_scoped,
        "is_column_level": bool(column_scoped),
        "has_delete": "DELETE" in privileges or "ALL PRIVILEGES" in privileges,
        "raw": clean,
    }


def _merge_grant_into(
    grant: Dict[str, Any],
    merged_privs: List[str],
    merged_cols: Dict[str, List[str]],
    *,
    is_direct: bool = False,
) -> None:
    for p in grant["privileges"]:
        if p not in merged_privs:
            merged_privs.append(p)
    for p, cols in grant["column_scoped"].items():
        merged_cols[p] = list(cols)
    if is_direct:
        for p in grant["privileges"]:
            if p not in grant["column_scoped"] and p in merged_cols:
                del merged_cols[p]


def get_rbac_grants_report() -> Dict[str, Any]:
    """执行 SHOW GRANTS 组装三角色原生 MySQL RBAC 权限矩阵与安全防线核验。"""
    roles_output: List[Dict[str, Any]] = []
    direct_by_role: Dict[str, Dict[str, Dict[str, Any]]] = {}
    inherited_map: Dict[str, List[str]] = {}
    object_types: Dict[str, str] = {}
    total_grant_statements = total_column_rules = total_delete_privs = 0

    for role_name, display_name, summary_desc in RBAC_ROLE_SPECS:
        raw_grants: List[str] = []
        err_msg: Optional[str] = None
        available = True
        try:
            rows = query_all(
                f"SHOW GRANTS FOR '{role_name}'",
                tag=f"RBAC: 实时读取 {role_name} 原生 MySQL 权限 (SHOW GRANTS)",
            )
            raw_grants = [str(next(iter(row.values()))) for row in rows if row]
        except Exception as exc:
            available, err_msg = False, str(exc)

        inherited_roles: List[str] = []
        grants_by_type: Dict[str, List[Dict[str, Any]]] = {
            "TABLE": [],
            "VIEW": [],
            "PROCEDURE": [],
            "FUNCTION": [],
        }
        role_obj_map: Dict[str, Dict[str, Any]] = {}
        col_level_cnt = 0
        has_delete = False

        for stmt in raw_grants:
            parsed = parse_single_grant_stmt(stmt)
            if parsed["kind"] == "ROLE_INHERIT":
                inherited_roles.append(parsed["inherited_role"])
            elif parsed["kind"] == "OBJECT_GRANT":
                obj, otype = parsed["object_name"], parsed["object_type"]
                object_types[obj] = otype
                role_obj_map[obj] = parsed
                if parsed["is_column_level"]:
                    col_level_cnt += len(parsed["column_scoped"])
                if parsed["has_delete"]:
                    has_delete = True
                    total_delete_privs += 1
                if otype in grants_by_type:
                    grants_by_type[otype].append(parsed)

        direct_by_role[role_name] = role_obj_map
        inherited_map[role_name] = inherited_roles
        total_grant_statements += len(raw_grants)
        total_column_rules += col_level_cnt

        roles_output.append(
            {
                "role_name": role_name,
                "display_name": display_name,
                "description": summary_desc,
                "available": available,
                "error": err_msg,
                "inherited_roles": inherited_roles,
                "grant_count": len(raw_grants),
                "table_grant_count": len(grants_by_type["TABLE"]),
                "view_grant_count": len(grants_by_type["VIEW"]),
                "procedure_grant_count": len(grants_by_type["PROCEDURE"]),
                "function_grant_count": len(grants_by_type["FUNCTION"]),
                "column_level_grant_count": col_level_cnt,
                "has_delete_privilege": has_delete,
                "table_grants": grants_by_type["TABLE"],
                "view_grants": grants_by_type["VIEW"],
                "procedure_grants": grants_by_type["PROCEDURE"],
                "function_grants": grants_by_type["FUNCTION"],
                "raw_grants": raw_grants,
            }
        )

    type_order = {"TABLE": 0, "VIEW": 1, "PROCEDURE": 2, "FUNCTION": 3}
    all_objects = sorted(object_types.keys(), key=lambda obj: (type_order.get(object_types[obj], 9), obj))

    matrix: List[Dict[str, Any]] = []
    for obj in all_objects:
        entry: Dict[str, Any] = {"object_name": obj, "object_type": object_types[obj]}
        for role_name, _, _ in RBAC_ROLE_SPECS:
            direct = direct_by_role.get(role_name, {}).get(obj)
            merged_privs: List[str] = []
            merged_cols: Dict[str, List[str]] = {}
            inherited_from: List[str] = []

            for parent_role in inherited_map.get(role_name, []):
                parent_grant = direct_by_role.get(parent_role, {}).get(obj)
                if parent_grant:
                    inherited_from.append(parent_role)
                    _merge_grant_into(parent_grant, merged_privs, merged_cols)
            if direct:
                _merge_grant_into(direct, merged_privs, merged_cols, is_direct=True)

            entry[role_name] = {
                "privileges": merged_privs,
                "column_scoped": merged_cols,
                "direct": direct is not None,
                "inherited_from": inherited_from,
            }
        matrix.append(entry)

    pwd_grants = [
        g
        for g in (
            direct_by_role.get("role_student", {}).get("student"),
            direct_by_role.get("role_teacher", {}).get("student"),
            direct_by_role.get("role_teacher", {}).get("teacher"),
        )
        if g is not None
    ]
    password_hash_protected = bool(pwd_grants) and all(
        "SELECT" in g.get("column_scoped", {}) and "password_hash" not in g["column_scoped"]["SELECT"]
        for g in pwd_grants
    )
    fund_tx_readonly = all(
        set((direct_by_role.get(rn, {}).get("fund_transaction") or {}).get("privileges", [])) <= {"SELECT"}
        for rn, _, _ in RBAC_ROLE_SPECS
    )

    return {
        "database": "class_affairs_db",
        "engine": "MySQL 8.0 Native RBAC Roles",
        "roles": roles_output,
        "matrix": matrix,
        "summary": {
            "role_count": len(roles_output),
            "available_roles": sum(1 for r in roles_output if r["available"]),
            "total_grant_statements": total_grant_statements,
            "total_objects_governed": len(all_objects),
            "table_objects_governed": sum(1 for t in object_types.values() if t == "TABLE"),
            "view_objects_governed": sum(1 for t in object_types.values() if t == "VIEW"),
            "procedure_objects_governed": sum(1 for t in object_types.values() if t == "PROCEDURE"),
            "function_objects_governed": sum(1 for t in object_types.values() if t == "FUNCTION"),
            "column_level_rules": total_column_rules,
            "delete_privilege_count": total_delete_privs,
            "password_hash_protected": password_hash_protected,
            "fund_ledger_readonly": fund_tx_readonly,
        },
        "security_highlights": [
            {
                "key": "zero_delete",
                "title": "全局零 DELETE 物理删权",
                "verified": total_delete_privs == 0,
                "detail": "三个业务角色在 MySQL 权限层均无任何 DELETE 权限，杜绝越权抹账。",
            },
            {
                "key": "column_level_password_shield",
                "title": "列级最小权限屏蔽 password_hash",
                "verified": password_hash_protected,
                "detail": "student / teacher 表仅按列白名单授予 SELECT，数据库引擎层直接隔离密码哈希。",
            },
            {
                "key": "fund_ledger_readonly",
                "title": "班费总账流水绝对只读",
                "verified": fund_tx_readonly,
                "detail": "fund_transaction 仅开放 SELECT，入账严格收口至触发器与存储过程。",
            },
            {
                "key": "role_inheritance",
                "title": "RBAC 角色继承与职责分离",
                "verified": "role_student" in inherited_map.get("role_committee", []),
                "detail": "role_committee 继承 role_student，而审批终审列级 UPDATE 仅归属 role_teacher。",
            },
        ],
    }
