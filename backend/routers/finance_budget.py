"""阳光班费专户、收缴批次、专项预算、报销审批与财务 OLAP 路由。"""

from __future__ import annotations

import math
import random
import re
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, ValidationInfo, field_validator

import backend.auth as auth_mod
from backend.auth import (
    get_current_user,
    require_committee,
    require_roles,
    require_student_or_committee,
    require_teacher,
)
from backend.db import (
    call_proc,
    execute_write,
    query_all,
    query_one,
    transaction,
)
from backend.services.finance_summary import (
    fetch_claims_with_budget_risk,
    fetch_management_budgets,
    fetch_monthly_cashflow,
    get_class_fund_account_id,
    get_fund_account_and_identity,
)
from backend.utils import (
    ensure_same_class,
    first_non_empty,
    normalize_date_str,
    parse_approval_decision,
    require_actor_id,
    resolve_user_class_id,
    to_float,
    to_int,
)

router = APIRouter(prefix="/api/finance", tags=["Class Fund & Budget"])

require_committee_or_teacher = require_roles("COMMITTEE", "TEACHER")

_DEFAULT_TERM_NAME = "2026-2027学年第一学期"
_DEFAULT_PAY_CHANNEL = "支付宝班级小荷包"
_MONTH_KEY_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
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
    """安全解析当前班级基础元信息（用于多年级总览与打印抬头，不含任何敏感财务字段）。"""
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

    row = query_one(
        "SELECT class_id, class_code, class_name, grade_year FROM class_info WHERE class_id = %s LIMIT 1",
        (class_id,),
        tag="查询当前班级基础元信息（班费总览与打印抬头）",
    )
    if row:
        return {
            "class_id": to_int(row.get("class_id"), class_id),
            "class_code": str(row.get("class_code") or ""),
            "class_name": str(row.get("class_name") or ""),
            "grade_year": to_int(row.get("grade_year"), 0),
        }
    return {
        "class_id": class_id,
        "class_code": str(user.get("class_code") or ""),
        "class_name": str(user.get("class_name") or ""),
        "grade_year": to_int(user.get("grade_year"), 0),
    }


