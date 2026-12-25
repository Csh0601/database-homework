"""
scripts/verify_enterprise_security.py
=====================================
企业级安全与高可用自动化攻防验收套件（零数据库污染、可重复运行）。

覆盖 6 大攻防测试组（>= 30 项断言）：
  Group 1: HTTP 安全响应头与全链路 X-Request-Id 审计（含 /docs CSP 豁免与防头注入清洗）
  Group 2: K8s/工业就绪探针与连接池指标核验 (/api/health/ready)
  Group 3: JWT 抗篡改与算法降级攻防（alg:none / HS384 / 篡改 payload / >4096B / 未来 iat / 过期 exp）
  Group 4: 畸形输入、边界载荷与跨班越权攻防（空字节、NaN/Infinity、负值、舍入归零、布尔、超大分页、非法枚举、X-Class-Id 伪造、跨班请假）
  Group 5: 生产启动弱 JWT 密钥强守卫校验（独立子进程隔离校验）
  Group 6: 多维度限流器（独立临时实例）与错误响应脱敏防泄密验证

Usage:
    python scripts/verify_enterprise_security.py
    python scripts/verify_enterprise_security.py --base-url http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
_HEX16_RE = re.compile(r"^[0-9a-f]{16}$")


@dataclass
class AssertionResult:
    group: str
    name: str
    passed: bool
    detail: str


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_json(obj: Dict[str, Any]) -> str:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return _b64url_encode(raw)


def _sign_hmac_jwt(
    header: Dict[str, Any],
    payload: Dict[str, Any],
    secret: str,
    digestmod: Any = hashlib.sha256,
) -> str:
    h_b64 = _b64url_json(header)
    p_b64 = _b64url_json(payload)
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, digestmod).digest()
    return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}"


class EnterpriseSecurityVerifier:
    """零数据库污染的企业级安全与高可用自动化攻防验证器。"""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.results: List[AssertionResult] = []
        self.student_token: str = ""
        self.student_user: Dict[str, Any] = {}
        self.counselor_token: str = ""
        self.counselor_user: Dict[str, Any] = {}
        self.initial_core_tables: Optional[Dict[str, Any]] = None

    def _record(self, group: str, name: str, passed: bool, detail: str) -> None:
        self.results.append(
            AssertionResult(group=group, name=name, passed=bool(passed), detail=detail)
        )
        tag = "PASS" if passed else "FAIL"
        print(f"[{tag}] [{group}] {name} -> {detail}")

    def _request(
        self,
        method: str,
        path: str,
        *,
        token: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
        json_body: Any = None,
        raw_body: Optional[bytes] = None,
        content_type: Optional[str] = None,
        timeout: float = 15.0,
    ) -> Tuple[int, Dict[str, str], str, Any]:
        url = f"{self.base_url}{path}"
        req_headers: Dict[str, str] = {"Accept": "application/json, text/html;q=0.9, */*;q=0.8"}
        if token is not None:
            req_headers["Authorization"] = f"Bearer {token}"
        if headers:
            req_headers.update(headers)

        data_bytes: Optional[bytes] = None
        if raw_body is not None:
            data_bytes = raw_body
            req_headers.setdefault("Content-Type", content_type or "application/json")
        elif json_body is not None:
            data_bytes = json.dumps(json_body, ensure_ascii=False).encode("utf-8")
            req_headers.setdefault("Content-Type", content_type or "application/json")

        req = urllib.request.Request(
            url=url,
            data=data_bytes,
            headers=req_headers,
            method=method.upper(),
        )
        resp_headers: Dict[str, str] = {}
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw_text = resp.read().decode("utf-8", errors="replace")
                status_code = resp.getcode()
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
        except urllib.error.HTTPError as exc:
            raw_text = exc.read().decode("utf-8", errors="replace")
            status_code = exc.code
            if exc.headers:
                resp_headers = {k.lower(): v for k, v in exc.headers.items()}
        except urllib.error.URLError as exc:
            raise RuntimeError(f"无法连接目标服务 {url}: {exc}") from exc

        try:
            parsed = json.loads(raw_text) if raw_text else None
        except json.JSONDecodeError:
            parsed = None

        return status_code, resp_headers, raw_text, parsed

    def _login_user(self, account: str, password: str) -> Tuple[int, Dict[str, Any], str]:
        code, _, raw_text, parsed = self._request(
            "POST",
            "/api/auth/login",
            json_body={"account": account, "password": password},
        )
        return code, parsed if isinstance(parsed, dict) else {}, raw_text

    # ------------------------------------------------------------------
    # Group 1: HTTP 安全响应头与全链路 X-Request-Id 审计
    # ------------------------------------------------------------------
    def run_group_1_security_headers_and_request_id(self) -> None:
        group = "Group 1: HTTP安全头与X-Request-Id"

        # 先登录普通学生用于 /api/auth/me 认证访问（不触发 401 也可同时检验已鉴权路由）
        code_stu, data_stu, raw_stu = self._login_user("2024150065", "123456")
        if code_stu == 200 and data_stu.get("token"):
            self.student_token = str(data_stu.get("token") or data_stu.get("access_token") or "")
            self.student_user = dict(data_stu.get("user") or {})

        endpoints: List[Tuple[str, Optional[str]]] = [
            ("/api/health", None),
            ("/api/health/ready", None),
            ("/api/auth/me", self.student_token or None),
            ("/", None),
        ]

        for path, tok in endpoints:
            status_code, hdrs, _, _ = self._request("GET", path, token=tok)
            xcto = hdrs.get("x-content-type-options", "")
            xfo = hdrs.get("x-frame-options", "")
            rp = hdrs.get("referrer-policy", "")
            pp = hdrs.get("permissions-policy", "")
            csp = hdrs.get("content-security-policy", "")

            headers_ok = (
                status_code == 200
                and xcto.lower() == "nosniff"
                and xfo.upper() == "DENY"
                and bool(rp.strip())
                and bool(pp.strip())
                and "object-src 'none'" in csp
                and "frame-ancestors 'none'" in csp
            )
            self._record(
                group,
                f"安全响应头全量核验 GET {path}",
                headers_ok,
                (
                    f"HTTP {status_code}, XCTO={xcto!r}, XFO={xfo!r}, "
                    f"RP={rp!r}, PP={'set' if pp else 'missing'}, "
                    f"CSP_strict={'object-src' in csp and 'frame-ancestors' in csp}"
                ),
            )

        # /docs 豁免阻断型 CSP，但仍保留基础安全头与 X-Request-Id
        docs_code, docs_hdrs, _, _ = self._request("GET", "/docs")
        docs_csp = docs_hdrs.get("content-security-policy")
        docs_ok = (
            docs_code == 200
            and docs_csp is None
            and docs_hdrs.get("x-content-type-options", "").lower() == "nosniff"
            and docs_hdrs.get("x-frame-options", "").upper() == "DENY"
        )
        self._record(
            group,
            "Swagger UI /docs 豁免阻断型 CSP",
            docs_ok,
            f"HTTP {docs_code}, CSP={docs_csp!r}, XFO={docs_hdrs.get('x-frame-options')!r}",
        )

        # 自动生成 16 位 hex X-Request-Id
        c_auto, h_auto, _, _ = self._request("GET", "/api/health")
        auto_req_id = h_auto.get("x-request-id", "")
        self._record(
            group,
            "自动生成 16 位 hex X-Request-Id",
            c_auto == 200 and bool(_HEX16_RE.fullmatch(auto_req_id)),
            f"HTTP {c_auto}, X-Request-Id={auto_req_id!r}",
        )

        # 合法自定义 X-Request-Id 原样透传
        custom_id = "probe-req-2026"
        c_custom, h_custom, _, _ = self._request(
            "GET", "/api/health", headers={"X-Request-Id": custom_id}
        )
        echoed_id = h_custom.get("x-request-id", "")
        self._record(
            group,
            "合法自定义 X-Request-Id 原样透传",
            c_custom == 200 and echoed_id == custom_id,
            f"HTTP {c_custom}, sent={custom_id!r}, got={echoed_id!r}",
        )

        # 非法特殊字符 X-Request-Id 在 HTTP 层被清洗替换（防头注入/日志污染）
        malicious_http_id = "evil; X-Injected: pwned/../../%0d%0a"
        c_bad, h_bad, _, _ = self._request(
            "GET", "/api/health", headers={"X-Request-Id": malicious_http_id}
        )
        sanitized_id = h_bad.get("x-request-id", "")
        self._record(
            group,
            "HTTP 非法特殊字符 X-Request-Id 自动清洗替换",
            (
                c_bad == 200
                and sanitized_id != malicious_http_id
                and bool(_HEX16_RE.fullmatch(sanitized_id))
            ),
            f"HTTP {c_bad}, sanitized={sanitized_id!r}",
        )

        # 直接验证 _resolve_request_id 对含真实 CRLF (\r\n) 换行符输入的清洗防头注入能力
        prev_level = logging.root.manager.disable
        logging.disable(logging.WARNING)
        try:
            from backend.main import _resolve_request_id
        finally:
            logging.disable(prev_level)

        crlf_payload = "probe-2026\r\nSet-Cookie: evil=1"
        crlf_sanitized = _resolve_request_id(crlf_payload)
        crlf_ok = (
            "\r" not in crlf_sanitized
            and "\n" not in crlf_sanitized
            and bool(_HEX16_RE.fullmatch(crlf_sanitized))
        )
        self._record(
            group,
            "带真实 CRLF 换行符 X-Request-Id 防头注入清洗",
            crlf_ok,
            f"sanitized={crlf_sanitized!r} (no CR/LF, 16-hex)",
        )

    # ------------------------------------------------------------------
    # Group 2: K8s/工业就绪探针与连接池指标核验
    # ------------------------------------------------------------------
    def run_group_2_readiness_probe(self) -> None:
        group = "Group 2: K8s就绪探针与连接池指标"

        code, _, raw_text, data = self._request("GET", "/api/health/ready")
        is_dict = isinstance(data, dict)
        self._record(
            group,
            "GET /api/health/ready 返回 HTTP 200 与 status=ready",
            code == 200 and is_dict and data.get("status") == "ready",
            f"HTTP {code}, status={data.get('status') if is_dict else raw_text[:120]!r}",
        )

        version_val = data.get("version") if is_dict else None
        self._record(
            group,
            "就绪探针版本号核验 (version == 12.0.0)",
            version_val == "12.0.0",
            f"version={version_val!r}",
        )

        db_metrics = data.get("db_metrics") if is_dict else None
        has_metrics = (
            isinstance(db_metrics, dict)
            and isinstance(db_metrics.get("total_queries"), int)
            and db_metrics["total_queries"] >= 0
            and isinstance(db_metrics.get("transient_retries"), int)
            and db_metrics["transient_retries"] >= 0
        )
        self._record(
            group,
            "db_metrics 包含 total_queries 与 transient_retries",
            has_metrics,
            (
                f"total_queries={db_metrics.get('total_queries')}, "
                f"transient_retries={db_metrics.get('transient_retries')}, "
                f"mode={db_metrics.get('pool_or_conn_mode')}"
                if isinstance(db_metrics, dict)
                else f"db_metrics={db_metrics!r}"
            ),
        )

        checks = data.get("checks") if is_dict else None
        core_tables = checks.get("core_tables") if isinstance(checks, dict) else None
        checks_ok = (
            isinstance(checks, dict)
            and checks.get("mysql") == "ok"
            and isinstance(core_tables, dict)
            and int(core_tables.get("class_info") or 0) >= 3
            and int(core_tables.get("student") or 0) > 0
            and int(core_tables.get("teacher") or 0) > 0
        )
        if isinstance(core_tables, dict):
            self.initial_core_tables = dict(core_tables)
        self._record(
            group,
            "核心基表可读性检查 (mysql=ok & core_tables 非空)",
            checks_ok,
            f"checks={checks!r}",
        )

    # ------------------------------------------------------------------
    # Group 3: JWT 抗篡改与算法降级攻防
    # ------------------------------------------------------------------
    def run_group_3_jwt_hardening(self) -> None:
        group = "Group 3: JWT抗篡改与算法降级攻防"

        from backend.auth import JWT_SECRET_KEY

        now_ts = int(time.time())
        base_claims: Dict[str, Any] = {
            "sub": "2024150065",
            "user_type": "STUDENT",
            "user_id": int(self.student_user.get("user_id") or 1),
            "role": "STUDENT",
            "class_id": 1,
            "iat": now_ts,
            "exp": now_ts + 3600,
        }

        # 1) alg: none 空签名令牌
        tok_alg_none_empty = f"{_b64url_json({'alg': 'none', 'typ': 'JWT'})}.{_b64url_json(base_claims)}."
        c1, _, _, d1 = self._request("GET", "/api/auth/me", token=tok_alg_none_empty)
        self._record(
            group,
            "拦截 alg:none 空签名令牌",
            c1 == 401,
            f"HTTP {c1}, detail={d1.get('detail') if isinstance(d1, dict) else d1!r}",
        )

        # 1b) alg: none 携带伪签名段令牌
        tok_alg_none_fake = f"{_b64url_json({'alg': 'none', 'typ': 'JWT'})}.{_b64url_json(base_claims)}.fakesig"
        c1b, _, _, d1b = self._request("GET", "/api/auth/me", token=tok_alg_none_fake)
        self._record(
            group,
            "拦截 alg:none 伪签名令牌",
            c1b == 401,
            f"HTTP {c1b}, detail={d1b.get('detail') if isinstance(d1b, dict) else d1b!r}",
        )

        # 2) HS384 算法切换令牌（使用真实密钥签发，验证算法白名单严格锁定 HS256）
        tok_hs384 = _sign_hmac_jwt(
            {"alg": "HS384", "typ": "JWT"},
            base_claims,
            JWT_SECRET_KEY,
            digestmod=hashlib.sha384,
        )
        c2, _, _, d2 = self._request("GET", "/api/auth/me", token=tok_hs384)
        self._record(
            group,
            "拦截 HS384 算法降级/切换令牌",
            c2 == 401,
            f"HTTP {c2}, detail={d2.get('detail') if isinstance(d2, dict) else d2!r}",
        )

        # 3) 篡改真实 JWT payload 提权为 TEACHER 并复用原签名
        tampered_ok = False
        tampered_detail = "missing baseline student token"
        if self.student_token and self.student_token.count(".") == 2:
            h_seg, p_seg, s_seg = self.student_token.split(".")
            padded = p_seg + "=" * (-len(p_seg) % 4)
            decoded_payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
            decoded_payload["role"] = "TEACHER"
            decoded_payload["user_type"] = "TEACHER"
            decoded_payload["class_id"] = 2
            tampered_tok = f"{h_seg}.{_b64url_json(decoded_payload)}.{s_seg}"
            c3, _, _, d3 = self._request("GET", "/api/auth/me", token=tampered_tok)
            tampered_ok = c3 == 401
            tampered_detail = f"HTTP {c3}, detail={d3.get('detail') if isinstance(d3, dict) else d3!r}"
        self._record(group, "拦截篡改 payload 提权签名令牌", tampered_ok, tampered_detail)

        # 4) 超长 > 4096B 令牌（用真实密钥 HS256 合法签名，验证长度上限防 DoS）
        oversized_claims = {**base_claims, "padding_blob": "A" * 4500}
        tok_oversized = _sign_hmac_jwt(
            {"alg": "HS256", "typ": "JWT"},
            oversized_claims,
            JWT_SECRET_KEY,
            digestmod=hashlib.sha256,
        )
        c4, _, _, d4 = self._request("GET", "/api/auth/me", token=tok_oversized)
        self._record(
            group,
            f"拦截超长令牌 ({len(tok_oversized)}B > 4096B)",
            len(tok_oversized.encode("ascii")) > 4096 and c4 == 401,
            f"HTTP {c4}, len={len(tok_oversized)}B, detail={d4.get('detail') if isinstance(d4, dict) else d4!r}",
        )

        # 5) 未来超前 iat (+300s) 令牌（真实密钥 HS256 签发）
        future_iat_claims = {
            **base_claims,
            "iat": now_ts + 300,
            "exp": now_ts + 3600,
        }
        tok_future_iat = _sign_hmac_jwt(
            {"alg": "HS256", "typ": "JWT"},
            future_iat_claims,
            JWT_SECRET_KEY,
            digestmod=hashlib.sha256,
        )
        c5, _, _, d5 = self._request("GET", "/api/auth/me", token=tok_future_iat)
        self._record(
            group,
            "拦截未来超前 iat (+300s) 令牌",
            c5 == 401,
            f"HTTP {c5}, detail={d5.get('detail') if isinstance(d5, dict) else d5!r}",
        )

        # 6) 已过期 exp 令牌（真实密钥 HS256 签发）
        expired_claims = {
            **base_claims,
            "iat": now_ts - 7200,
            "exp": now_ts - 60,
        }
        tok_expired = _sign_hmac_jwt(
            {"alg": "HS256", "typ": "JWT"},
            expired_claims,
            JWT_SECRET_KEY,
            digestmod=hashlib.sha256,
        )
        c6, _, _, d6 = self._request("GET", "/api/auth/me", token=tok_expired)
        self._record(
            group,
            "拦截过期 exp 令牌",
            c6 == 401,
            f"HTTP {c6}, detail={d6.get('detail') if isinstance(d6, dict) else d6!r}",
        )

    # ------------------------------------------------------------------
    # Group 4: 畸形输入、边界载荷与跨班越权攻防
    # ------------------------------------------------------------------
    def run_group_4_input_validation_and_cross_class(self) -> None:
        group = "Group 4: 畸形输入、边界载荷与跨班越权"

        # 1) 登录普通学生 2024150065 与辅导员 T2024001
        c_stu, d_stu, raw_stu = self._login_user("2024150065", "123456")
        if c_stu == 200 and d_stu.get("token"):
            self.student_token = str(d_stu.get("token") or d_stu.get("access_token") or "")
            self.student_user = dict(d_stu.get("user") or {})
        stu_ok = (
            c_stu == 200
            and bool(self.student_token)
            and self.student_user.get("role") == "STUDENT"
            and int(self.student_user.get("class_id") or 0) == 1
        )
        self._record(
            group,
            "普通学生 2024150065 登录认证",
            stu_ok,
            f"HTTP {c_stu}, role={self.student_user.get('role')}, class_id={self.student_user.get('class_id')}"
            if stu_ok
            else f"HTTP {c_stu}, raw={raw_stu[:160]}",
        )

        c_t, d_t, raw_t = self._login_user("T2024001", "123456")
        if c_t == 200 and d_t.get("token"):
            self.counselor_token = str(d_t.get("token") or d_t.get("access_token") or "")
            self.counselor_user = dict(d_t.get("user") or {})
        t_ok = (
            c_t == 200
            and bool(self.counselor_token)
            and self.counselor_user.get("role") == "TEACHER"
        )
        self._record(
            group,
            "辅导员 T2024001 登录认证",
            t_ok,
            f"HTTP {c_t}, role={self.counselor_user.get('role')}, role_type={self.counselor_user.get('role_type')}"
            if t_ok
            else f"HTTP {c_t}, raw={raw_t[:160]}",
        )

        # 2) 空字节 \x00 注入（Query 参数）
        c_qnull1, _, _, d_qnull1 = self._request(
            "GET",
            "/api/activities?keyword=" + urllib.parse.quote("probe\x00inject"),
            token=self.student_token,
        )
        self._record(
            group,
            "Query 空字节 \\x00 注入拦截 (/api/activities)",
            c_qnull1 in (400, 422),
            f"HTTP {c_qnull1}, detail={d_qnull1.get('detail') if isinstance(d_qnull1, dict) else d_qnull1!r}",
        )

        c_qnull2, _, _, d_qnull2 = self._request(
            "GET",
            "/api/governance/notices?keyword=" + urllib.parse.quote("notice\x00null"),
            token=self.student_token,
        )
        self._record(
            group,
            "Query 空字节 \\x00 注入拦截 (/api/governance/notices)",
            c_qnull2 in (400, 422),
            f"HTTP {c_qnull2}, detail={d_qnull2.get('detail') if isinstance(d_qnull2, dict) else d_qnull2!r}",
        )

        # 3) 空字节 \x00 注入（JSON Body）
        c_bnull1, _, _, _ = self._request(
            "POST",
            "/api/finance/claims",
            token=self.student_token,
            json_body={
                "budget_id": 1,
                "claim_title": "空字节\x00注入测试",
                "claim_amount": 12.5,
                "claim_reason": "自动化安全探测",
            },
        )
        self._record(
            group,
            "JSON Body 空字节 \\x00 注入拦截 (/api/finance/claims)",
            c_bnull1 in (400, 422),
            f"HTTP {c_bnull1}",
        )

        c_bnull2, _, _, _ = self._request(
            "POST",
            "/api/governance/leaves",
            token=self.student_token,
            json_body={
                "leave_type": "PERSONAL",
                "start_time": "2026-12-28 09:00:00",
                "end_time": "2026-12-28 11:00:00",
                "destination": "校内实验室\x00注入",
                "emergency_contact": "紧急联系人 13800138000",
                "reason": "安全探测空字节拦截",
            },
        )
        self._record(
            group,
            "JSON Body 空字节 \\x00 注入拦截 (/api/governance/leaves)",
            c_bnull2 in (400, 422),
            f"HTTP {c_bnull2}",
        )

        # 4) 原始 JSON NaN / Infinity / -Infinity 精确返回 HTTP 400（绝非 500）
        for label, raw_num in (("NaN", "NaN"), ("Infinity", "Infinity"), ("-Infinity", "-Infinity")):
            raw_payload = (
                f'{{"budget_id": 1, "claim_title": "非有限浮点测试", '
                f'"claim_amount": {raw_num}, "claim_reason": "探测 {label} 防崩溃"}}'
            ).encode("utf-8")
            c_nf, _, raw_nf, d_nf = self._request(
                "POST",
                "/api/finance/claims",
                token=self.student_token,
                raw_body=raw_payload,
            )
            self._record(
                group,
                f"原始 JSON {label} 金额精确 HTTP 400 拦截（无 500 崩溃）",
                c_nf == 400,
                f"HTTP {c_nf}, detail={d_nf.get('detail') if isinstance(d_nf, dict) else raw_nf[:140]!r}",
            )

        # 5) 负金额、极小舍入归零金额 0.001、布尔值金额
        c_neg, _, _, _ = self._request(
            "POST",
            "/api/finance/claims",
            token=self.student_token,
            json_body={
                "budget_id": 1,
                "claim_title": "负金额测试",
                "claim_amount": -88.88,
                "claim_reason": "负金额边界探测",
            },
        )
        self._record(
            group,
            "负金额载荷拦截 (claim_amount=-88.88)",
            c_neg in (400, 422),
            f"HTTP {c_neg}",
        )

        c_tiny, _, _, d_tiny = self._request(
            "POST",
            "/api/finance/claims",
            token=self.student_token,
            json_body={
                "budget_id": 1,
                "claim_title": "极小舍入归零金额测试",
                "claim_amount": 0.001,
                "claim_reason": "舍入归零边界探测",
            },
        )
        self._record(
            group,
            "极小舍入归零金额拦截 (claim_amount=0.001)",
            c_tiny in (400, 422),
            f"HTTP {c_tiny}, detail={d_tiny.get('detail') if isinstance(d_tiny, dict) else d_tiny!r}",
        )

        c_bool, _, _, _ = self._request(
            "POST",
            "/api/finance/claims",
            token=self.student_token,
            json_body={
                "budget_id": 1,
                "claim_title": "布尔值金额测试",
                "claim_amount": True,
                "claim_reason": "布尔类型伪装数值探测",
            },
        )
        self._record(
            group,
            "布尔值金额载荷拦截 (claim_amount=true)",
            c_bool in (400, 422),
            f"HTTP {c_bool}",
        )

        # 6) 超大分页 limit=9999999 与非法状态枚举
        c_lim1, _, _, _ = self._request(
            "GET", "/api/activities?limit=9999999", token=self.student_token
        )
        self._record(
            group,
            "超大分页参数拦截 (/api/activities?limit=9999999)",
            c_lim1 in (400, 422),
            f"HTTP {c_lim1}",
        )

        c_lim2, _, _, _ = self._request(
            "GET", "/api/governance/notices?limit=9999999", token=self.student_token
        )
        self._record(
            group,
            "超大分页参数拦截 (/api/governance/notices?limit=9999999)",
            c_lim2 in (400, 422),
            f"HTTP {c_lim2}",
        )

        c_enum1, _, _, d_enum1 = self._request(
            "GET", "/api/activities?status=ILLEGAL_ENUM_VALUE", token=self.student_token
        )
        self._record(
            group,
            "非法活动状态枚举拦截 (/api/activities?status=ILLEGAL_ENUM_VALUE)",
            c_enum1 in (400, 422),
            f"HTTP {c_enum1}, detail={d_enum1.get('detail') if isinstance(d_enum1, dict) else d_enum1!r}",
        )

        c_enum2, _, _, d_enum2 = self._request(
            "GET", "/api/governance/leaves?status=ILLEGAL_LEAVE_STATE", token=self.student_token
        )
        self._record(
            group,
            "非法请假状态枚举拦截 (/api/governance/leaves?status=ILLEGAL_LEAVE_STATE)",
            c_enum2 in (400, 422),
            f"HTTP {c_enum2}, detail={d_enum2.get('detail') if isinstance(d_enum2, dict) else d_enum2!r}",
        )

        # 7) 普通学生伪造请求头 X-Class-Id: 2 仍强制锁定 class_id=1
        c_ov, _, _, d_ov = self._request(
            "GET",
            "/api/dashboard/overview?class_id=2",
            token=self.student_token,
            headers={"X-Class-Id": "2"},
        )
        ov_class_id = (
            d_ov.get("class_info", {}).get("class_id")
            if isinstance(d_ov, dict) and isinstance(d_ov.get("class_info"), dict)
            else None
        )
        ov_viewer_cid = (
            d_ov.get("viewer", {}).get("class_id")
            if isinstance(d_ov, dict) and isinstance(d_ov.get("viewer"), dict)
            else None
        )
        self._record(
            group,
            "普通学生伪造 X-Class-Id:2 访问 /api/dashboard/overview 强制锁定 class_id=1",
            c_ov == 200 and ov_class_id == 1 and ov_viewer_cid == 1,
            f"HTTP {c_ov}, class_info.class_id={ov_class_id}, viewer.class_id={ov_viewer_cid}",
        )

        c_act_stu, _, _, d_act_stu = self._request(
            "GET",
            "/api/activities",
            token=self.student_token,
            headers={"X-Class-Id": "2"},
        )
        stu_activities = d_act_stu.get("activities") if isinstance(d_act_stu, dict) else None
        stu_act_cids = (
            sorted({int(a.get("class_id")) for a in stu_activities if a.get("class_id") is not None})
            if isinstance(stu_activities, list)
            else []
        )
        self._record(
            group,
            "普通学生伪造 X-Class-Id:2 访问 /api/activities 强制锁定 class_id=1",
            c_act_stu == 200 and isinstance(stu_activities, list) and len(stu_activities) > 0 and stu_act_cids == [1],
            f"HTTP {c_act_stu}, count={len(stu_activities) if isinstance(stu_activities, list) else 0}, class_ids={stu_act_cids}",
        )

        # 8) 通过辅导员合法切换 X-Class-Id: 2 查询一个 2025 级活动 ID，测试普通学生跨班请假关联拦截
        c_act_c2, _, _, d_act_c2 = self._request(
            "GET",
            "/api/activities",
            token=self.counselor_token,
            headers={"X-Class-Id": "2"},
        )
        c2_activities = d_act_c2.get("activities") if isinstance(d_act_c2, dict) else []
        foreign_act = next(
            (a for a in (c2_activities or []) if int(a.get("class_id") or 0) == 2 and a.get("activity_id")),
            None,
        )
        foreign_act_id = int(foreign_act["activity_id"]) if foreign_act else None
        self._record(
            group,
            "辅导员合法切换 X-Class-Id:2 定位 2025 级跨班活动 ID",
            c_act_c2 == 200 and foreign_act_id is not None,
            f"HTTP {c_act_c2}, foreign_activity_id={foreign_act_id}",
        )

        if foreign_act_id is not None:
            c_xleave, _, raw_xl, d_xl = self._request(
                "POST",
                "/api/governance/leaves",
                token=self.student_token,
                json_body={
                    "activity_id": foreign_act_id,
                    "leave_type": "PERSONAL",
                    "start_time": "2026-12-28 09:00:00",
                    "end_time": "2026-12-28 11:00:00",
                    "destination": "校内自习室",
                    "emergency_contact": "紧急联系人 13800138000",
                    "reason": "跨班活动越权关联防线验证",
                },
            )
            self._record(
                group,
                f"普通学生请假关联 2025 级活动 (activity_id={foreign_act_id}) 精确 HTTP 403 拦截",
                c_xleave == 403,
                f"HTTP {c_xleave}, detail={d_xl.get('detail') if isinstance(d_xl, dict) else raw_xl[:140]!r}",
            )
        else:
            self._record(
                group,
                "普通学生请假关联 2025 级活动精确 HTTP 403 拦截",
                False,
                "未能在 class_id=2 找到测试活动 ID",
            )

    # ------------------------------------------------------------------
    # Group 5: 生产启动弱 JWT 密钥强守卫校验（独立子进程隔离）
    # ------------------------------------------------------------------
    def run_group_5_prod_jwt_secret_guard(self) -> None:
        group = "Group 5: 生产启动弱JWT密钥强守卫"

        def _spawn_auth_import(env_overrides: Dict[str, Optional[str]], code: str) -> subprocess.CompletedProcess[str]:
            env = dict(os.environ)
            env["PYTHONPATH"] = str(PROJECT_ROOT)
            env.pop("ALLOW_DEFAULT_JWT_IN_PROD", None)
            env.pop("JWT_SECRET", None)
            env.pop("JWT_SECRET_KEY", None)
            env.pop("JWT_ALGORITHM", None)
            for k, v in env_overrides.items():
                if v is None:
                    env.pop(k, None)
                else:
                    env[k] = v
            return subprocess.run(
                [sys.executable, "-c", code],
                cwd=str(PROJECT_ROOT),
                env=env,
                capture_output=True,
                text=True,
                timeout=20,
            )

        # Case 1: APP_ENV=production + 已知弱密钥 change-me-in-production -> 必须非零退出并抛 RuntimeError
        proc_weak = _spawn_auth_import(
            {
                "APP_ENV": "production",
                "JWT_SECRET_KEY": "change-me-in-production",
                "JWT_ALGORITHM": "HS256",
            },
            "import backend.auth",
        )
        weak_blocked = proc_weak.returncode != 0 and "RuntimeError" in proc_weak.stderr
        self._record(
            group,
            "APP_ENV=production + 弱密钥 change-me-in-production 阻断启动",
            weak_blocked,
            f"exit_code={proc_weak.returncode}, has_RuntimeError={'RuntimeError' in proc_weak.stderr}",
        )

        # Case 2: APP_ENV=production + 长度不足 32B 的短密钥 -> 必须非零退出并抛 RuntimeError
        proc_short = _spawn_auth_import(
            {
                "APP_ENV": "production",
                "JWT_SECRET_KEY": "short-key-less-than-32b",
                "JWT_ALGORITHM": "HS256",
            },
            "import backend.auth",
        )
        short_blocked = proc_short.returncode != 0 and "RuntimeError" in proc_short.stderr
        self._record(
            group,
            "APP_ENV=production + 短密钥 (<32B) 阻断启动",
            short_blocked,
            f"exit_code={proc_short.returncode}, has_RuntimeError={'RuntimeError' in proc_short.stderr}",
        )

        # Case 3: APP_ENV=production + 48 字节高熵随机密钥 -> 正常通过，退出码 0
        strong_secret = secrets.token_hex(24)  # 48 ASCII bytes
        proc_strong = _spawn_auth_import(
            {
                "APP_ENV": "production",
                "JWT_SECRET_KEY": strong_secret,
                "JWT_ALGORITHM": "HS256",
            },
            (
                "import backend.auth as a; "
                "st = a.SECURITY_CONFIG_STATUS; "
                "assert st['is_production'] is True; "
                "assert st['status'] == 'ok'; "
                "assert st['jwt_secret_length'] == 48; "
                "print('STRONG_JWT_GUARD_OK')"
            ),
        )
        strong_ok = proc_strong.returncode == 0 and "STRONG_JWT_GUARD_OK" in proc_strong.stdout
        self._record(
            group,
            "APP_ENV=production + 48B 强随机密钥正常启动通过",
            strong_ok,
            f"exit_code={proc_strong.returncode}, stdout={proc_strong.stdout.strip()!r}"
            if strong_ok
            else f"exit_code={proc_strong.returncode}, stderr={proc_strong.stderr.strip()[:200]!r}",
        )

    # ------------------------------------------------------------------
    # Group 6: 多维度限流器（独立临时实例）与脱敏防泄密验证
    # ------------------------------------------------------------------
    def run_group_6_rate_limiter_and_sanitization(self) -> None:
        group = "Group 6: 多维度限流器与脱敏防泄密"

        from backend.services.rate_limit import EndpointRateLimiter

        # 独立临时实例 + 虚拟单调时钟，绝不触碰线上运行进程的全局限流桶
        clock_val = [1000.0]
        limiter = EndpointRateLimiter(gc_interval_sec=5.0, gc_threshold=64, clock=lambda: clock_val[0])

        # 1) 连续 3 次放行，第 4 次精确触发限流（等价 HTTP 429）
        hits = [limiter.check_and_hit("probe_bucket", "198.51.100.1", limit=3, window_sec=10) for _ in range(4)]
        first3_ok = all(allowed and retry == 0 for allowed, retry in hits[:3])
        fourth_blocked = (hits[3][0] is False) and (hits[3][1] >= 1)
        self._record(
            group,
            "EndpointRateLimiter 临时实例配额内放行且超限触发限流 (429语义)",
            first3_ok and fourth_blocked,
            f"hits={hits}",
        )

        # 2) 多维度隔离：同 bucket 不同 IP，以及同 IP 不同 bucket 互不干扰
        iso_other_ip = limiter.check_and_hit("probe_bucket", "198.51.100.2", limit=3, window_sec=10)
        iso_other_bucket = limiter.check_and_hit("other_bucket", "198.51.100.1", limit=3, window_sec=10)
        self._record(
            group,
            "EndpointRateLimiter 按 (bucket, key) 多维度严格隔离",
            iso_other_ip == (True, 0) and iso_other_bucket == (True, 0),
            f"other_ip={iso_other_ip}, other_bucket={iso_other_bucket}",
        )

        # 3) 滑动窗口过期重置 + 惰性/主动 GC 防内存泄漏
        clock_val[0] += 11.0
        after_window = limiter.check_and_hit("probe_bucket", "198.51.100.1", limit=3, window_sec=10)
        clock_val[0] += 20.0
        purged = limiter.cleanup_expired()
        remaining_buckets = limiter.bucket_count()
        self._record(
            group,
            "EndpointRateLimiter 窗口过期自动重置与过期桶 GC 回收",
            after_window == (True, 0) and purged >= 1 and remaining_buckets == 0,
            f"after_window={after_window}, purged={purged}, remaining_buckets={remaining_buckets}",
        )

        # 4) 错误响应脱敏防泄密验证（绝不泄露本地绝对路径、Traceback 或真实密码哈希值）
        dynamic_path_prefixes: List[str] = []
        path_candidates: List[Path] = [PROJECT_ROOT, PROJECT_ROOT.parent, Path.home(), Path.home().parent]
        if len(PROJECT_ROOT.parts) >= 2:
            path_candidates.append(Path(*PROJECT_ROOT.parts[:2]))
        for candidate_path in path_candidates:
            raw_p = str(candidate_path).strip()
            if len(raw_p) > 3:
                for variant in (raw_p.lower(), raw_p.replace("\\", "/").lower()):
                    if variant and variant not in dynamic_path_prefixes:
                        dynamic_path_prefixes.append(variant)
        leak_signatures = tuple(
            [
                "Traceback (most recent call last)",
                'File "',
                *dynamic_path_prefixes,
                "backend\\routers\\",
                "backend/routers/",
                "pbkdf2_sha256$",
            ]
        )
        error_probes: List[Tuple[str, str, str, Optional[bytes]]] = [
            ("非法 API 404 路径", "GET", "/api/__security_probe_nonexistent_route__", None),
            ("非法路径参数类型 422", "GET", "/api/activities/not_a_valid_int_id", None),
            ("畸形 JSON 语法 422", "POST", "/api/auth/login", b'{"account": "2024150065", broken_json'),
            ("非法子路径 404 (深层路径)", "GET", "/api/finance/nonexistent/deep/probe", None),
        ]
        for label, method, path, raw_body in error_probes:
            code, _, raw_text, _ = self._request(
                method,
                path,
                token=self.student_token if method == "GET" else None,
                raw_body=raw_body,
            )
            lower_text = raw_text.lower()
            leaked = [sig for sig in leak_signatures if sig.lower() in lower_text]
            self._record(
                group,
                f"错误响应脱敏防泄密 ({label})",
                code in (400, 404, 422) and len(leaked) == 0,
                f"HTTP {code}, leaked_signatures={leaked}",
            )

        # 4b) 验证 /api/auth/me 响应档案中已脱敏剔除 password_hash / pbkdf2_sha256$
        c_me, _, raw_me, d_me = self._request("GET", "/api/auth/me", token=self.student_token)
        me_user = d_me.get("user") if isinstance(d_me, dict) else None
        me_clean = (
            c_me == 200
            and isinstance(me_user, dict)
            and "password_hash" not in me_user
            and "_password_hash" not in me_user
            and "pbkdf2_sha256$" not in raw_me
        )
        self._record(
            group,
            "认证接口 /api/auth/me 响应严禁泄露密码哈希",
            me_clean,
            f"HTTP {c_me}, has_password_hash={'password_hash' in (me_user or {})}, has_pbkdf2={'pbkdf2_sha256$' in raw_me}",
        )

        # 5) 零数据库污染终检：核对 /api/health/ready 核心基表行数与测试开始前完全一致
        c_end, _, _, d_end = self._request("GET", "/api/health/ready")
        end_core_tables = (
            d_end.get("checks", {}).get("core_tables")
            if isinstance(d_end, dict) and isinstance(d_end.get("checks"), dict)
            else None
        )
        zero_pollution = (
            c_end == 200
            and self.initial_core_tables is not None
            and end_core_tables == self.initial_core_tables
        )
        self._record(
            group,
            "全套件零数据库污染校验 (core_tables 基线一致)",
            zero_pollution,
            f"before={self.initial_core_tables}, after={end_core_tables}",
        )

    def run_all(self) -> int:
        t0 = time.perf_counter()
        print("=" * 78)
        print(f"企业级安全与高可用自动化攻防验收套件 | Target: {self.base_url}")
        print("=" * 78)

        self.run_group_1_security_headers_and_request_id()
        self.run_group_2_readiness_probe()
        self.run_group_3_jwt_hardening()
        self.run_group_4_input_validation_and_cross_class()
        self.run_group_5_prod_jwt_secret_guard()
        self.run_group_6_rate_limiter_and_sanitization()

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        total = len(self.results)
        passed = sum(1 for r in self.results if r.passed)
        failed = total - passed

        print("=" * 78)
        print(
            f"SUMMARY: {passed}/{total} PASSED | {failed} FAILED | "
            f"Elapsed: {elapsed_ms:.1f} ms ({elapsed_ms / 1000.0:.2f} s)"
        )
        if failed > 0:
            print("FAILED ASSERTIONS:")
            for item in self.results:
                if not item.passed:
                    print(f"  - [{item.group}] {item.name}: {item.detail}")
        print("=" * 78)
        return 0 if failed == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="企业级安全与高可用自动化攻防验收套件（零数据库污染、可重复运行）"
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"运行中的 FastAPI 服务地址（默认: {DEFAULT_BASE_URL}）",
    )
    args = parser.parse_args()
    verifier = EnterpriseSecurityVerifier(base_url=args.base_url)
    return verifier.run_all()


if __name__ == "__main__":
    raise SystemExit(main())
