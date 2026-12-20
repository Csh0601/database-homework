"""
backend/services — 后端跨路由公共业务服务层
=============================================
集中承载多业务域复用的核心领域查询与审计核验逻辑，避免路由层重复 SQL 与计算。
"""

from backend.services.finance_summary import (
    get_class_fund_account_id,
    get_fund_account_and_identity,
)

__all__ = [
    "get_class_fund_account_id",
    "get_fund_account_and_identity",
]