def _compute_monthly_cashflow_from_transactions(
    transactions: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """基于全量资金流水在内存中用 Decimal 精确聚合月度现金流，避免重复扫描 fund_transaction。"""
    buckets: Dict[str, List[Decimal]] = {}
    for tx in transactions:
        raw_time = str(tx.get("trans_time") or "")
        month = raw_time[:7]
        if not month:
            continue
        inc_exp = buckets.setdefault(month, [Decimal("0.00"), Decimal("0.00")])
        amt = Decimal(str(tx.get("amount") if tx.get("amount") is not None else "0.00"))
        ttype = str(tx.get("trans_type") or "").upper()
        if ttype == "INCOME":
            inc_exp[0] += amt
        elif ttype == "EXPENSE":
            inc_exp[1] += amt

    result: List[Dict[str, Any]] = []
    running = Decimal("0.00")
    for month in sorted(buckets.keys()):
        inc, exp = buckets[month]
        net = inc - exp
        running += net
        inc_f = round(float(inc), 2)
        exp_f = round(float(exp), 2)
        net_f = round(float(net), 2)
        end_f = round(float(running), 2)
        result.append(
            {
                "month": month,
                "income": 0.0 if inc_f == 0 else inc_f,
                "expense": 0.0 if exp_f == 0 else exp_f,
                "net": 0.0 if net_f == 0 else net_f,
                "ending_balance": 0.0 if end_f == 0 else end_f,
            }
        )
    return result


class CreateFeeBatchRequest(_SanitizedBaseModel):
    batch_title: str = Field(..., min_length=2, max_length=120, description="班费收缴批次标题")
    term_name: str = Field(default=_DEFAULT_TERM_NAME, max_length=40, description="所属学年学期")
    amount_per_student: float = Field(
        ...,
        gt=0,
        le=10000,
        allow_inf_nan=False,
        description="人均应缴标准（元）",
    )
    due_date: str = Field(..., max_length=32, description="班费缴纳截止日期 (YYYY-MM-DD)")


class PayFeeBatchRequest(_SanitizedBaseModel):
    student_id: Optional[int] = Field(default=None, ge=1, description="目标学生 ID（班委代核验时可指定）")
    pay_channel: Optional[str] = Field(default=_DEFAULT_PAY_CHANNEL, max_length=30, description="缴费渠道")
    channel: Optional[str] = Field(default=None, max_length=30, description="兼容字段：缴费渠道")


class CreateBudgetRequest(_SanitizedBaseModel):
    term_name: str = Field(default=_DEFAULT_TERM_NAME, max_length=40, description="预算所属学年学期")
    budget_title: str = Field(..., min_length=2, max_length=120, description="专项预算项目标题")
    budget_category: str = Field(default="学术科创", max_length=50, description="预算科目类别")
    planned_amount: float = Field(
        ...,
        gt=0,
        le=100000,
        allow_inf_nan=False,
        description="核定专项预算总额度（元）",
    )
    budget_desc: Optional[str] = Field(default=None, max_length=5000, description="预算编制依据与测算明细说明")
    description: Optional[str] = Field(default=None, max_length=5000, description="兼容字段：预算编制说明")


class ReviewBudgetRequest(_SanitizedBaseModel):
    decision: Optional[str] = Field(default=None, max_length=20, description="审批决定：APPROVED / REJECTED")
    approval_status: Optional[str] = Field(default=None, max_length=20, description="兼容字段：APPROVED / REJECTED")
    status: Optional[str] = Field(default=None, max_length=20, description="兼容字段：APPROVED / REJECTED")
    comment: Optional[str] = Field(default="", max_length=255, description="指导教师审批意见")
    approval_comment: Optional[str] = Field(default=None, max_length=255, description="兼容字段：审批意见")
    opinion: Optional[str] = Field(default=None, max_length=255, description="兼容字段：审批意见")


class CreateClaimRequest(_SanitizedBaseModel):
    budget_id: int = Field(..., ge=1, description="所挂靠专项预算 ID")
    claim_title: Optional[str] = Field(default=None, max_length=120, description="报销事项标题")
    title: Optional[str] = Field(default=None, max_length=120, description="兼容字段：报销标题")
    claim_amount: Optional[float] = Field(
        default=None,
        gt=0,
        le=100000,
        allow_inf_nan=False,
        description="申请报销金额（元）",
    )
    amount: Optional[float] = Field(
        default=None,
        gt=0,
        le=100000,
        allow_inf_nan=False,
        description="兼容字段：申请金额",
    )
    invoice_no: Optional[str] = Field(default=None, max_length=60, description="电子发票号码或凭证号")
    receipt_no: Optional[str] = Field(default=None, max_length=60, description="兼容字段：票据或支付单号")
    vendor_name: Optional[str] = Field(default=None, max_length=120, description="开票商户/收款单位全称")
    expense_date: Optional[str] = Field(default=None, max_length=32, description="实际消费发生日期 (YYYY-MM-DD)")
    claim_reason: Optional[str] = Field(default=None, max_length=5000, description="采购物资清单与用途说明")
    reason: Optional[str] = Field(default=None, max_length=5000, description="兼容字段：用途说明")


class AuditClaimRequest(_SanitizedBaseModel):
    decision: Optional[str] = Field(default=None, max_length=20, description="财务终审决定：APPROVED / REJECTED")
    audit_status: Optional[str] = Field(default=None, max_length=20, description="兼容字段：APPROVED / REJECTED")
    status: Optional[str] = Field(default=None, max_length=20, description="兼容字段：APPROVED / REJECTED")
    opinion: Optional[str] = Field(default="", max_length=255, description="审批教师审核意见")
    audit_opinion: Optional[str] = Field(default=None, max_length=255, description="兼容字段：审核意见")
    comment: Optional[str] = Field(default=None, max_length=255, description="兼容字段：审核意见")


def _pop_my_payment(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    my_sid = row.pop("_my_student_id", None)
    my_paid_amount = row.pop("_my_paid_amount", None)
    my_pay_status = row.pop("_my_pay_status", None)
    my_pay_channel = row.pop("_my_pay_channel", None)
    my_paid_at = row.pop("_my_paid_at", None)
    my_remark = row.pop("_my_remark", None)
    if my_sid is None:
        return None
    return {
        "batch_id": row["batch_id"],
        "student_id": my_sid,
        "paid_amount": my_paid_amount,
        "pay_status": my_pay_status,
        "pay_channel": my_pay_channel,
        "paid_at": my_paid_at,
        "remark": my_remark,
    }


_FUND_TRANSACTION_COLS = """
    trans_id,
    account_id,
    trans_no,
    trans_type,
    amount,
    balance_after,
    ref_type,
    ref_id,
    counterparty,
    summary,
    trans_time
""".strip()

_FEE_BATCH_COLS = """
    fcb.batch_id,
    fcb.account_id,
    fcb.creator_id,
    fcb.batch_title,
    fcb.term_name,
    fcb.amount_per_student,
    fcb.total_target_count,
    fcb.paid_count,
    fcb.due_date,
    fcb.batch_status,
    fcb.created_at
""".strip()


def _fetch_batches_with_my_payment(
    account_id: int,
    student_id: Optional[int],
) -> List[Dict[str, Any]]:
    # 教师视角无 student_id，跳过不必要的 fee_payment 外连接
    if student_id and student_id > 0:
        rows = query_all(
            f"""
            SELECT
                {_FEE_BATCH_COLS},
                stu.real_name AS creator_name,
                cm.position_name AS creator_position,
                ROUND(fcb.paid_count * 100.0 / fcb.total_target_count, 2) AS collection_rate_pct,
                ROUND(fcb.paid_count * fcb.amount_per_student, 2) AS collected_amount,
                (fcb.total_target_count - fcb.paid_count) AS unpaid_count,
                fp.student_id AS _my_student_id,
                fp.paid_amount AS _my_paid_amount,
                fp.pay_status AS _my_pay_status,
                fp.pay_channel AS _my_pay_channel,
                fp.paid_at AS _my_paid_at,
                fp.remark AS _my_remark
            FROM fee_collection_batch fcb
            JOIN committee_member cm ON cm.committee_id = fcb.creator_id
            JOIN student stu ON stu.student_id = cm.student_id
            LEFT JOIN fee_payment fp
                ON fp.batch_id = fcb.batch_id AND fp.student_id = %s
            WHERE fcb.account_id = %s
            ORDER BY
                CASE fcb.batch_status WHEN 'COLLECTING' THEN 0 ELSE 1 END,
                fcb.batch_id DESC
            """,
            (student_id, account_id),
            tag="查询班费统一收缴批次列表及本人缴费状态",
        )
        batches: List[Dict[str, Any]] = []
        for raw in rows:
            item = dict(raw)
            my_p = _pop_my_payment(item)
            batches.append(
                {
                    **item,
                    "my_payment": my_p,
                    "my_pay_status": my_p["pay_status"] if my_p else None,
                }
            )
        return batches

    rows = query_all(
        f"""
        SELECT
            {_FEE_BATCH_COLS},
            stu.real_name AS creator_name,
            cm.position_name AS creator_position,
            ROUND(fcb.paid_count * 100.0 / fcb.total_target_count, 2) AS collection_rate_pct,
            ROUND(fcb.paid_count * fcb.amount_per_student, 2) AS collected_amount,
            (fcb.total_target_count - fcb.paid_count) AS unpaid_count
        FROM fee_collection_batch fcb
        JOIN committee_member cm ON cm.committee_id = fcb.creator_id
        JOIN student stu ON stu.student_id = cm.student_id
        WHERE fcb.account_id = %s
        ORDER BY
            CASE fcb.batch_status WHEN 'COLLECTING' THEN 0 ELSE 1 END,
            fcb.batch_id DESC
        """,
        (account_id,),
        tag="查询班费统一收缴批次列表（管理视角）",
    )
    return [{**raw, "my_payment": None, "my_pay_status": None} for raw in rows]


def _fetch_student_batches(account_id: int, student_id: int) -> List[Dict[str, Any]]:
    # 普通学生视角仅拉取人均标准与本人缴费状态，不查询全班实收总额与人数统计
    rows = query_all(
        """
        SELECT
            fcb.batch_id,
            fcb.batch_title,
            fcb.term_name,
            fcb.amount_per_student,
            fcb.due_date,
            fcb.batch_status,
            fp.student_id AS _my_student_id,
            fp.paid_amount AS _my_paid_amount,
            fp.pay_status AS _my_pay_status,
            fp.pay_channel AS _my_pay_channel,
            fp.paid_at AS _my_paid_at,
            fp.remark AS _my_remark
        FROM fee_collection_batch fcb
        LEFT JOIN fee_payment fp
            ON fp.batch_id = fcb.batch_id AND fp.student_id = %s
        WHERE fcb.account_id = %s
          AND (fp.student_id IS NOT NULL OR fcb.batch_status = 'COLLECTING')
        ORDER BY
            CASE fcb.batch_status WHEN 'COLLECTING' THEN 0 ELSE 1 END,
            fcb.batch_id DESC
        """,
        (student_id if student_id > 0 else 0, account_id),
        tag="查询普通学生可见的班费收缴批次及本人缴费状态",
    )
    result: List[Dict[str, Any]] = []
    for raw in rows:
        item = dict(raw)
        my_p = _pop_my_payment(item)
        result.append(
            {
                "batch_id": item["batch_id"],
                "batch_title": item["batch_title"],
                "term_name": item.get("term_name"),
                "amount_per_student": item["amount_per_student"],
                "amount_per_person": item["amount_per_student"],
                "due_date": item.get("due_date"),
                "batch_status": item.get("batch_status"),
                "my_payment": my_p,
                "my_pay_status": my_p["pay_status"] if my_p else None,
            }
        )
    return result


def _fetch_student_own_claims(account_id: int, student_id: int) -> List[Dict[str, Any]]:
    if student_id <= 0:
        return []
    rows = query_all(
        """
        SELECT
            ec.claim_id,
            ec.budget_id,
            ec.applicant_id,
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
            ec.created_at,
            fb.budget_title,
            fb.budget_category,
            s.real_name AS applicant_name,
            s.student_no,
            s.avatar_color AS applicant_avatar_color,
            t.real_name AS auditor_name,
            t.title_name AS auditor_title
        FROM expense_claim ec
        JOIN fund_budget fb ON fb.budget_id = ec.budget_id
        JOIN student s ON s.student_id = ec.applicant_id
        LEFT JOIN teacher t ON t.teacher_id = ec.auditor_teacher_id
        WHERE fb.account_id = %s
          AND ec.applicant_id = %s
        ORDER BY
            CASE ec.audit_status WHEN 'PENDING' THEN 0 ELSE 1 END,
            ec.created_at DESC,
            ec.claim_id DESC
        """,
        (account_id, student_id),
        tag="查询当前登录学生本人的班费报销申请记录",
    )
    return [{**row, "is_over_budget": False, "over_budget_diff": 0.0} for row in rows]


@router.get("/overview")
def get_finance_overview(
    trans_limit: Optional[int] = Query(
        default=None,
        ge=1,
        le=2000,
        description="可选：资金流水单页条数上限（默认不传返回全量流水以兼容导出与表格）",
    ),
    trans_offset: int = Query(
        default=0,
        ge=0,
        le=100000,
        description="可选：资金流水分页偏移量",
    ),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    role = str(user.get("role") or "").upper()
    class_id = resolve_user_class_id(user)
    class_info = _resolve_class_info(class_id, user)
    my_sid = to_int(user.get("student_id"), 0)

    # RBAC 隔离：STUDENT 隐藏总账/恒等核验/全班流水/月度现金流与预算额度，仅返回可申报科目、本人缴费与本人报销
    if role == "STUDENT":
        account_id = get_class_fund_account_id(
            class_id,
            not_found_detail="未找到本班班费专户，无法加载班费申请科目",
            tag="获取本班班费专户 ID（普通学生班费申请视角）",
        )
        approved_categories_raw = query_all(
            """
            SELECT budget_id, budget_title, budget_category
            FROM fund_budget
            WHERE account_id = %s AND approval_status = 'APPROVED'
            ORDER BY budget_id ASC
            """,
            (account_id,),
            tag="查询已立项班费申请科目（普通学生最小字段脱敏查询）",
        )
        student_budgets = [
            {
                "budget_id": to_int(b["budget_id"]),
                "budget_title": b["budget_title"],
                "budget_category": b["budget_category"],
                "approval_status": "APPROVED",
            }
            for b in approved_categories_raw
        ]
        student_batches = _fetch_student_batches(account_id, my_sid)
        my_claims = _fetch_student_own_claims(account_id, my_sid)

        return {
            "view_scope": "STUDENT_APPLY",
            "nav_label": "班费申请",
            "class_info": class_info,
            "account": None,
            "identity_check": None,
            "budgets": student_budgets,
            "batches": student_batches,
            "claims": my_claims,
            "my_claims": my_claims,
            "transactions": [],
            "transactions_total": 0,
        }

    fund_bundle = get_fund_account_and_identity(class_id, require_exists=True)
    account = fund_bundle["account"]
    account_id = to_int(account["account_id"])
    transactions_total = to_int(fund_bundle["identity_check"].get("trans_count"), 0)

    # 显式列投影 + ORDER BY trans_time DESC 精准命中 idx_fund_trans_acc_time_type(account_id, trans_time DESC, trans_type)，消除 filesort
    if trans_limit is not None:
        transactions = query_all(
            f"""
            SELECT
                {_FUND_TRANSACTION_COLS}
            FROM fund_transaction
            WHERE account_id = %s
            ORDER BY trans_time DESC
            LIMIT %s OFFSET %s
            """,
            (account_id, trans_limit, trans_offset),
            tag="分页查询阳光班费不可篡改资金流水总账（索引序零 filesort）",
        )
    elif trans_offset > 0:
        transactions = query_all(
            f"""
            SELECT
                {_FUND_TRANSACTION_COLS}
            FROM fund_transaction
            WHERE account_id = %s
            ORDER BY trans_time DESC
            LIMIT %s OFFSET %s
            """,
            (account_id, max(transactions_total, 1), trans_offset),
            tag="偏移查询阳光班费不可篡改资金流水总账（索引序零 filesort）",
        )
    else:
        transactions = query_all(
            f"""
            SELECT
                {_FUND_TRANSACTION_COLS}
            FROM fund_transaction
            WHERE account_id = %s
            ORDER BY trans_time DESC
            """,
            (account_id,),
            tag="查询阳光班费不可篡改资金流水总账（索引序零 filesort）",
        )

    if transactions_total == 0 and transactions:
        transactions_total = len(transactions)

    monthly_cashflow = (
        _compute_monthly_cashflow_from_transactions(transactions)
        if (trans_limit is None and trans_offset == 0)
        else fetch_monthly_cashflow(class_id)
    )

    return {
        "view_scope": "MANAGEMENT",
        "nav_label": "班费管理",
        "class_info": class_info,
        "account": account,
        "identity_check": fund_bundle["identity_check"],
        "budgets": fetch_management_budgets(class_id),
        "batches": _fetch_batches_with_my_payment(account_id, my_sid if my_sid > 0 else None),
        "claims": fetch_claims_with_budget_risk(class_id),
        "transactions": transactions,
        "transactions_total": transactions_total,
        "monthly_cashflow": monthly_cashflow,
    }


@router.get("/batches/{batch_id}/payments")
def get_batch_payments(
    batch_id: int,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    role = str(user.get("role") or "").upper()
    is_student = role == "STUDENT"

    if is_student:
        # 普通学生最小字段脱敏查询，跳过发起人联表与全班人数统计列
        batch = query_one(
            """
            SELECT
                fcb.batch_id,
                fcb.batch_title,
                fcb.term_name,
                fcb.amount_per_student,
                fcb.due_date,
                fcb.batch_status,
                cfa.class_id
            FROM fee_collection_batch fcb
            JOIN class_fund_account cfa ON cfa.account_id = fcb.account_id
            WHERE fcb.batch_id = %s
            """,
            (batch_id,),
            tag="查询班费收缴批次脱敏基础信息及班级归属",
        )
    else:
        batch = query_one(
            f"""
            SELECT
                {_FEE_BATCH_COLS},
                cfa.class_id,
                stu.real_name AS creator_name,
                cm.position_name AS creator_position,
                ROUND(fcb.paid_count * 100.0 / fcb.total_target_count, 2) AS collection_rate_pct
            FROM fee_collection_batch fcb
            JOIN class_fund_account cfa ON cfa.account_id = fcb.account_id
            JOIN committee_member cm ON cm.committee_id = fcb.creator_id
            JOIN student stu ON stu.student_id = cm.student_id
            WHERE fcb.batch_id = %s
            """,
            (batch_id,),
            tag="查询班费收缴批次基础信息及班级归属",
        )
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到班费收缴批次 (batch_id={batch_id})",
        )
    ensure_same_class(batch["class_id"], user, "无权访问其他年级的班费收缴批次名册")

    # RBAC 下推：普通学生在 SQL 层直接按 (batch_id, student_id) 主键点查本人记录，避免拉取同班他人隐私与无意义排序
    if is_student:
        payments = query_all(
            """
            SELECT
                fp.batch_id,
                fp.student_id,
                fp.paid_amount,
                fp.pay_status,
                fp.pay_channel,
                fp.paid_at,
                fp.remark,
                s.student_no,
                s.real_name,
                s.real_name AS student_name,
                s.gender,
                s.dorm_room,
                s.phone,
                s.avatar_color,
                cm.position_name
            FROM fee_payment fp
            JOIN student s ON s.student_id = fp.student_id
            LEFT JOIN committee_member cm
                ON cm.student_id = s.student_id AND cm.is_active = 1
            WHERE fp.batch_id = %s AND fp.student_id = %s
            """,
            (batch_id, to_int(user.get("student_id"), -1)),
            tag="主键点查当前学生本人的班费缴纳状态明细",
        )
    else:
        payments = query_all(
            """
            SELECT
                fp.batch_id,
                fp.student_id,
                fp.paid_amount,
                fp.pay_status,
                fp.pay_channel,
                fp.paid_at,
                fp.remark,
                s.student_no,
                s.real_name,
                s.real_name AS student_name,
                s.gender,
                s.dorm_room,
                s.phone,
                s.avatar_color,
                cm.position_name
            FROM fee_payment fp
            JOIN student s ON s.student_id = fp.student_id
            LEFT JOIN committee_member cm
                ON cm.student_id = s.student_id AND cm.is_active = 1
            WHERE fp.batch_id = %s
            ORDER BY
                CASE fp.pay_status WHEN 'UNPAID' THEN 0 ELSE 1 END,
                s.student_no ASC
            """,
            (batch_id,),
            tag="联表查询本班同学班费缴纳状态明细",
        )

    if is_student:
        safe_batch = {
            "batch_id": batch["batch_id"],
            "batch_title": batch["batch_title"],
            "term_name": batch.get("term_name"),
            "amount_per_student": batch["amount_per_student"],
            "amount_per_person": batch["amount_per_student"],
            "due_date": batch.get("due_date"),
            "batch_status": batch.get("batch_status"),
        }
        return {
            "batch": safe_batch,
            "payments": payments,
            "paid_count": None,
            "unpaid_count": None,
            "can_view_full_roster": False,
        }

    paid_cnt = sum(1 for p in payments if p.get("pay_status") == "PAID")
    return {
        "batch": batch,
        "payments": payments,
        "paid_count": paid_cnt,
        "unpaid_count": len(payments) - paid_cnt,
        "can_view_full_roster": True,
    }


@router.post("/batches")
def create_fee_collection_batch(
    body: CreateFeeBatchRequest,
    user: Dict[str, Any] = Depends(require_committee),
) -> Dict[str, Any]:
    class_id = resolve_user_class_id(user)
    creator_id = require_actor_id(user, "committee_id")
    batch_title = body.batch_title.strip()
    if len(batch_title) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="班费收缴批次标题不能为空")

    term_name = first_non_empty(body.term_name, default=_DEFAULT_TERM_NAME)
    amount = to_float(body.amount_per_student, 0.0, 2)
    if not math.isfinite(amount) or amount <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="人均应缴标准必须为大于 0 的有效金额（精确到分）")
    due_date_str = normalize_date_str(body.due_date, "缴纳截止日期")

    with transaction(tag="TX_CREATE_FEE_BATCH") as tx:
        acc_row = tx.query_one(
            "SELECT account_id FROM class_fund_account WHERE class_id = %s LIMIT 1",
            (class_id,),
            tag="获取本班阳光班费专户 ID",
        )
        if not acc_row:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="未找到本班阳光班费专户，无法创建收缴批次",
            )
        account_id = to_int(acc_row["account_id"])
        cnt_row = tx.query_one(
            """
            SELECT COUNT(*) AS cnt
            FROM student
            WHERE class_id = %s AND account_status = 'ACTIVE'
            """,
            (class_id,),
            tag="统计本班在籍正常状态学生人数",
        )
        target_count = to_int((cnt_row or {}).get("cnt"), 0)
        if target_count == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="当前班级无有效在籍学生，无法发起收缴批次",
            )

        new_batch_id = tx.execute_write(
            """
            INSERT INTO fee_collection_batch (
                account_id, creator_id, batch_title, term_name,
                amount_per_student, total_target_count, paid_count, due_date, batch_status
            ) VALUES (
                %s, %s, %s, %s,
                %s, %s, 0, %s, 'COLLECTING'
            )
            """,
            (account_id, creator_id, batch_title, term_name, amount, target_count, due_date_str),
            tag="INSERT_FEE_COLLECTION_BATCH",
        )

        tx.execute_write(
            """
            INSERT INTO fee_payment (batch_id, student_id, paid_amount, pay_status, remark)
            SELECT %s, student_id, 0.00, 'UNPAID', '待在线缴纳核验'
            FROM student
            WHERE class_id = %s AND account_status = 'ACTIVE'
            ORDER BY student_id ASC
            """,
            (new_batch_id, class_id),
            tag="BATCH_INIT_STUDENT_FEE_PAYMENTS",
        )

    return {
        "batch_id": new_batch_id,
        "total_target_count": target_count,
        "amount_per_student": amount,
        "message": f"班费收缴批次创建成功，已为本班 {target_count} 名同学批量生成待缴账单",
    }


