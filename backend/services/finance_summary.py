"""阳光班费专户总账恒等核验、预算风险透视与月度现金流聚合服务。"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Tuple

import pymysql
from fastapi import HTTPException, status

from backend.db import query_all, query_one
from backend.utils import to_float, to_int

logger = logging.getLogger(__name__)

_CLASS_FUND_ACCOUNT_COLS = """
    cfa.account_id,
    cfa.class_id,
    cfa.manager_id,
    cfa.account_name,
    cfa.bank_or_channel,
    cfa.current_balance,
    cfa.total_income,
    cfa.total_expense,
    cfa.warning_threshold,
    cfa.updated_at
""".strip()

_FUND_TRANSPARENCY_COLS = """
    b.budget_id,
    b.account_id,
    b.account_name,
    b.class_id,
    b.term_name,
    b.budget_title,
    b.budget_category,
    b.budget_desc,
    b.planned_amount,
    b.used_amount,
    b.remaining_budget,
    b.execution_rate_pct,
    b.approval_status,
    b.approval_comment,
    b.approved_at,
    b.applicant_committee_id,
    b.applicant_name,
    b.applicant_position,
    b.approver_teacher_id,
    b.approver_teacher_name,
    b.approver_title,
    b.approved_claim_count,
    b.pending_claim_count,
    b.account_current_balance,
    b.account_total_income,
    b.account_total_expense,
    b.warning_threshold,
    b.created_at
""".strip()

_EXPENSE_CLAIM_COLS = """
    ec.claim_id,
    ec.budget_id,
    ec.applicant_id,
    ec.auditor_teacher_id,
    ec.claim_no,
    ec.claim_title,
    ec.claim_amount,
    ec.invoice_no,
    ec.vendor_name,
    ec.expense_date,
    ec.claim_reason,
    ec.audit_status,
    ec.audit_opinion,
    ec.audited_at,
    ec.created_at
