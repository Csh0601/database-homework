"""双模认证（JWT + 演示沙盒角色切换）与 RBAC 权限守卫。"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.db import load_project_env, query_all, query_one

load_project_env()

JWT_SECRET_KEY: str = (
    os.environ.get("JWT_SECRET_KEY")
    or "ieee202401-honor-class-affairs-platform-jwt-secret-2026"
)
JWT_ALGORITHM: str = os.environ.get("JWT_ALGORITHM") or "HS256"
JWT_EXPIRE_HOURS: int = int(os.environ.get("JWT_EXPIRE_HOURS") or "24")

_bearer_scheme = HTTPBearer(auto_error=False)
_PBKDF2_SCHEME: str = "pbkdf2_sha256"
_PBKDF2_ITERATIONS: int = 120_000
_PBKDF2_CURRENT_PREFIX: str = f"{_PBKDF2_SCHEME}${_PBKDF2_ITERATIONS}$"

PRESET_ROLE_MAP: Dict[str, Dict[str, str]] = {
    "committee_monitor": {"kind": "STUDENT", "account": "2024401016", "force_role": "COMMITTEE"},
    "monitor": {"kind": "STUDENT", "account": "2024401016", "force_role": "COMMITTEE"},
    "committee": {"kind": "STUDENT", "account": "2024401016", "force_role": "COMMITTEE"},
    "committee_finance": {"kind": "STUDENT", "account": "2024012007", "force_role": "COMMITTEE"},
    "finance": {"kind": "STUDENT", "account": "2024012007", "force_role": "COMMITTEE"},
    "life_committee": {"kind": "STUDENT", "account": "2024012007", "force_role": "COMMITTEE"},
    "committee_study": {"kind": "STUDENT", "account": "2024401027", "force_role": "COMMITTEE"},
    "study_committee": {"kind": "STUDENT", "account": "2024401027", "force_role": "COMMITTEE"},
    "study": {"kind": "STUDENT", "account": "2024401027", "force_role": "COMMITTEE"},
    "student_rep": {"kind": "STUDENT", "account": "2024150065", "force_role": "STUDENT"},
    "student": {"kind": "STUDENT", "account": "2024150065", "force_role": "STUDENT"},
    "counselor": {"kind": "TEACHER", "account": "T2024001", "force_role": "TEACHER"},
    "teacher": {"kind": "TEACHER", "account": "T2024001", "force_role": "TEACHER"},
    "head_teacher": {"kind": "TEACHER", "account": "T2016001", "force_role": "TEACHER"},
    "monitor_2025": {"kind": "STUDENT", "account": "2025681126", "force_role": "COMMITTEE"},
    "student_2025": {"kind": "STUDENT", "account": "2025681117", "force_role": "STUDENT"},
    "monitor_2026": {"kind": "STUDENT", "account": "2026681134", "force_role": "COMMITTEE"},
    "student_2026": {"kind": "STUDENT", "account": "2026681156", "force_role": "STUDENT"},
}

ROLE_TO_DB_ROLE: Dict[str, str] = {
    "COMMITTEE": "role_committee",
    "STUDENT": "role_student",
    "TEACHER": "role_teacher",
}

_ROLE_TYPE_CN_MAP: Dict[str, str] = {
    "HEAD_TEACHER": "班主任",
    "COUNSELOR": "辅导员",
    "ACADEMIC_ADVISOR": "学业导师",
    "MENTOR": "学业导师",
}

_ROLE_DISPLAY_CN: Dict[str, str] = {
    "COMMITTEE": "班委管理员 (COMMITTEE)",
    "STUDENT": "本班学生 (STUDENT)",
    "TEACHER": "指导教师 (TEACHER)",
}

_STUDENT_SAFE_COLUMNS = (
    "s.student_id, s.class_id, s.student_no, s.real_name, s.gender, "
    "s.phone, s.email, s.dorm_room, s.political_status, "
    "s.activity_points, s.account_status, s.avatar_color, "
    "s.mentor_teacher_id, s.mentor_remark, "
    "mt.real_name AS mentor_name, mt.title_name AS mentor_title, "
    "ci.class_code, ci.class_name, ci.grade_year"
)
_COMMITTEE_EXTRA_COLUMNS = (
    "cm.committee_id, cm.position_name, cm.perm_scope, "
    "cm.term_name, cm.duty_desc, cm.is_active AS committee_is_active"
)
_TEACHER_SAFE_COLUMNS = (
    "t.teacher_id, t.class_id, t.teacher_no, t.real_name, t.role_type, "
    "t.title_name, t.phone, t.email, t.office_room, t.research_area, "
    "ci.class_code, ci.class_name, ci.grade_year"
)
_SENSITIVE_PROFILE_KEYS = frozenset({"password_hash", "pwd_hash", "password"})


def hash_password(plain: str) -> str:
    """使用 16 字节随机盐计算 PBKDF2-SHA256 密码哈希。"""
    salt_hex = secrets.token_hex(16)
    digest_hex = hashlib.pbkdf2_hmac(
        "sha256",
        (plain or "").encode("utf-8"),
        bytes.fromhex(salt_hex),
        _PBKDF2_ITERATIONS,
    ).hex()
    return f"{_PBKDF2_SCHEME}${_PBKDF2_ITERATIONS}${salt_hex}${digest_hex}"


def verify_password(plain: str, stored_hash: Optional[str]) -> bool:
    """常量时间校验明文密码（兼容 PBKDF2-SHA256 与历史 SHA-256 摘要）。"""
    if plain is None or not stored_hash:
        return False
    stored = str(stored_hash).strip()
    if not stored:
        return False

    plain_bytes = plain.encode("utf-8")
    if stored.startswith(f"{_PBKDF2_SCHEME}$"):
        parts = stored.split("$")
        if len(parts) != 4:
            return False
        scheme, iter_str, salt_hex, expected_hex = parts
        if scheme != _PBKDF2_SCHEME or not salt_hex or not expected_hex:
            return False
        try:
            iterations = int(iter_str)
            if iterations <= 0:
                return False
            salt_bytes = bytes.fromhex(salt_hex)
        except ValueError:
            return False
        computed_hex = hashlib.pbkdf2_hmac("sha256", plain_bytes, salt_bytes, iterations).hex()
        return hmac.compare_digest(computed_hex.lower(), expected_hex.lower())

    legacy_hex = hashlib.sha256(plain_bytes).hexdigest()
    return hmac.compare_digest(legacy_hex.lower(), stored.lower())


def needs_password_rehash(stored_hash: Optional[str]) -> bool:
    return not stored_hash or not str(stored_hash).strip().startswith(_PBKDF2_CURRENT_PREFIX)


def normalize_person_name(raw: str) -> str:
    """将姓名中的异体分隔点统一规范为标准中圆点 `·`。"""
    s = (raw or "").strip()
    for ch in (".", "•", "・", "∙", "⋅", "．"):
        s = s.replace(ch, "·")
    return s


def _format_class_row(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "class_id": int(row["class_id"]),
        "class_code": str(row["class_code"]),
        "class_name": str(row["class_name"]),
        "grade_year": int(row["grade_year"]),
        "student_count": int(row["student_count"]),
    }


def load_available_classes(tag: str = "查询全平台可切换年级班级列表") -> List[Dict[str, Any]]:
    rows = query_all(
        "SELECT class_id, class_code, class_name, grade_year, student_count "
        "FROM class_info ORDER BY grade_year ASC, class_id ASC",
        tag=tag,
    )
    return [_format_class_row(r) for r in rows]


def _extract_first(row: Dict[str, Any], keys: tuple[str, ...]) -> str:
    for key in keys:
        if row.get(key):
            return str(row[key])
    return ""


def _build_student_or_committee_profile(
    row: Dict[str, Any],
    *,
    prefer_student_view: bool = False,
) -> Dict[str, Any]:
    committee_id = row.get("committee_id")
    is_active_committee = bool(committee_id and int(row.get("committee_is_active") or 0) == 1)
    role = "COMMITTEE" if (is_active_committee and not prefer_student_view) else "STUDENT"
    name = _extract_first(row, ("real_name", "name", "student_name", "teacher_name", "full_name"))
    position_name = row.get("position_name") if is_active_committee else None
    points = next(
        (row[k] for k in ("activity_points", "total_points", "honor_points", "points", "engagement_score") if row.get(k) is not None),
        0,
    )
    mentor_tid = row.get("mentor_teacher_id")
    dorm = row.get("dorm_room") or row.get("dormitory")

    return {
        "user_type": "STUDENT",
        "user_id": int(row["student_id"]),
        "account": str(row["student_no"]),
        "account_no": str(row["student_no"]),
        "username": str(row["student_no"]),
        "name": name,
        "real_name": name,
        "role": role,
        "db_role": ROLE_TO_DB_ROLE[role],
        "duty": position_name if (role == "COMMITTEE" and position_name) else "荣誉班学生",
        "role_label": f"班委 · {position_name}" if role == "COMMITTEE" and position_name else "荣誉班学生",
        "class_id": int(row.get("class_id") or 1),
        "class_code": row.get("class_code"),
        "class_name": row.get("class_name"),
        "grade_year": int(row["grade_year"]) if row.get("grade_year") is not None else None,
        "student_id": int(row["student_id"]),
        "student_no": str(row["student_no"]),
        "committee_id": int(committee_id) if is_active_committee else None,
        "position_name": position_name,
        "perm_scope": row.get("perm_scope") if is_active_committee else None,
        "term_name": row.get("term_name") if is_active_committee else None,
        "duty_desc": row.get("duty_desc") if is_active_committee else None,
        "is_committee": is_active_committee,
        "is_student": True,
        "is_teacher": False,
        "mentor_teacher_id": int(mentor_tid) if mentor_tid is not None else None,
        "mentor_name": row.get("mentor_name"),
        "mentor_title": row.get("mentor_title"),
        "mentor_remark": row.get("mentor_remark"),
        "teacher_id": None,
        "teacher_no": None,
        "role_type": None,
        "title": None,
        "title_name": None,
        "available_classes": [],
        "gender": row.get("gender"),
        "phone": row.get("phone") or row.get("mobile"),
        "email": row.get("email"),
        "dormitory": dorm,
        "dorm_room": dorm,
        "political_status": row.get("political_status"),
        "points": points,
        "activity_points": points,
        "avatar_color": row.get("avatar_color") or "#1E40AF",
        "status": row.get("account_status") or row.get("status") or "ACTIVE",
        "_password_hash": _extract_first(row, ("password_hash", "pwd_hash", "password")),
    }


def _build_teacher_profile(
    row: Dict[str, Any],
    *,
    available_classes: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    name = _extract_first(row, ("real_name", "name", "student_name", "teacher_name", "full_name"))
    role_type = str(row.get("role_type") or "TEACHER")
    title = row.get("title_name") or row.get("title") or row.get("academic_title")
    role_cn = _ROLE_TYPE_CN_MAP.get(role_type.upper(), "指导教师")
    office = row.get("office_room") or row.get("office")

    return {
        "user_type": "TEACHER",
        "user_id": int(row["teacher_id"]),
        "account": str(row["teacher_no"]),
        "account_no": str(row["teacher_no"]),
        "username": str(row["teacher_no"]),
        "name": name,
        "real_name": name,
        "role": "TEACHER",
        "db_role": ROLE_TO_DB_ROLE["TEACHER"],
        "duty": role_cn,
        "role_label": f"{role_cn} · {title}" if title else role_cn,
        "class_id": int(row.get("class_id") or 1),
        "class_code": row.get("class_code"),
        "class_name": row.get("class_name"),
        "grade_year": int(row["grade_year"]) if row.get("grade_year") is not None else None,
        "student_id": None,
        "student_no": None,
        "committee_id": None,
        "position_name": role_cn,
        "perm_scope": "SUPERVISION",
        "term_name": None,
        "duty_desc": row.get("research_area"),
        "is_committee": False,
        "is_student": False,
        "is_teacher": True,
        "mentor_teacher_id": None,
        "mentor_name": None,
        "mentor_title": None,
        "mentor_remark": None,
        "teacher_id": int(row["teacher_id"]),
        "teacher_no": str(row["teacher_no"]),
        "role_type": role_type,
        "title": title,
        "title_name": title,
        "available_classes": available_classes if available_classes is not None else load_available_classes(),
        "gender": row.get("gender"),
        "phone": row.get("phone") or row.get("mobile"),
        "email": row.get("email"),
        "office": office,
        "office_room": office,
        "research_area": row.get("research_area"),
        "points": None,
        "activity_points": None,
        "avatar_color": "#6D28D9",
        "status": row.get("status") or "ACTIVE",
        "_password_hash": _extract_first(row, ("password_hash", "pwd_hash", "password")),
    }


def strip_private_fields(profile: Dict[str, Any]) -> Dict[str, Any]:
    """移除下划线前缀内部键及密码哈希键。"""
    return {
        k: v
        for k, v in profile.items()
        if not k.startswith("_") and k.lower() not in _SENSITIVE_PROFILE_KEYS
    }


def load_student_by_no(
    student_no: str,
    *,
    prefer_student_view: bool = False,
    include_password: bool = False,
    tag: str = "认证查询学生与班委档案",
) -> Optional[Dict[str, Any]]:
    student_cols = f"{_STUDENT_SAFE_COLUMNS}, s.password_hash" if include_password else _STUDENT_SAFE_COLUMNS
    row = query_one(
        f"""
        SELECT {student_cols}, {_COMMITTEE_EXTRA_COLUMNS}
        FROM student s
        JOIN class_info ci ON ci.class_id = s.class_id
        LEFT JOIN teacher mt ON mt.teacher_id = s.mentor_teacher_id
        LEFT JOIN committee_member cm ON cm.student_id = s.student_id AND cm.is_active = 1
        WHERE s.student_no = %s
        ORDER BY CASE WHEN cm.perm_scope = 'ALL' THEN 0 ELSE 1 END, cm.committee_id ASC
        LIMIT 1
        """,
        (student_no,),
        tag=tag,
    )
    return _build_student_or_committee_profile(row, prefer_student_view=prefer_student_view) if row else None


def load_committee_by_position(
    position_name: str,
    fallback_name: Optional[str] = None,
    tag: str = "按班委职务定位演示账号",
) -> Optional[Dict[str, Any]]:
    base_sql = (
        f"SELECT {_STUDENT_SAFE_COLUMNS}, {_COMMITTEE_EXTRA_COLUMNS} "
        "FROM committee_member cm "
        "INNER JOIN student s ON s.student_id = cm.student_id "
        "JOIN class_info ci ON ci.class_id = s.class_id "
        "LEFT JOIN teacher mt ON mt.teacher_id = s.mentor_teacher_id "
        "WHERE cm.is_active = 1 AND "
    )
    row = query_one(
        base_sql + "cm.position_name = %s ORDER BY s.class_id ASC, cm.committee_id ASC LIMIT 1",
        (position_name,),
        tag=tag,
    )
    if row:
        return _build_student_or_committee_profile(row, prefer_student_view=False)

    if fallback_name:
        row2 = query_one(
            base_sql + "cm.position_name LIKE %s ORDER BY s.class_id ASC, cm.committee_id ASC LIMIT 1",
            (f"%{position_name[:2]}%",),
            tag=tag,
        )
        if row2:
            return _build_student_or_committee_profile(row2, prefer_student_view=False)
    return None


def load_teacher_by_identifier(
    identifier: str,
    *,
    include_password: bool = False,
    tag: str = "认证查询教师档案（工号或真实姓名）",
) -> Optional[Dict[str, Any]]:
    raw = (identifier or "").strip()
    if not raw:
        return None
    teacher_cols = f"{_TEACHER_SAFE_COLUMNS}, t.password_hash" if include_password else _TEACHER_SAFE_COLUMNS
    row = query_one(
        f"""
        SELECT {teacher_cols}
        FROM teacher t
        JOIN class_info ci ON ci.class_id = t.class_id
        WHERE t.teacher_no = %s OR t.real_name = %s
        ORDER BY t.teacher_id ASC
        LIMIT 1
        """,
        (raw, normalize_person_name(raw)),
        tag=tag,
    )
    return _build_teacher_profile(row) if row else None


def load_teacher_by_no(
    teacher_no: str,
    *,
    include_password: bool = False,
    tag: str = "认证查询教师档案",
) -> Optional[Dict[str, Any]]:
    return load_teacher_by_identifier(teacher_no, include_password=include_password, tag=tag)


def resolve_actor_from_db(
    actor_identifier: str,
    *,
    login_type: Optional[str] = None,
    tag: str = "解析角色身份档案",
) -> Optional[Dict[str, Any]]:
    key = (actor_identifier or "").strip()
    if not key:
        return None

    preset = PRESET_ROLE_MAP.get(key.lower())
    if preset:
        kind = preset["kind"]
        if kind == "TEACHER":
            return load_teacher_by_identifier(preset["account"], tag=tag)
        if kind == "POSITION":
            return load_committee_by_position(preset["position_name"], fallback_name=preset.get("fallback_name"), tag=tag)
        return load_student_by_no(preset["account"], prefer_student_view=(preset.get("force_role") == "STUDENT"), tag=tag)

    normalized_type = (login_type or "").strip().upper()
    if normalized_type == "TEACHER" or key.upper().startswith("T") or not key.isdigit():
        teacher = load_teacher_by_identifier(key, tag=tag)
        if teacher or normalized_type == "TEACHER":
            return teacher

    student = load_student_by_no(key, prefer_student_view=(normalized_type == "STUDENT"), tag=tag)
    return student or load_teacher_by_identifier(key, tag=tag)


def create_access_token(
    user_profile: Dict[str, Any],
    expires_hours: Optional[int] = None,
) -> str:
    exp_hours = expires_hours if expires_hours is not None else JWT_EXPIRE_HOURS
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "sub": str(user_profile["account"]),
        "user_type": user_profile["user_type"],
        "user_id": user_profile["user_id"],
        "role": user_profile["role"],
        "db_role": user_profile.get("db_role"),
        "name": user_profile.get("name"),
        "student_id": user_profile.get("student_id"),
        "student_no": user_profile.get("student_no"),
        "committee_id": user_profile.get("committee_id"),
        "position_name": user_profile.get("position_name"),
        "perm_scope": user_profile.get("perm_scope"),
        "teacher_id": user_profile.get("teacher_id"),
        "teacher_no": user_profile.get("teacher_no"),
        "role_type": user_profile.get("role_type"),
        "class_id": user_profile.get("class_id", 1),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=exp_hours)).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    try:
        return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="登录凭证已过期，请重新登录或切换演示角色",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的认证令牌 (Invalid JWT Token)",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def _apply_teacher_class_override(user: Dict[str, Any], request: Request) -> Dict[str, Any]:
    """教师携带有效 X-Class-Id 请求头时，动态切换当前请求的班级上下文。"""
    if str(user.get("role") or "").upper() != "TEACHER":
        return user
    raw_x_cid = (request.headers.get("X-Class-Id") or "").strip()
    if not raw_x_cid:
        return user
    try:
        target_cid = int(raw_x_cid)
    except ValueError:
        return user

    avail = user.get("available_classes") or []
    matched = next((c for c in avail if int(c.get("class_id") or 0) == target_cid), None)
    if matched is None:
        row = query_one(
            "SELECT class_id, class_code, class_name, grade_year, student_count FROM class_info WHERE class_id = %s",
            (target_cid,),
            tag="核验 X-Class-Id 教师跨年级切换目标班级",
        )
        if row:
            matched = _format_class_row(row)

    if matched is not None:
        user["class_id"] = int(matched["class_id"])
        user["class_code"] = matched["class_code"]
        user["class_name"] = matched["class_name"]
        user["grade_year"] = int(matched["grade_year"])
        request.state.x_class_id = int(matched["class_id"])
    return user


def _finalize_request_user(profile: Dict[str, Any], request: Request) -> Dict[str, Any]:
    clean_user = _apply_teacher_class_override(strip_private_fields(profile), request)
    request.state.user = clean_user
    return clean_user


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    x_demo_actor: Optional[str] = Header(default=None, alias="X-Demo-Actor"),
) -> Dict[str, Any]:
    """解析 Bearer JWT 或 X-Demo-Actor 沙盒身份并核验库内最新状态。"""
    if credentials and credentials.scheme.lower() == "bearer" and credentials.credentials:
        claims = decode_access_token(credentials.credentials)
        account = str(claims.get("sub") or "")
        if str(claims.get("user_type") or "") == "TEACHER":
            profile = load_teacher_by_identifier(account, tag="JWT 校验加载教师身份")
        else:
            profile = load_student_by_no(
                account,
                prefer_student_view=(str(claims.get("role") or "") == "STUDENT"),
                tag="JWT 校验加载学生/班委身份",
            )
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"令牌对应的数据库用户不存在或已失效 ({account})",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if str(profile.get("status") or "ACTIVE").upper() == "SUSPENDED":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="该账户当前处于冻结状态 (SUSPENDED)，请联系班主任或辅导员处理",
            )
        return _finalize_request_user(profile, request)

    if x_demo_actor:
        profile = resolve_actor_from_db(x_demo_actor, tag="沙盒请求头解析角色身份")
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"未找到沙盒演示角色对应的数据库账户: {x_demo_actor}",
            )
        return _finalize_request_user(profile, request)

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="未登录或缺少认证凭证（请携带 Bearer Token 或使用顶栏演示角色秒切器）",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_optional_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    x_demo_actor: Optional[str] = Header(default=None, alias="X-Demo-Actor"),
) -> Optional[Dict[str, Any]]:
    if not credentials and not x_demo_actor:
        return None
    return get_current_user(request=request, credentials=credentials, x_demo_actor=x_demo_actor)


def require_roles(*allowed_roles: str) -> Callable[..., Dict[str, Any]]:
    normalized = {r.strip().upper() for r in allowed_roles if r}

    def _role_checker(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        user_role = str(current_user.get("role") or "").upper()
        if user_role not in normalized:
            expected_str = " / ".join(_ROLE_DISPLAY_CN.get(r, r) for r in allowed_roles)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"RBAC 权限拦截：当前身份为「{current_user.get('name')} ({user_role})」，此操作仅限 {expected_str} 执行",
            )
        return current_user

    return _role_checker


def require_committee(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if str(current_user.get("role") or "").upper() != "COMMITTEE" or not current_user.get("committee_id"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"RBAC 权限拦截：当前身份为「{current_user.get('name')}」，此操作仅限在任班委管理员 (COMMITTEE) 执行",
        )
    return current_user


def require_teacher(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if str(current_user.get("role") or "").upper() != "TEACHER" or not current_user.get("teacher_id"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"RBAC 权限拦截：当前身份为「{current_user.get('name')}」，此操作仅限指导教师/班主任 (TEACHER) 执行",
        )
    return current_user


def require_student_or_committee(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    user_role = str(current_user.get("role") or "").upper()
    if user_role not in {"STUDENT", "COMMITTEE"} or not current_user.get("student_id"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"RBAC 权限拦截：当前身份为「{current_user.get('name')}」，此操作仅限本班在籍学生或班委参与",
        )
    return current_user


# 确保 `backend.auth` 与 `auth` 共享同一模块单例
sys.modules.setdefault("auth", sys.modules[__name__])
sys.modules.setdefault("backend.auth", sys.modules[__name__])