@router.post("/batches/{batch_id}/pay")
def confirm_student_fee_payment(
    batch_id: int,
    body: Optional[PayFeeBatchRequest] = Body(default=None),
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    my_sid = require_actor_id(user, "student_id")
    role = str(user.get("role") or "").upper()

    batch_row = query_one(
        """
        SELECT fcb.batch_id, fcb.account_id, cfa.class_id
        FROM fee_collection_batch fcb
        JOIN class_fund_account cfa ON cfa.account_id = fcb.account_id
        WHERE fcb.batch_id = %s
        """,
        (batch_id,),
        tag="校验班费收缴批次所属班级",
    )
    if not batch_row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"未找到班费收缴批次 (batch_id={batch_id})",
        )
    ensure_same_class(batch_row["class_id"], user, "无权操作其他年级的班费收缴批次")

    requested_sid = body.student_id if body is not None else None
    if requested_sid is not None and int(requested_sid) != my_sid:
        if role != "COMMITTEE":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="RBAC 权限拦截：普通学生仅可缴纳本人班费，代其他同学核验入账需班委权限",
            )
        target_sid = int(requested_sid)
        target_stu = query_one(
            "SELECT student_id, class_id FROM student WHERE student_id = %s",
            (target_sid,),
            tag="校验代核验目标学生所属班级",
        )
        if not target_stu:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到目标学生记录 (student_id={target_sid})",
            )
        ensure_same_class(target_stu["class_id"], user, "无权代核验其他年级学生的班费缴纳")
    else:
        target_sid = my_sid

    pay_channel = (
        first_non_empty(body.pay_channel, body.channel, default=_DEFAULT_PAY_CHANNEL)
        if body is not None
        else _DEFAULT_PAY_CHANNEL
    )

    call_proc("sp_confirm_fee_payment", (batch_id, target_sid, pay_channel), tag="SP_FEE_PAYMENT")

    return {
        "batch_id": batch_id,
        "student_id": target_sid,
        "pay_status": "PAID",
        "pay_channel": pay_channel,
        "message": "班费缴纳核验成功，已同步更新专户余额并记录 INCOME 流水",
    }