""".strip()

_DASHBOARD_ACCOUNT_KEYS: Tuple[str, ...] = (
    "account_id",
    "class_id",
    "account_name",
    "bank_or_channel",
    "current_balance",
    "total_income",
    "total_expense",
    "warning_threshold",
    "updated_at",
    "manager_name",
    "manager_position",
)

_DASHBOARD_IDENTITY_FORMULA = "期初结转 + ∑已确认班费收入 - ∑已批准报销支出 === 当前实时结余"


def _default_fund_account(class_id: int) -> Dict[str, Any]:
    return {
        "account_id": 1,
        "class_id": class_id,
        "account_name": "IEEE202401 阳光班费专户",
        "bank_or_channel": "支付宝班级小荷包双签专户",
        "current_balance": 0.0,
        "total_income": 0.0,
        "total_expense": 0.0,
        "warning_threshold": 300.0,
    }


def get_class_fund_account_id(
    class_id: int,
    *,
    not_found_detail: str = "未找到本班阳光班费专户",
    tag: str = "查询关联阳光班费专户 ID",
) -> int:
    acc = query_one(
        "SELECT account_id FROM class_fund_account WHERE class_id = %s LIMIT 1",
        (class_id,),
        tag=tag,
    )
    if not acc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=not_found_detail)
    return int(acc["account_id"])


def get_fund_account_and_identity(
    class_id: int,
    *,
    require_exists: bool = False,
) -> Dict[str, Any]:
    """查询班费专户并聚合不可篡改流水，完成账实相符三恒等式审计。"""
    account = query_one(
        f"""
        SELECT
            {_CLASS_FUND_ACCOUNT_COLS},
            stu.real_name AS manager_name,
            stu.student_no AS manager_student_no,
            cm.position_name AS manager_position
        FROM class_fund_account cfa
        JOIN committee_member cm ON cm.committee_id = cfa.manager_id
        JOIN student stu ON stu.student_id = cm.student_id
        WHERE cfa.class_id = %s
        LIMIT 1
        """,
        (class_id,),
        tag="查询阳光班费共管专户总账及主管班委",
    )

    if not account:
        if require_exists:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到本班阳光班费专户 (class_id={class_id})",
            )
        account = _default_fund_account(class_id)
        tx_sums: Dict[str, Any] = {}
    else:
        tx_sums = (
            query_one(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN ref_type = 'OPENING' THEN amount ELSE 0 END), 0.00) AS opening_amount,
                    COALESCE(SUM(CASE WHEN trans_type = 'INCOME' AND ref_type = 'FEE_PAYMENT' THEN amount ELSE 0 END), 0.00) AS fee_income,
                    COALESCE(SUM(CASE WHEN trans_type = 'INCOME' THEN amount ELSE 0 END), 0.00) AS ledger_total_income,
                    COALESCE(SUM(CASE WHEN trans_type = 'EXPENSE' THEN amount ELSE 0 END), 0.00) AS ledger_total_expense,
                    COUNT(*) AS trans_count
                FROM fund_transaction
                WHERE account_id = %s
                """,
                (int(account["account_id"]),),
                tag="实时聚合不可篡改流水核验总账收支恒等式",
            )
            or {}
        )

    opening_amount = to_float(tx_sums.get("opening_amount"), 0.0, 2)
    fee_income = to_float(tx_sums.get("fee_income"), 0.0, 2)
    ledger_total_income = to_float(tx_sums.get("ledger_total_income"), 0.0, 2)
    ledger_total_expense = to_float(tx_sums.get("ledger_total_expense"), 0.0, 2)
    trans_count = to_int(tx_sums.get("trans_count"), 0)

    acc_total_income = to_float(account.get("total_income"), 0.0, 2)
    acc_total_expense = to_float(account.get("total_expense"), 0.0, 2)
    current_balance = to_float(account.get("current_balance"), 0.0, 2)
    warning_threshold = to_float(account.get("warning_threshold"), 300.0, 2)

    computed_balance = round(ledger_total_income - ledger_total_expense, 2)
    is_balanced = (
        abs(current_balance - round(acc_total_income - acc_total_expense, 2)) < 0.01
        and abs(computed_balance - current_balance) < 0.01
        and abs(ledger_total_income - acc_total_income) < 0.01
        and abs(ledger_total_expense - acc_total_expense) < 0.01
    )

    identity_check: Dict[str, Any] = {
        "opening_amount": opening_amount,
        "fee_income": fee_income,
        "total_income": acc_total_income,
        "total_expense": acc_total_expense,
        "computed_balance": computed_balance,
        "current_balance": current_balance,
        "is_balanced": is_balanced,
        "trans_count": trans_count,
        "formula": (
            f"期初结转 ¥{opening_amount:.2f} + 已收班费 ¥{fee_income:.2f} "
            f"(总收入 ¥{acc_total_income:.2f}) - 已核销支出 ¥{acc_total_expense:.2f} "
            f"=== 实时结余 ¥{current_balance:.2f}"
        ),
    }

    dashboard_fund_account: Dict[str, Any] = {
        **{k: account[k] for k in _DASHBOARD_ACCOUNT_KEYS if k in account},
        "is_low_balance_warning": current_balance <= warning_threshold,
        "opening_balance": opening_amount,
        "confirmed_fee_income": fee_income,
        "approved_claim_expense": ledger_total_expense,
        "total_transaction_count": trans_count,
        "identity_verified": is_balanced,
        "identity_formula": _DASHBOARD_IDENTITY_FORMULA,
    }

    return {
        "account": account,
        "identity_check": identity_check,
        "dashboard_fund_account": dashboard_fund_account,
    }


def _query_with_quota_fallback(
    sql_template: str,
    params: Tuple[Any, ...],
    *,
    primary_expr: str,
    fallback_expr: str,
    primary_tag: str,
    fallback_tag: str,
) -> List[Dict[str, Any]]:
    """优先直接读取 MySQL 8.0 虚拟生成列 remaining_amount（消除标量存储函数逐行回表），旧库仅在 1054 时回退差额表达式。"""
    try:
        return query_all(
            sql_template.format(quota_expr=primary_expr),
            params,
            tag=primary_tag,
        )
    except pymysql.err.MySQLError as exc:
        err_code = exc.args[0] if exc.args else None
        if err_code != 1054:
            raise
        logger.warning(
            "虚拟生成列 remaining_amount 不可用 (MySQL 1054)，回退差额表达式查询: %s",
            exc,
        )
        return query_all(
            sql_template.format(quota_expr=fallback_expr),
            params,
            tag=fallback_tag,
        )


