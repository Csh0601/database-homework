"""后端公共日期规范化、类型转换、脱敏与鉴权辅助工具。"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
from datetime import date, datetime
from typing import Any, Dict, Optional, Tuple, Union

from fastapi import HTTPException, status

logger = logging.getLogger("szu_ieee.utils")

_AUTO_CLOSE_TTL_SECONDS: float = 60.0
_AUTO_CLOSE_LOCK = threading.Lock()
_LAST_AUTO_CLOSE_MONOTONIC: float = 0.0

_TZ_SUFFIX_RE = re.compile(r"(?:[+-]\d{2}:?\d{2}|[Zz])$")
_FRACTIONAL_SEC_RE = re.compile(r"\.\d+$")
_DATETIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%Y/%m/%d",
)
_DATE_ONLY_FORMATS = {"%Y-%m-%d", "%Y/%m/%d"}
_DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d")
_ACTOR_DEFAULT_DETAILS = {
    "student_id": "当前身份缺少在籍学生 ID",
    "committee_id": "当前身份缺少在任班委 ID",
    "teacher_id": "当前身份缺少指导教师 ID",
}


def normalize_datetime_str(
    raw: Optional[Union[str, datetime, date]],
    field_label: str = "时间",
    default_end_of_day: bool = False,
) -> Optional[str]:
    """将输入规范化为 MySQL DATETIME (`YYYY-MM-DD HH:MM:SS`)，非法时抛 HTTP 400。"""
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(raw, date):
        suffix = "23:59:59" if default_end_of_day else "00:00:00"
        return raw.strftime(f"%Y-%m-%d {suffix}")

    text = str(raw).strip()
    if not text:
        return None

    cleaned = text.replace("T", " ").replace("t", " ").strip()
    # 仅在含时间段时剥离时区与小数秒，避免误伤日期中的连字符
    if " " in cleaned:
        date_part, time_part = cleaned.split(" ", 1)
        time_part = _FRACTIONAL_SEC_RE.sub("", _TZ_SUFFIX_RE.sub("", time_part.strip()).strip()).strip()
        cleaned = f"{date_part} {time_part}"
    else:
        cleaned = _TZ_SUFFIX_RE.sub("", cleaned).strip()

    for fmt in _DATETIME_FORMATS:
        try:
            dt = datetime.strptime(cleaned, fmt)
            if fmt in _DATE_ONLY_FORMATS:
                suffix = "23:59:59" if default_end_of_day else "00:00:00"
                return dt.strftime(f"%Y-%m-%d {suffix}")
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"{field_label}格式不正确（当前值：{raw}），请使用 YYYY-MM-DD HH:MM:SS 格式",
    )


def normalize_date_str(
    raw: Optional[Union[str, datetime, date]],
    field_label: str = "日期",
) -> str:
    """将输入规范化为 MySQL DATE (`YYYY-MM-DD`)，空值默认当日，非法时抛 HTTP 400。"""
    if raw is None:
        return date.today().isoformat()
    if isinstance(raw, datetime):
        return raw.date().isoformat()
    if isinstance(raw, date):
        return raw.isoformat()

    text = str(raw).strip()
    if not text:
        return date.today().isoformat()

    cleaned = re.split(r"[Tt\s]", text, maxsplit=1)[0].strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).date().isoformat()
        except ValueError:
            continue

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"{field_label}格式不正确（当前值：{raw}），请使用 YYYY-MM-DD 格式",
    )


def to_iso(val: Any) -> Optional[str]:
    """将 datetime/date/非空字符串统一转为标准时间文本，空值返回 None。"""
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(val, date):
        return val.isoformat()
    text = str(val).strip()
    return text or None


def to_float(val: Any, default: float = 0.0, ndigits: Optional[int] = None) -> float:
    """安全转为浮点数，可选四舍五入。"""
    if val is None or isinstance(val, bool):
        num = float(default)
    else:
        try:
            num = float(val)
        except (TypeError, ValueError):
            num = float(default)
    return round(num, ndigits) if ndigits is not None else num


def to_int(val: Any, default: int = 0) -> int:
    """安全转为整数（兼容浮点/数字字符串）。"""
    if val is None or isinstance(val, bool):
        return int(default)
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return int(default)


def first_non_empty(*values: Any, default: str = "") -> str:
    """返回首个去除空白后非空的字符串值，否则返回 default。"""
    for value in values:
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return default


def normalize_filter(value: Optional[str], *, uppercase: bool = True) -> Optional[str]:
    """标准化筛选参数，空值或 'ALL' 返回 None。"""
    cleaned = first_non_empty(value)
    if not cleaned or cleaned.upper() == "ALL":
        return None
    return cleaned.upper() if uppercase else cleaned


def escape_like_pattern(keyword: str) -> str:
    """转义 SQL LIKE 通配符并返回 `%keyword%` 参数模板。"""
    escaped = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def parse_json_maybe(raw: Any, *, fallback_raw: bool = True, default: Any = None) -> Any:
    """反序列化 JSON 文本；解析失败时按 fallback_raw 返回原串或 default。"""
    if raw is None:
        return default
    if isinstance(raw, (dict, list)):
        return raw
    text = str(raw).strip()
    if not text:
        return default
    try:
        return json.loads(text)
    except Exception:
        return text if fallback_raw else default


def mask_phone(phone: Optional[str]) -> Optional[str]:
    """手机号脱敏为前 3 后 4 格式（如 `159****1007`）。"""
    if phone is None:
        return None
    raw = str(phone).strip()
    if not raw:
        return None
    if len(raw) >= 7:
        return f"{raw[:3]}****{raw[-4:]}"
    if len(raw) >= 4:
        return f"{raw[0]}****{raw[-2:]}"
    return "****"


def mask_real_name(name: Any) -> str:
    """姓名脱敏（保留首尾字）。"""
    s = str(name or "").strip()
    if len(s) <= 1:
        return "*"
    if len(s) == 2:
        return f"{s[0]}*"
    return f"{s[0]}{'*' * (len(s) - 2)}{s[-1]}"


def resolve_user_class_id(user: Dict[str, Any]) -> int:
    """从用户字典解析所属班级 ID（兜底返回 1）。"""
    return int(user.get("class_id") or 1)


def ensure_same_class(
    row_class_id: Any,
    user: Dict[str, Any],
    detail: str = "无权跨班级操作该记录",
) -> None:
    """校验记录与当前用户同班，否则抛 HTTP 403。"""
    if row_class_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)
    try:
        target_class_id = int(row_class_id)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail) from exc
    if target_class_id != resolve_user_class_id(user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def require_actor_id(
    user: Dict[str, Any],
    field: str,
    detail: Optional[str] = None,
) -> int:
    """从当前用户上下文提取指定身份主键（student_id/committee_id/teacher_id），缺失抛 HTTP 403。"""
    val = user.get(field) if user else None
    if not val:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail or _ACTOR_DEFAULT_DETAILS.get(field, f"当前身份缺少必要标识 {field}"),
        )
    return int(val)


def is_counselor_user(user: Dict[str, Any]) -> bool:
    """判断当前用户是否为专职辅导员。"""
    if not user:
        return False
    return (
        user.get("role") == "TEACHER"
        and str(user.get("teacher_role_type") or user.get("role_type") or "").upper() == "COUNSELOR"
    )


def clamp_pagination(
    limit: Optional[int],
    offset: Optional[int],
    default_limit: int = 50,
    max_limit: int = 200,
) -> Tuple[int, int]:
    """将分页参数钳制为合法范围：limit ∈ [1, max_limit]，offset >= 0。"""
    safe_max = max(1, int(max_limit))
    raw_limit = default_limit if limit is None else int(limit)
    return max(1, min(raw_limit, safe_max)), max(0, 0 if offset is None else int(offset))


def build_pagination_meta(total: int, limit: int, offset: int) -> Dict[str, Any]:
    """构造标准分页元信息字典。"""
    safe_total = max(0, int(total))
    safe_limit = max(1, int(limit))
    safe_offset = max(0, int(offset))
    return {
        "total": safe_total,
        "limit": safe_limit,
        "offset": safe_offset,
        "has_more": (safe_offset + safe_limit) < safe_total,
    }


def parse_approval_decision(
    decision: str,
    *,
    invalid_detail: str = "审批决定必须为 APPROVED（批准）或 REJECTED（驳回）",
) -> str:
    """统一规范审批动作：APPROVE/APPROVED -> APPROVED，REJECT/REJECTED -> REJECTED。"""
    norm = str(decision or "").strip().upper()
    if norm in {"APPROVE", "APPROVED"}:
        return "APPROVED"
    if norm in {"REJECT", "REJECTED"}:
        return "REJECTED"
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=invalid_detail,
    )


def sql_in_placeholders(count: int) -> str:
    """生成安全参数化 SQL IN 占位符串（如 count=3 -> '%s, %s, %s'）。"""
    n = int(count)
    if n <= 0:
        raise ValueError(f"sql_in_placeholders 需要正整数 count，当前收到: {count}")
    return ", ".join(["%s"] * n)


def auto_close_expired_activities_throttled(
    ttl_seconds: float = _AUTO_CLOSE_TTL_SECONDS,
) -> bool:
    """单例 60s 线程安全节流器：定期调用 sp_auto_close_expired_activities 自动归档过期活动与投票。"""
    global _LAST_AUTO_CLOSE_MONOTONIC
    now = time.monotonic()
    if _LAST_AUTO_CLOSE_MONOTONIC > 0.0 and (now - _LAST_AUTO_CLOSE_MONOTONIC) < ttl_seconds:
        return False
    with _AUTO_CLOSE_LOCK:
        now = time.monotonic()
        if _LAST_AUTO_CLOSE_MONOTONIC > 0.0 and (now - _LAST_AUTO_CLOSE_MONOTONIC) < ttl_seconds:
            return False
        _LAST_AUTO_CLOSE_MONOTONIC = now

    try:
        from backend.db import execute_write

        execute_write(
            "CALL sp_auto_close_expired_activities(@ca, @cp)",
            tag="节流惰性巡检自动归档已过期活动与评优投票 (60s TTL)",
        )
        return True
    except Exception as exc:
        logger.warning(
            "惰性巡检 sp_auto_close_expired_activities 执行失败 (%s): %s",
            type(exc).__name__,
            exc,
        )
        return False


__all__ = [
    "normalize_datetime_str",
    "normalize_date_str",
    "to_iso",
    "to_float",
    "to_int",
    "first_non_empty",
    "normalize_filter",
    "escape_like_pattern",
    "parse_json_maybe",
    "mask_phone",
    "mask_real_name",
    "resolve_user_class_id",
    "ensure_same_class",
    "require_actor_id",
    "is_counselor_user",
    "clamp_pagination",
    "build_pagination_meta",
    "parse_approval_decision",
    "sql_in_placeholders",
    "auto_close_expired_activities_throttled",
]