@router.post("/budgets")
def create_fund_budget(
    body: CreateBudgetRequest,
    user: Dict[str, Any] = Depends(require_committee),
) -> Dict[str, Any]:
    class_id = resolve_user_class_id(user)
    applicant_id = require_actor_id(user, "committee_id")

    budget_title = body.budget_title.strip()
    if len(budget_title) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="专项预算项目标题不能为空")

    desc = first_non_empty(body.budget_desc, body.description)
    if len(desc) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请填写专项预算编制依据与测算明细说明",
        )

    planned_amount = to_float(body.planned_amount, 0.0, 2)
    if not math.isfinite(planned_amount) or planned_amount <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="专项预算核定金额必须为大于 0 的有效金额（精确到分）",
        )

    account_id = get_class_fund_account_id(class_id)
    new_budget_id = execute_write(
        """
        INSERT INTO fund_budget (
            account_id, applicant_id, term_name, budget_title,
            budget_category, planned_amount, used_amount, budget_desc, approval_status
        ) VALUES (
            %s, %s, %s, %s,
            %s, %s, 0.00, %s, 'PENDING'
        )
        """,
        (
            account_id,
            applicant_id,
            first_non_empty(body.term_name, default=_DEFAULT_TERM_NAME),
            budget_title,
            first_non_empty(body.budget_category, default="学术科创"),
            planned_amount,
            desc,
        ),
        tag="INSERT_FUND_BUDGET",
    )

    return {
        "budget_id": new_budget_id,
        "approval_status": "PENDING",
        "message": "专项预算申报单已提交，待指导教师审批生效",
    }