def fetch_management_budgets(class_id: int) -> List[Dict[str, Any]]:
    sql_template = f"""
        SELECT
            {_FUND_TRANSPARENCY_COLS},
            {{quota_expr}} AS fn_remaining_quota
        FROM v_class_fund_transparency b
        JOIN fund_budget fb ON fb.budget_id = b.budget_id
        WHERE b.class_id = %s
        ORDER BY
            CASE b.approval_status
                WHEN 'PENDING' THEN 0
                WHEN 'APPROVED' THEN 1
                ELSE 2
            END,
            b.budget_id ASC
    """
    return _query_with_quota_fallback(
        sql_template,
        (class_id,),
        primary_expr="fb.remaining_amount",
        fallback_expr="(fb.planned_amount - fb.used_amount)",
        primary_tag="查询视图 v_class_fund_transparency 并直读虚拟生成列 fb.remaining_amount（零 N+1）",
        fallback_tag="查询视图 v_class_fund_transparency 获取专项预算执行透视",
    )


def fetch_claims_with_budget_risk(class_id: int) -> List[Dict[str, Any]]:
    sql_template = f"""
        SELECT
            {_EXPENSE_CLAIM_COLS},
            b.budget_title,
            b.budget_category,
            b.planned_amount AS budget_planned_amount,
            b.used_amount AS budget_used_amount,
            {{quota_expr}} AS remaining_budget,
            {{quota_expr}} AS fn_remaining_quota,
            b.approval_status AS budget_approval_status,
            s.real_name AS applicant_name,
            s.student_no,
            s.avatar_color AS applicant_avatar_color,
            cm.position_name AS applicant_position,
            t.real_name AS auditor_name,
            t.title_name AS auditor_title
        FROM expense_claim ec
        JOIN fund_budget b ON b.budget_id = ec.budget_id
        JOIN class_fund_account cfa ON cfa.account_id = b.account_id
        JOIN student s ON s.student_id = ec.applicant_id
        LEFT JOIN committee_member cm
            ON cm.student_id = s.student_id AND cm.is_active = 1
        LEFT JOIN teacher t ON t.teacher_id = ec.auditor_teacher_id
        WHERE cfa.class_id = %s
        ORDER BY
            CASE ec.audit_status WHEN 'PENDING' THEN 0 ELSE 1 END,
            ec.created_at DESC,
            ec.claim_id DESC
    """
    claims_raw = _query_with_quota_fallback(
        sql_template,
        (class_id,),
        primary_expr="b.remaining_amount",
        fallback_expr="(b.planned_amount - b.used_amount)",
        primary_tag="联表查询支出报销单并直读虚拟生成列 b.remaining_amount（消除 fn N+1）",
        fallback_tag="联表查询支出报销申请单与挂靠专项预算额度",
    )

    claims: List[Dict[str, Any]] = []
    for row in claims_raw:
        rem_raw = row.get("fn_remaining_quota")
        rem = to_float(rem_raw if rem_raw is not None else row.get("remaining_budget"), 0.0)
        amt = to_float(row.get("claim_amount"), 0.0)
        is_over = row.get("audit_status") == "PENDING" and amt > rem
        claims.append(
            {
                **row,
                "remaining_budget": rem,
                "is_over_budget": is_over,
                "over_budget_diff": round(amt - rem, 2) if is_over else 0.0,
            }
        )
    return claims


def fetch_monthly_cashflow(class_id: int) -> List[Dict[str, Any]]:
    rows = query_all(
        """
        WITH monthly AS (
            SELECT
                ft.trans_ym AS month,
                ROUND(COALESCE(SUM(CASE WHEN ft.trans_type = 'INCOME' THEN ft.amount ELSE 0 END), 0.00), 2) AS income,
                ROUND(COALESCE(SUM(CASE WHEN ft.trans_type = 'EXPENSE' THEN ft.amount ELSE 0 END), 0.00), 2) AS expense
            FROM class_fund_account cfa
            JOIN fund_transaction ft ON ft.account_id = cfa.account_id
            WHERE cfa.class_id = %s
            GROUP BY ft.trans_ym
        )
        SELECT
            month,
            income,
            expense,
            ROUND(income - expense, 2) AS net,
            ROUND(
                SUM(income - expense) OVER (
                    ORDER BY month ASC
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ),
                2
            ) AS ending_balance
        FROM monthly
        ORDER BY month ASC
        """,
        (class_id,),
        tag="利用 STORED 生成列 trans_ym 覆盖索引与窗口函数一步汇总月度现金流及月末累计结余",
    )

    return [
        {
            "month": str(row.get("month") or ""),
            "income": to_float(row.get("income"), 0.0, 2),
            "expense": to_float(row.get("expense"), 0.0, 2),
            "net": to_float(row.get("net"), 0.0, 2),
            "ending_balance": to_float(row.get("ending_balance"), 0.0, 2),
        }
        for row in rows
    ]