@router.post("/budgets/{budget_id}/review")
def review_fund_budget(
    budget_id: int,
    body: ReviewBudgetRequest,
    user: Dict[str, Any] = Depends(require_teacher),
) -> Dict[str, Any]:
    teacher_id = require_actor_id(user, "teacher_id")
    raw_decision = parse_approval_decision(
        first_non_empty(body.decision, body.approval_status, body.status),
        invalid_detail="审批决定必须为 APPROVED（批准）或 REJECTED（驳回）",
    )
    comment = first_non_empty(
        body.comment,
        body.approval_comment,
        body.opinion,
        default=(
            "预算测算合理，契合班级建设规划，批准立项执行。"
            if raw_decision == "APPROVED"
            else "预算测算依据不足，请重新调整明细后申报。"
        ),
    )

    with transaction(tag="TX_REVIEW_FUND_BUDGET") as tx:
        bgt_meta = tx.query_one(
            """
            SELECT fb.budget_id, fb.account_id, cfa.class_id
            FROM fund_budget fb
            JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
            WHERE fb.budget_id = %s
            """,
            (budget_id,),
            tag="查询待审批专项预算关联专户与班级归属",
        )
        if not bgt_meta:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到专项预算单 (budget_id={budget_id})",
            )
        ensure_same_class(bgt_meta["class_id"], user, "无权跨班级审批该专项预算")

        # 全局无死锁锁序：class_fund_account -> fund_budget
        tx.query_one(
            "SELECT account_id FROM class_fund_account WHERE account_id = %s FOR UPDATE",
            (to_int(bgt_meta["account_id"]),),
            tag="LOCK_CLASS_FUND_ACCOUNT_FOR_UPDATE",
        )
        bgt = tx.query_one(
            "SELECT budget_id, budget_title, approval_status FROM fund_budget WHERE budget_id = %s FOR UPDATE",
            (budget_id,),
            tag="LOCK_FUND_BUDGET_FOR_UPDATE",
        )
        if not bgt:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到专项预算单 (budget_id={budget_id})",
            )
        if bgt["approval_status"] != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"预算《{bgt['budget_title']}》当前状态为 {bgt['approval_status']}，已完成审批无需重复操作",
            )

        affected = tx.execute_write(
            """
            UPDATE fund_budget
            SET approval_status = %s,
                approval_comment = %s,
                approver_id = %s,
                approved_at = NOW()
            WHERE budget_id = %s AND approval_status = 'PENDING'
            """,
            (raw_decision, comment, teacher_id, budget_id),
            tag="TEACHER_REVIEW_FUND_BUDGET",
        )
        if affected == 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"预算《{bgt['budget_title']}》已完成审批无需重复操作",
            )

    return {
        "budget_id": budget_id,
        "approval_status": raw_decision,
        "message": (
            f"已批准专项预算《{bgt['budget_title']}》立项生效"
            if raw_decision == "APPROVED"
            else f"已驳回专项预算《{bgt['budget_title']}》"
        ),
    }


@router.post("/claims")
def create_expense_claim(
    body: CreateClaimRequest,
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    applicant_id = require_actor_id(user, "student_id")

    claim_title = first_non_empty(body.claim_title, body.title)
    if len(claim_title) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="报销事项标题不能为空")

    raw_amt = body.claim_amount if body.claim_amount is not None else body.amount
    if raw_amt is None or not math.isfinite(float(raw_amt)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="申请报销金额必须为大于 0 元的有效数字")
    claim_amount = to_float(raw_amt, 0.0, 2)
    if not math.isfinite(claim_amount) or claim_amount <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="申请报销金额必须大于 0 元（精确到分）")

    claim_reason = first_non_empty(body.claim_reason, body.reason)
    if len(claim_reason) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请填写采购物资清单与用途详细说明",
        )

    bgt = query_one(
        """
        SELECT fb.budget_id, fb.budget_title, cfa.class_id
        FROM fund_budget fb
        JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
        WHERE fb.budget_id = %s
        """,
        (body.budget_id,),
        tag="校验挂靠专项预算是否存在及班级归属",
    )
    if not bgt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"所挂靠的专项预算不存在 (budget_id={body.budget_id})",
        )
    ensure_same_class(bgt["class_id"], user, "无权挂靠其他年级的专项预算提交报销")

    role = str(user.get("role") or "").upper()
    invoice_no = first_non_empty(body.invoice_no, body.receipt_no)
    vendor_name = first_non_empty(body.vendor_name)
    if role == "STUDENT":
        invoice_no = invoice_no or "线上支付电子凭证"
        vendor_name = vendor_name or "班级活动物资采购商户"
    if len(invoice_no) < 2 or len(vendor_name) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="发票号码与开票商户名称不能为空")

    expense_date_str = normalize_date_str(body.expense_date, "实际消费发生日期")
    claim_no = f"CLM{datetime.now().strftime('%Y%m%d%H%M%S')}{random.randint(10, 99)}"

    new_claim_id = execute_write(
        """
        INSERT INTO expense_claim (
            budget_id, applicant_id, claim_no, claim_title,
            claim_amount, invoice_no, vendor_name, expense_date, claim_reason, audit_status
        ) VALUES (
            %s, %s, %s, %s,
            %s, %s, %s, %s, %s, 'PENDING'
        )
        """,
        (
            body.budget_id,
            applicant_id,
            claim_no,
            claim_title,
            claim_amount,
            invoice_no,
            vendor_name,
            expense_date_str,
            claim_reason,
        ),
        tag="INSERT_EXPENSE_CLAIM",
    )

    return {
        "claim_id": new_claim_id,
        "claim_no": claim_no,
        "audit_status": "PENDING",
        "message": f"报销申请单（{claim_no}）已提交，待指导教师财务终审",
    }


@router.delete("/claims/{claim_id}")
def withdraw_pending_expense_claim(
    claim_id: int,
    user: Dict[str, Any] = Depends(require_student_or_committee),
) -> Dict[str, Any]:
    my_sid = require_actor_id(user, "student_id")

    with transaction(tag="TX_WITHDRAW_EXPENSE_CLAIM") as tx:
        claim_row = tx.query_one(
            """
            SELECT
                claim_id,
                budget_id,
                applicant_id,
                claim_no,
                claim_title,
                audit_status
            FROM expense_claim
            WHERE claim_id = %s
            FOR UPDATE
            """,
            (claim_id,),
            tag="LOCK_EXPENSE_CLAIM_FOR_WITHDRAW",
        )
        if not claim_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到报销申请单 (claim_id={claim_id})",
            )
        if to_int(claim_row.get("applicant_id")) != my_sid:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="RBAC 权限拦截：仅报销申请提交人本人可撤回待审申请",
            )
        if claim_row.get("audit_status") != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="该报销申请已完成审定，不可撤回",
            )

        affected = tx.execute_write(
            """
            DELETE FROM expense_claim
            WHERE claim_id = %s
              AND applicant_id = %s
              AND audit_status = 'PENDING'
            """,
            (claim_id, my_sid),
            tag="DELETE_PENDING_EXPENSE_CLAIM",
        )
        if affected == 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="该报销申请已完成审定，不可撤回",
            )

    return {
        "ok": True,
        "claim_id": claim_id,
        "claim_no": claim_row.get("claim_no"),
        "message": "已撤回待审班费报销申请",
    }


@router.post("/claims/{claim_id}/audit")
def audit_expense_claim(
    claim_id: int,
    body: AuditClaimRequest,
    user: Dict[str, Any] = Depends(require_teacher),
) -> Dict[str, Any]:
    teacher_id = require_actor_id(user, "teacher_id")
    raw_decision = parse_approval_decision(
        first_non_empty(body.decision, body.audit_status, body.status),
        invalid_detail="财务终审决定必须为 APPROVED（批准核销）或 REJECTED（驳回）",
    )
    opinion = first_non_empty(
        body.opinion,
        body.audit_opinion,
        body.comment,
        default=(
            "电子发票与物资清单核对无误，符合阳光班费规定，准予核销入账。"
            if raw_decision == "APPROVED"
            else "不符合专项预算额度或阳光班费票据管理规定，予以驳回。"
        ),
    )

    with transaction(tag="TX_AUDIT_EXPENSE_CLAIM") as tx:
        meta_row = tx.query_one(
            """
            SELECT
                ec.claim_id,
                ec.claim_no,
                ec.claim_title,
                ec.budget_id,
                fb.account_id,
                cfa.class_id
            FROM expense_claim ec
            JOIN fund_budget fb ON fb.budget_id = ec.budget_id
            JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
            WHERE ec.claim_id = %s
            """,
            (claim_id,),
            tag="查询待终审报销单所属预算专户与班级归属",
        )
        if not meta_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到报销申请单 (claim_id={claim_id})",
            )
        ensure_same_class(meta_row["class_id"], user, "无权跨班级审批该报销申请")

        # 全局无死锁锁序：class_fund_account -> fund_budget -> expense_claim
        tx.query_one(
            "SELECT account_id FROM class_fund_account WHERE account_id = %s FOR UPDATE",
            (to_int(meta_row["account_id"]),),
            tag="LOCK_CLASS_FUND_ACCOUNT_FOR_UPDATE",
        )
        tx.query_one(
            "SELECT budget_id FROM fund_budget WHERE budget_id = %s FOR UPDATE",
            (to_int(meta_row["budget_id"]),),
            tag="LOCK_FUND_BUDGET_FOR_UPDATE",
        )
        claim_row = tx.query_one(
            "SELECT claim_id, audit_status FROM expense_claim WHERE claim_id = %s FOR UPDATE",
            (claim_id,),
            tag="LOCK_EXPENSE_CLAIM_FOR_UPDATE",
        )
        if not claim_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"未找到报销申请单 (claim_id={claim_id})",
            )
        if claim_row["audit_status"] != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="该报销申请已完成终审，请勿重复审批",
            )

        # UPDATE 联动触发器 trg_before/after_expense_claim_approve 校核余额并生成 EXPENSE 流水
        affected = tx.execute_write(
            """
            UPDATE expense_claim
            SET audit_status = %s,
                audit_opinion = %s,
                auditor_teacher_id = %s,
                audited_at = NOW()
            WHERE claim_id = %s AND audit_status = 'PENDING'
            """,
            (raw_decision, opinion, teacher_id, claim_id),
            tag="TEACHER_AUDIT_EXPENSE_CLAIM",
        )
        if affected == 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="该报销申请已完成终审，请勿重复审批",
            )

    claim_no = meta_row["claim_no"]
    return {
        "claim_id": claim_id,
        "claim_no": claim_no,
        "audit_status": raw_decision,
        "message": (
            f"报销单（{claim_no}）已批准核销，已自动扣减预算与专户余额并记录 EXPENSE 流水"
            if raw_decision == "APPROVED"
            else f"报销单（{claim_no}）已予以驳回"
        ),
    }


@router.post("/transactions/{trans_id}/tamper-test")
def test_tamper_immutable_transaction(
    trans_id: int,
    user: Dict[str, Any] = Depends(require_committee_or_teacher),
) -> Dict[str, Any]:
    tx_row = query_one(
        """
        SELECT ft.trans_id, cfa.class_id
        FROM fund_transaction ft
        JOIN class_fund_account cfa ON cfa.account_id = ft.account_id
        WHERE ft.trans_id = %s
        """,
        (trans_id,),
        tag="校验资金流水所属班级归属",
    )
    if tx_row:
        ensure_same_class(tx_row["class_id"], user, "无权跨班级操作资金流水")

    # 触发 trg_before_fund_trans_update 抛出 SQLSTATE 45000 拦截历史流水篡改
    execute_write(
        "UPDATE fund_transaction SET amount = amount + 0.01 WHERE trans_id = %s",
        (trans_id,),
        tag="TAMPER_AUDIT_PROTECTION_TEST",
    )
    return {"trans_id": trans_id, "tampered": False, "message": "流水状态未变更"}


@router.get("/olap-rollup", summary="MySQL 8.0 WITH ROLLUP 多维财务决算与月度现金流汇总")
def get_finance_olap_rollup(
    month: Optional[str] = Query(
        default=None,
        max_length=16,
        description="可选：按年月筛选明细与月度决算 (格式 YYYY-MM，如 2026-03)",
    ),
    user: Dict[str, Any] = Depends(require_committee_or_teacher),
) -> Dict[str, Any]:
    class_id = resolve_user_class_id(user)
    class_info = _resolve_class_info(class_id, user)
    account_id = get_class_fund_account_id(
        class_id,
        not_found_detail="未找到本班阳光班费专户，无法生成多维决算报表",
        tag="获取本班阳光班费专户 ID (OLAP WITH ROLLUP)",
    )

    selected_month: Optional[str] = None
    if month is not None:
        cleaned_month = _reject_control_chars(month, "月份参数") or ""
        if cleaned_month and cleaned_month.upper() != "ALL":
            if not _MONTH_KEY_RE.fullmatch(cleaned_month):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="月份参数格式不正确，请使用 YYYY-MM 格式（如 2026-03）",
                )
            selected_month = cleaned_month

    if selected_month:
        month_start = f"{selected_month}-01"
        raw_category_rollup = query_all(
            """
            SELECT
                CASE WHEN GROUPING(b.budget_category) = 1 THEN '全班总计' ELSE b.budget_category END AS budget_category,
                CASE WHEN GROUPING(c.audit_status) = 1 THEN '分类小计' ELSE c.audit_status END AS audit_status,
                GROUPING(b.budget_category) AS is_grand_total,
                GROUPING(c.audit_status) AS is_subtotal,
                COUNT(c.claim_id) AS claim_count,
                ROUND(COALESCE(SUM(c.claim_amount), 0), 2) AS total_claim_amount,
                ROUND(COALESCE(AVG(c.claim_amount), 0), 2) AS avg_claim_amount,
                ROUND(COALESCE(SUM(CASE WHEN c.audit_status = 'APPROVED' THEN c.claim_amount ELSE 0 END), 0), 2) AS approved_amount
            FROM expense_claim c
            JOIN fund_budget b ON b.budget_id = c.budget_id
            WHERE b.account_id = %s
              AND c.expense_date >= %s
              AND c.expense_date < DATE_ADD(%s, INTERVAL 1 MONTH)
            GROUP BY b.budget_category, c.audit_status WITH ROLLUP
            """,
            (account_id, month_start, month_start),
            tag="OLAP_ROLLUP_CATEGORY_AUDIT_STATUS_BY_MONTH",
        )
    else:
        raw_category_rollup = query_all(
            """
            SELECT
                CASE WHEN GROUPING(b.budget_category) = 1 THEN '全班总计' ELSE b.budget_category END AS budget_category,
                CASE WHEN GROUPING(c.audit_status) = 1 THEN '分类小计' ELSE c.audit_status END AS audit_status,
                GROUPING(b.budget_category) AS is_grand_total,
                GROUPING(c.audit_status) AS is_subtotal,
                COUNT(c.claim_id) AS claim_count,
                ROUND(COALESCE(SUM(c.claim_amount), 0), 2) AS total_claim_amount,
                ROUND(COALESCE(AVG(c.claim_amount), 0), 2) AS avg_claim_amount,
                ROUND(COALESCE(SUM(CASE WHEN c.audit_status = 'APPROVED' THEN c.claim_amount ELSE 0 END), 0), 2) AS approved_amount
            FROM expense_claim c
            JOIN fund_budget b ON b.budget_id = c.budget_id
            WHERE b.account_id = %s
            GROUP BY b.budget_category, c.audit_status WITH ROLLUP
            """,
            (account_id,),
            tag="OLAP_ROLLUP_CATEGORY_AUDIT_STATUS",
        )

    category_rollup = [
        {
            "budget_category": str(r.get("budget_category") or ""),
            "audit_status": str(r.get("audit_status") or ""),
            "is_grand_total": to_int(r.get("is_grand_total")),
            "is_subtotal": to_int(r.get("is_subtotal")),
            "claim_count": to_int(r.get("claim_count")),
            "total_claim_amount": to_float(r.get("total_claim_amount"), 0.0, 2),
            "avg_claim_amount": to_float(r.get("avg_claim_amount"), 0.0, 2),
            "approved_amount": to_float(r.get("approved_amount"), 0.0, 2),
        }
        for r in raw_category_rollup
    ]
    category_subtotals = [
        row
        for row in category_rollup
        if row["is_subtotal"] == 1 and row["is_grand_total"] == 0
    ]

    # 覆盖索引 idx_fund_trans_acc_ym_type_amt(account_id, trans_ym, trans_type, amount) 消除全表扫描与临时表
    raw_all_monthly = query_all(
        """
        SELECT
            CASE WHEN GROUPING(ft.trans_ym) = 1 THEN '累计总计' ELSE ft.trans_ym END AS month_key,
            GROUPING(ft.trans_ym) AS is_grand_total,
            COUNT(*) AS trans_count,
            ROUND(COALESCE(SUM(CASE WHEN ft.trans_type = 'INCOME' THEN ft.amount ELSE 0 END), 0), 2) AS income_total,
            ROUND(COALESCE(SUM(CASE WHEN ft.trans_type = 'EXPENSE' THEN ft.amount ELSE 0 END), 0), 2) AS expense_total,
            ROUND(COALESCE(SUM(CASE WHEN ft.trans_type = 'INCOME' THEN ft.amount ELSE -ft.amount END), 0), 2) AS net_cashflow
        FROM fund_transaction ft
        WHERE ft.account_id = %s
        GROUP BY ft.trans_ym WITH ROLLUP
        """,
        (account_id,),
        tag="OLAP_ROLLUP_MONTHLY_CASHFLOW_STORED_YM",
    )

    available_months: List[str] = []
    full_monthly_enriched: List[Dict[str, Any]] = []
    grand_total_row: Optional[Dict[str, Any]] = None
    running_balance = 0.0

    for r in raw_all_monthly:
        is_grand = to_int(r.get("is_grand_total"))
        mkey = str(r.get("month_key") or "")
        inc = to_float(r.get("income_total"), 0.0, 2)
        exp = to_float(r.get("expense_total"), 0.0, 2)
        net = to_float(r.get("net_cashflow"), 0.0, 2)
        cnt = to_int(r.get("trans_count"))
        if is_grand == 1:
            grand_total_row = {
                "month_key": mkey or "累计总计",
                "is_grand_total": 1,
                "trans_count": cnt,
                "income_total": inc,
                "expense_total": exp,
                "net_cashflow": net,
                "opening_balance": 0.0,
                "closing_balance": round(running_balance, 2),
            }
        else:
            available_months.append(mkey)
            opening_bal = round(running_balance, 2)
            closing_bal = round(opening_bal + net, 2)
            running_balance = closing_bal
            full_monthly_enriched.append(
                {
                    "month_key": mkey,
                    "is_grand_total": 0,
                    "trans_count": cnt,
                    "income_total": inc,
                    "expense_total": exp,
                    "net_cashflow": net,
                    "opening_balance": opening_bal,
                    "closing_balance": closing_bal,
                }
            )

    opening_carryover_row = query_one(
        """
        SELECT COALESCE(SUM(amount), 0.00) AS opening_carryover
        FROM fund_transaction
        WHERE account_id = %s AND ref_type = 'OPENING'
        """,
        (account_id,),
        tag="查询班费专户期初结转基准金额",
    )
    account_opening_carryover = to_float(
        (opening_carryover_row or {}).get("opening_carryover"), 0.0, 2
    )
    account_closing_balance = round(running_balance, 2)

    if selected_month:
        # 复用全期月度 ROLLUP 汇总结果，在内存中用 Decimal 精确累加该月期初结转与当月收支，省去 2 次 SQL 往返
        prior_sum = sum(
            (Decimal(str(m["net_cashflow"])) for m in full_monthly_enriched if m["month_key"] < selected_month),
            Decimal("0.00"),
        )
        period_opening = round(float(prior_sum), 2)
        if period_opening == 0:
            period_opening = 0.0

        matched_month = next(
            (m for m in full_monthly_enriched if m["month_key"] == selected_month),
            None,
        )
        if matched_month is not None:
            period_income = matched_month["income_total"]
            period_expense = matched_month["expense_total"]
            period_net = matched_month["net_cashflow"]
            period_trans_count = matched_month["trans_count"]
            closing_bal = round(float(prior_sum + Decimal(str(period_net))), 2)
            if closing_bal == 0:
                closing_bal = 0.0
            monthly_rollup: List[Dict[str, Any]] = [
                {
                    "month_key": selected_month,
                    "is_grand_total": 0,
                    "trans_count": period_trans_count,
                    "income_total": period_income,
                    "expense_total": period_expense,
                    "net_cashflow": period_net,
                    "opening_balance": period_opening,
                    "closing_balance": closing_bal,
                },
                {
                    "month_key": "累计总计",
                    "is_grand_total": 1,
                    "trans_count": period_trans_count,
                    "income_total": period_income,
                    "expense_total": period_expense,
                    "net_cashflow": period_net,
                    "opening_balance": period_opening,
                    "closing_balance": closing_bal,
                },
            ]
            period_closing = closing_bal
        else:
            monthly_rollup = []
            period_income = 0.0
            period_expense = 0.0
            period_net = 0.0
            period_trans_count = 0
            period_closing = period_opening
    else:
        monthly_rollup = list(full_monthly_enriched)
        if grand_total_row is not None:
            monthly_rollup.append(grand_total_row)
        period_opening = 0.0
        period_income = grand_total_row["income_total"] if grand_total_row else 0.0
        period_expense = grand_total_row["expense_total"] if grand_total_row else 0.0
        period_net = grand_total_row["net_cashflow"] if grand_total_row else 0.0
        period_trans_count = grand_total_row["trans_count"] if grand_total_row else 0
        period_closing = account_closing_balance

    return {
        "class_id": class_id,
        "class_info": class_info,
        "selected_month": selected_month,
        "available_months": available_months,
        "period_summary": {
            "month": selected_month,
            "opening_balance": period_opening,
            "opening_carryover": account_opening_carryover,
            "income_total": period_income,
            "expense_total": period_expense,
            "net_cashflow": period_net,
            "closing_balance": period_closing,
            "current_balance": account_closing_balance,
            "trans_count": period_trans_count,
        },
        "category_rollup": category_rollup,
        "category_subtotals": category_subtotals,
        "monthly_rollup": monthly_rollup,
        "sql_highlights": [
            "GROUP BY ... WITH ROLLUP",
            "GROUPING() 超聚合标识",
            "STORED 生成列 trans_ym + 覆盖索引 idx_fund_trans_acc_ym_type_amt",
        ],
    }
