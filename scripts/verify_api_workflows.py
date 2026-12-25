"""
scripts/verify_api_workflows.py
Automated API CRUD Round-Trip, Trigger Guard, Registration Validation & Baseline Integrity Suite.

Executes end-to-end HTTP verification against a live FastAPI server
(default: http://127.0.0.1:8000) with dynamic pre/post DB baseline conservation:
  1. Registration Validation (`POST /api/auth/register`)
  2. Activity Full Lifecycle CRUD + Trigger Guard (`/api/activities*`)
  3. Activity Summaries Hub (`GET /api/activities/summaries/list`)
  4. Notices & Announcements Full CRUD (`PUT` / `DELETE`)
  5. CDC Audit Chain & Finance Baseline Integrity (dynamic DB reconciliation)
  6. Monthly Cashflow Role Separation (`GET /api/finance/overview`)
  7. Leave-Activity Schedule Conflict Detection (`GET /api/governance/leaves`)
  8. Activities Check-In Countdown Metadata (`GET /api/activities`)
  9. Transparent PBKDF2-SHA256 Hash Compatibility (`POST /api/auth/login`)
 11. Profile Column-Level RBAC & Validation (`PUT /api/auth/profile` + exact restore)
 12. v12 New Features Round-Trip (Waitlist / Leave & Claim Withdraw / Mentoring / OLAP / Live-Board / Password JWT Revocation)
 10. Post-Test Zero-Pollution Gate (all 26 tables, CDC length & 3 fund balances conserved)

Usage:
    python scripts/verify_api_workflows.py [--base-url http://127.0.0.1:8000]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BASE_URL = "http://127.0.0.1:8000"
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")

EXPECTED_26_TABLES: List[str] = [
    "class_info",
    "student",
    "teacher",
    "committee_member",
    "activity_category",
    "activity",
    "activity_registration",
    "activity_waitlist",
    "checkin_session",
    "checkin_record",
    "activity_summary",
    "class_fund_account",
    "fund_budget",
    "fee_collection_batch",
    "fee_payment",
    "expense_claim",
    "fund_transaction",
    "notice",
    "notice_read",
    "leave_request",
    "award_poll",
    "award_candidate",
    "award_vote",
    "class_announcement",
    "mentor_consultation",
    "sys_audit_change_log",
]

MIN_TOTAL_ROWS = 20000

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


@dataclass
class CheckResult:
    group: str
    name: str
    passed: bool
    detail: str


def _load_dotenv_defaults() -> Dict[str, str]:
    """轻量读取可选项目根目录 .env 与 backend/.env 作为兜底默认值（显式环境变量始终优先）。"""
    parsed: Dict[str, str] = {}
    for env_file in (PROJECT_ROOT / ".env", PROJECT_ROOT / "backend" / ".env"):
        if not env_file.is_file():
            continue
        try:
            for raw_line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                if line.startswith("export "):
                    line = line[len("export "):].strip()
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip()
                if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                    val = val[1:-1]
                if key:
                    parsed[key] = val
        except Exception:
            pass
    return parsed


def _get_env(keys: Sequence[str], default: str, *, allow_empty: bool = False) -> str:
    dotenv = _load_dotenv_defaults()
    for k in keys:
        if k in os.environ and (allow_empty or os.environ[k] != ""):
            return os.environ[k]
    for k in keys:
        if k in dotenv and (allow_empty or dotenv[k] != ""):
            return dotenv[k]
    return default


def _db_connect(*, autocommit: bool = True):
    import pymysql  # type: ignore

    return pymysql.connect(
        host=_get_env(("DB_HOST", "MYSQL_HOST"), "127.0.0.1"),
        port=int(_get_env(("DB_PORT", "MYSQL_PORT"), "3306")),
        user=_get_env(("DB_USER", "MYSQL_USER"), "root"),
        password=_get_env(("DB_PASSWORD", "MYSQL_PASSWORD", "DB_PASS"), "", allow_empty=True),
        database=_get_env(("DB_NAME", "MYSQL_DATABASE", "DB_DATABASE"), "class_affairs_db"),
        charset=_get_env(("DB_CHARSET",), "utf8mb4"),
        autocommit=autocommit,
    )


def _snapshot_db_baseline() -> Dict[str, Any]:
    """Capture 26-table row counts, CDC length, and 3 fund account balances directly from MySQL."""
    conn = _db_connect(autocommit=True)
    try:
        table_counts: Dict[str, int] = {}
        total_rows = 0
        with conn.cursor() as cur:
            for tname in EXPECTED_26_TABLES:
                cur.execute(f"SELECT COUNT(*) FROM `{tname}`")
                cnt = int(cur.fetchone()[0])
                table_counts[tname] = cnt
                total_rows += cnt

            cur.execute(
                "SELECT class_id, total_income, total_expense, current_balance "
                "FROM class_fund_account ORDER BY class_id"
            )
            balances: Dict[int, Decimal] = {}
            for cid, inc, exp, bal in cur.fetchall():
                inc_d = Decimal(str(inc))
                exp_d = Decimal(str(exp))
                bal_d = Decimal(str(bal))
                if inc_d - exp_d != bal_d:
                    raise RuntimeError(f"DB account conservation broken for class_id={cid}: {inc_d}-{exp_d}!={bal_d}")
                balances[int(cid)] = bal_d

        return {
            "total_rows": total_rows,
            "table_counts": table_counts,
            "cdc_count": table_counts["sys_audit_change_log"],
            "balances": balances,
        }
    finally:
        conn.close()


def _is_clean_chinese_error(data: Any, raw_text: str) -> Tuple[bool, str]:
    msg = ""
    if isinstance(data, dict):
        msg = str(data.get("detail") or data.get("message") or "").strip()
    if not msg:
        msg = raw_text.strip()
    has_cjk = bool(_CJK_RE.search(msg))
    has_trace = any(bad in msg for bad in ("Traceback", "Internal Server Error", "File \""))
    return (bool(msg) and has_cjk and not has_trace), msg


def _cleanup_unexpected_student(student_no: str) -> bool:
    """Emergency cleanup if POST /api/auth/register unexpectedly created a test student row."""
    try:
        conn = _db_connect(autocommit=False)
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT student_id, class_id FROM student WHERE student_no = %s", (student_no,))
                row = cur.fetchone()
                if not row:
                    return False
                class_id = int(row[1])
                cur.execute("DELETE FROM student WHERE student_no = %s", (student_no,))
                cur.execute(
                    """
                    UPDATE class_info
                    SET student_count = (
                        SELECT COUNT(*) FROM student WHERE class_id = %s AND account_status = 'ACTIVE'
                    )
                    WHERE class_id = %s
                    """,
                    (class_id, class_id),
                )
            conn.commit()
            return True
        finally:
            conn.close()
    except Exception:
        return False


class ApiWorkflowRunner:
    """Automated API workflow regression runner with deterministic cleanup."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.results: List[CheckResult] = []
        self.tokens: Dict[str, str] = {}
        self.run_tag = uuid.uuid4().hex[:8]
        self.pre_snap: Dict[str, Any] = {}

    def _request(
        self,
        method: str,
        path: str,
        *,
        token: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
        body: Optional[Dict[str, Any]] = None,
        timeout: float = 15.0,
    ) -> Tuple[int, str, Any]:
        url = f"{self.base_url}{path}"
        req_headers: Dict[str, str] = {
            "Accept": "application/json",
        }
        if token:
            req_headers["Authorization"] = f"Bearer {token}"
        if headers:
            req_headers.update(headers)

        data_bytes: Optional[bytes] = None
        if body is not None:
            req_headers["Content-Type"] = "application/json"
            data_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")

        req = urllib.request.Request(
            url=url,
            data=data_bytes,
            headers=req_headers,
            method=method.upper(),
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw_text = resp.read().decode("utf-8", errors="replace")
                status_code = resp.getcode()
        except urllib.error.HTTPError as exc:
            raw_text = exc.read().decode("utf-8", errors="replace")
            status_code = exc.code
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Failed to connect to {url}: {exc}") from exc

        try:
            parsed = json.loads(raw_text) if raw_text else None
        except json.JSONDecodeError:
            parsed = None

        return status_code, raw_text, parsed

    def _record(self, group: str, name: str, condition: bool, detail: str) -> None:
        self.results.append(
            CheckResult(group=group, name=name, passed=bool(condition), detail=detail)
        )
        tag = "PASS" if condition else "FAIL"
        print(f"[{tag}] [{group}] {name} -> {detail}")

    def _login(self, key: str, account: str, password: str, expected_role: str) -> Optional[str]:
        st, raw, data = self._request(
            "POST",
            "/api/auth/login",
            body={"account": account, "password": password},
        )
        token = (data or {}).get("token") or (data or {}).get("access_token") or ""
        user = (data or {}).get("user") or {}
        ok = st == 200 and bool(token) and user.get("role") == expected_role
        self._record(
            "0. Auth Setup",
            f"Login {account} ({expected_role})",
            ok,
            f"HTTP {st}, role={user.get('role')}, name={user.get('real_name') or user.get('name')}"
            + ("" if ok else f" | body={raw[:160]}"),
        )
        if ok:
            self.tokens[key] = token
            return token
        return None

    # ------------------------------------------------------------------
    # 1. Registration Validation (POST /api/auth/register)
    # ------------------------------------------------------------------
    def verify_registration_validation(self) -> None:
        group = "1. Registration Validation"

        # 1a. Invalid SZU student number (2099999999) -> HTTP 400 clean Chinese message
        st_nonexist, raw_nonexist, data_nonexist = self._request(
            "POST",
            "/api/auth/register",
            body={
                "student_no": "2099999999",
                "real_name": "测试未入册学生",
                "password": "123456",
                "class_id": 1,
                "gender": "M",
            },
        )
        cleaned_up = False
        if st_nonexist in (200, 201):
            cleaned_up = _cleanup_unexpected_student("2099999999")
        is_clean_cn, msg_nonexist = _is_clean_chinese_error(data_nonexist, raw_nonexist)
        ok_nonexist = st_nonexist == 400 and is_clean_cn
        self._record(
            group,
            "POST /api/auth/register invalid SZU student_no (2099999999) -> 400",
            ok_nonexist,
            (
                f"HTTP {st_nonexist}, msg={msg_nonexist[:120]}"
                + (f" (unexpected row cleaned_up={cleaned_up})" if st_nonexist in (200, 201) else "")
            ),
        )

        # 1b. Already-activated student (2024150065 许明川) -> HTTP 409 clean Chinese message
        st_dup, raw_dup, data_dup = self._request(
            "POST",
            "/api/auth/register",
            body={
                "student_no": "2024150065",
                "real_name": "许明川",
                "password": "123456",
                "class_id": 1,
                "gender": "M",
            },
        )
        is_clean_dup, msg_dup = _is_clean_chinese_error(data_dup, raw_dup)
        ok_dup = st_dup == 409 and is_clean_dup
        self._record(
            group,
            "POST /api/auth/register already-activated student (2024150065 许明川) -> 409",
            ok_dup,
            f"HTTP {st_dup}, msg={msg_dup[:120]}",
        )

    # ------------------------------------------------------------------
    # 2. Activity Full Lifecycle CRUD + Trigger Guard
    # ------------------------------------------------------------------
    def verify_activity_crud_and_triggers(self) -> None:
        group = "2. Activity CRUD & Trigger Guard"
        comm_token = self.tokens.get("committee_c1")
        stu_token = self.tokens.get("student_c1")
        if not comm_token or not stu_token:
            self._record(group, "Prerequisite tokens", False, "Missing committee_c1 or student_c1 token")
            return

        temp_title = f"[AUTO_TEST_{self.run_tag}] 临时活动CRUD测试"
        created_id: Optional[int] = None

        try:
            # 2a. POST /api/activities -> 200/201
            st_c, raw_c, data_c = self._request(
                "POST",
                "/api/activities",
                token=comm_token,
                body={
                    "category_id": 1,
                    "title": temp_title,
                    "subtitle": "自动化CRUD回归验证",
                    "location": "致真楼L3-101",
                    "start_time": "2027-05-20 14:00:00",
                    "end_time": "2027-05-20 16:00:00",
                    "reg_deadline": "2027-05-20 13:00:00",
                    "max_participants": 30,
                    "reward_points": 2,
                    "is_mandatory": 0,
                    "description": "自动化回归测试临时活动，测试完成后立即删除。",
                },
            )
            created_id = (data_c or {}).get("activity_id") if isinstance(data_c, dict) else None
            ok_c = st_c in (200, 201) and isinstance(created_id, int) and created_id > 0
            self._record(
                group,
                "POST /api/activities create temp activity -> 200/201",
                ok_c,
                f"HTTP {st_c}, activity_id={created_id}" + ("" if ok_c else f" | body={raw_c[:160]}"),
            )

            if created_id:
                # 2b. PUT /api/activities/{id} modify location & max_participants -> 200 + persisted
                new_loc = f"沧海校区致工楼B-{self.run_tag}"
                new_max = 45
                st_u, raw_u, data_u = self._request(
                    "PUT",
                    f"/api/activities/{created_id}",
                    token=comm_token,
                    body={
                        "location": new_loc,
                        "max_participants": new_max,
                    },
                )
                st_g, _, data_g = self._request(
                    "GET",
                    f"/api/activities/{created_id}",
                    token=comm_token,
                )
                persisted_act = (data_g or {}).get("activity") if isinstance(data_g, dict) else {}
                ok_u = (
                    st_u == 200
                    and st_g == 200
                    and persisted_act.get("location") == new_loc
                    and int(persisted_act.get("max_participants") or 0) == new_max
                )
                self._record(
                    group,
                    f"PUT /api/activities/{created_id} update location & max_participants -> 200 persisted",
                    ok_u,
                    (
                        f"PUT HTTP {st_u}, GET HTTP {st_g}, "
                        f"location={persisted_act.get('location')}, "
                        f"max_participants={persisted_act.get('max_participants')}"
                        + ("" if ok_u else f" | put_body={raw_u[:140]}")
                    ),
                )

                # 2c. DELETE /api/activities/{id} on 0-signup temp activity -> 200 + gone on GET
                st_d, raw_d, data_d = self._request(
                    "DELETE",
                    f"/api/activities/{created_id}",
                    token=comm_token,
                )
                st_after, _, _ = self._request(
                    "GET",
                    f"/api/activities/{created_id}",
                    token=comm_token,
                )
                deleted_ok = (
                    st_d == 200
                    and isinstance(data_d, dict)
                    and data_d.get("deleted") is True
                    and st_after == 404
                )
                if st_d == 200:
                    created_id = None
                self._record(
                    group,
                    "DELETE /api/activities/{temp_id} (0-signup) -> 200 & 404 after delete",
                    deleted_ok,
                    f"DELETE HTTP {st_d}, GET-after HTTP {st_after}"
                    + ("" if deleted_ok else f" | body={raw_d[:160]}"),
                )
        finally:
            if created_id is not None:
                self._request("DELETE", f"/api/activities/{created_id}", token=comm_token)

        # 2d. Discover existing settled activity in class 1 (fallback to 1) & verify trigger guard
        settled_act_id = 1
        st_list, _, data_list = self._request("GET", "/api/activities", token=comm_token)
        if st_list == 200 and isinstance(data_list, dict):
            for act in data_list.get("activities") or []:
                latest_sess = act.get("latest_session") or {}
                if (
                    act.get("activity_status") == "ENDED"
                    and latest_sess.get("session_status") == "SETTLED"
                ):
                    settled_act_id = int(act["activity_id"])
                    break

        st_blk, raw_blk, data_blk = self._request(
            "DELETE",
            f"/api/activities/{settled_act_id}",
            token=comm_token,
        )
        blk_msg = ""
        blk_trigger = None
        if isinstance(data_blk, dict):
            blk_msg = str(data_blk.get("detail") or data_blk.get("message") or "")
            blk_trigger = data_blk.get("trigger_name")
        ok_blk = st_blk in (400, 409) and (
            blk_trigger == "trg_before_activity_delete"
            or "考勤归档保护" in blk_msg
            or "结算" in blk_msg
        )
        self._record(
            group,
            f"DELETE /api/activities/{settled_act_id} (settled) blocked by trigger guard -> 400/409",
            ok_blk,
            f"HTTP {st_blk}, trigger_name={blk_trigger}, msg={blk_msg[:100]}"
            + ("" if ok_blk else f" | raw={raw_blk[:140]}"),
        )

        # 2e. STUDENT calling POST /api/activities -> 403
        st_stu_post, raw_sp, _ = self._request(
            "POST",
            "/api/activities",
            token=stu_token,
            body={
                "category_id": 1,
                "title": "学生越权建活动测试",
                "location": "致真楼",
                "start_time": "2027-05-21 14:00:00",
                "end_time": "2027-05-21 16:00:00",
                "max_participants": 20,
            },
        )
        self._record(
            group,
            "STUDENT POST /api/activities -> 403",
            st_stu_post == 403,
            f"HTTP {st_stu_post}" + ("" if st_stu_post == 403 else f" | body={raw_sp[:140]}"),
        )

        # 2f. STUDENT calling DELETE /api/activities/1 -> 403
        st_stu_del, raw_sd, _ = self._request(
            "DELETE",
            "/api/activities/1",
            token=stu_token,
        )
        self._record(
            group,
            "STUDENT DELETE /api/activities/1 -> 403",
            st_stu_del == 403,
            f"HTTP {st_stu_del}" + ("" if st_stu_del == 403 else f" | body={raw_sd[:140]}"),
        )

    # ------------------------------------------------------------------
    # 3. Activity Summaries Hub (GET /api/activities/summaries/list)
    # ------------------------------------------------------------------
    def verify_activity_summaries_hub(self) -> None:
        group = "3. Activity Summaries Hub"
        teacher_token = self.tokens.get("teacher_counselor")
        if not teacher_token:
            self._record(group, "Prerequisite token", False, "Missing teacher_counselor token")
            return

        for cid in (1, 2, 3):
            st, raw, data = self._request(
                "GET",
                "/api/activities/summaries/list",
                token=teacher_token,
                headers={"X-Class-Id": str(cid)},
            )
            summaries = (data or {}).get("summaries") if isinstance(data, dict) else None
            ret_cid = (data or {}).get("class_id") if isinstance(data, dict) else None
            ok = (
                st == 200
                and ret_cid == cid
                and isinstance(summaries, list)
                and len(summaries) > 0
            )
            self._record(
                group,
                f"GET /api/activities/summaries/list (class_id={cid})",
                ok,
                f"HTTP {st}, class_id={ret_cid}, summaries_count={len(summaries or [])}"
                + ("" if ok else f" | body={raw[:140]}"),
            )

    # ------------------------------------------------------------------
    # 4. Notices & Announcements Full CRUD (PUT / DELETE)
    # ------------------------------------------------------------------
    def verify_notices_and_announcements_crud(self) -> None:
        group = "4. Notices & Announcements CRUD"
        comm_token = self.tokens.get("committee_c1")
        if not comm_token:
            self._record(group, "Prerequisite token", False, "Missing committee_c1 token")
            return

        # --- 4A. Notices CRUD ---
        notice_id: Optional[int] = None
        notice_title_1 = f"[AUTO_TEST_{self.run_tag}] 临时通知标题"
        notice_title_2 = f"[AUTO_TEST_{self.run_tag}] 更新后通知标题"
        try:
            st_nc, raw_nc, data_nc = self._request(
                "POST",
                "/api/governance/notices",
                token=comm_token,
                body={
                    "notice_level": "NORMAL",
                    "category_tag": "回归测试",
                    "title": notice_title_1,
                    "content": "自动化回归测试创建的临时通知内容，验证后立即删除。",
                    "require_confirm": 0,
                    "is_pinned": 0,
                },
            )
            notice_id = (data_nc or {}).get("notice_id") if isinstance(data_nc, dict) else None
            ok_nc = st_nc == 200 and isinstance(notice_id, int) and notice_id > 0
            self._record(
                group,
                "POST /api/governance/notices create -> 200",
                ok_nc,
                f"HTTP {st_nc}, notice_id={notice_id}" + ("" if ok_nc else f" | body={raw_nc[:140]}"),
            )

            if notice_id:
                st_nu, raw_nu, data_nu = self._request(
                    "PUT",
                    f"/api/governance/notices/{notice_id}",
                    token=comm_token,
                    body={
                        "title": notice_title_2,
                        "notice_level": "IMPORTANT",
                        "content": "自动化回归测试已更新的通知正文内容。",
                    },
                )
                updated_notice = (data_nu or {}).get("notice") if isinstance(data_nu, dict) else {}
                ok_nu = (
                    st_nu == 200
                    and isinstance(updated_notice, dict)
                    and updated_notice.get("title") == notice_title_2
                    and updated_notice.get("notice_level") == "IMPORTANT"
                )
                self._record(
                    group,
                    f"PUT /api/governance/notices/{notice_id} update -> 200",
                    ok_nu,
                    f"HTTP {st_nu}, title={updated_notice.get('title')}, level={updated_notice.get('notice_level')}"
                    + ("" if ok_nu else f" | body={raw_nu[:140]}"),
                )

                st_nd, raw_nd, data_nd = self._request(
                    "DELETE",
                    f"/api/governance/notices/{notice_id}",
                    token=comm_token,
                )
                st_nl, _, data_nl = self._request("GET", "/api/governance/notices", token=comm_token)
                remaining_ids = [
                    n.get("notice_id")
                    for n in ((data_nl or {}).get("notices") or [])
                    if n.get("notice_id") == notice_id
                ]
                ok_nd = (
                    st_nd == 200
                    and isinstance(data_nd, dict)
                    and data_nd.get("deleted") is True
                    and st_nl == 200
                    and len(remaining_ids) == 0
                )
                if st_nd == 200:
                    notice_id = None
                self._record(
                    group,
                    "DELETE /api/governance/notices/{temp_id} -> 200 & 0 leftover",
                    ok_nd,
                    f"DELETE HTTP {st_nd}, GET-list HTTP {st_nl}, leftover={remaining_ids}"
                    + ("" if ok_nd else f" | body={raw_nd[:140]}"),
                )
        finally:
            if notice_id is not None:
                self._request("DELETE", f"/api/governance/notices/{notice_id}", token=comm_token)

        # --- 4B. Announcements CRUD ---
        ann_id: Optional[int] = None
        ann_title_1 = f"[AUTO_TEST_{self.run_tag}] 临时公告标题"
        ann_title_2 = f"[AUTO_TEST_{self.run_tag}] 更新后公告标题"
        try:
            st_ac, raw_ac, data_ac = self._request(
                "POST",
                "/api/governance/announcements",
                token=comm_token,
                body={
                    "announcement_type": "SUMMARY_BULLETIN",
                    "title": ann_title_1,
                    "summary_excerpt": "自动化测试导读摘要",
                    "content": "自动化回归测试创建的临时班级公告正文内容。",
                    "is_featured": 0,
                },
            )
            ann_id = (data_ac or {}).get("announcement_id") if isinstance(data_ac, dict) else None
            ok_ac = st_ac == 200 and isinstance(ann_id, int) and ann_id > 0
            self._record(
                group,
                "POST /api/governance/announcements create -> 200",
                ok_ac,
                f"HTTP {st_ac}, announcement_id={ann_id}" + ("" if ok_ac else f" | body={raw_ac[:140]}"),
            )

            if ann_id:
                st_au, raw_au, data_au = self._request(
                    "PUT",
                    f"/api/governance/announcements/{ann_id}",
                    token=comm_token,
                    body={
                        "title": ann_title_2,
                        "announcement_type": "PUBLICITY",
                        "content": "自动化回归测试已更新的班级公告正文内容（Markdown）。",
                    },
                )
                updated_ann = (data_au or {}).get("announcement") if isinstance(data_au, dict) else {}
                ok_au = (
                    st_au == 200
                    and isinstance(updated_ann, dict)
                    and updated_ann.get("title") == ann_title_2
                    and updated_ann.get("announcement_type") == "PUBLICITY"
                )
                self._record(
                    group,
                    f"PUT /api/governance/announcements/{ann_id} update -> 200",
                    ok_au,
                    f"HTTP {st_au}, title={updated_ann.get('title')}, type={updated_ann.get('announcement_type')}"
                    + ("" if ok_au else f" | body={raw_au[:140]}"),
                )

                st_ad, raw_ad, data_ad = self._request(
                    "DELETE",
                    f"/api/governance/announcements/{ann_id}",
                    token=comm_token,
                )
                st_al, _, data_al = self._request("GET", "/api/governance/announcements", token=comm_token)
                remaining_ann_ids = [
                    a.get("announcement_id")
                    for a in ((data_al or {}).get("announcements") or [])
                    if a.get("announcement_id") == ann_id
                ]
                ok_ad = (
                    st_ad == 200
                    and isinstance(data_ad, dict)
                    and data_ad.get("deleted") is True
                    and st_al == 200
                    and len(remaining_ann_ids) == 0
                )
                if st_ad == 200:
                    ann_id = None
                self._record(
                    group,
                    "DELETE /api/governance/announcements/{temp_id} -> 200 & 0 leftover",
                    ok_ad,
                    f"DELETE HTTP {st_ad}, GET-list HTTP {st_al}, leftover={remaining_ann_ids}"
                    + ("" if ok_ad else f" | body={raw_ad[:140]}"),
                )
        finally:
            if ann_id is not None:
                self._request("DELETE", f"/api/governance/announcements/{ann_id}", token=comm_token)

    # 5. CDC Audit Chain & Baseline Integrity Check
    def verify_cdc_and_finance_baseline(self) -> None:
        group = "5. CDC Audit & Finance Baseline"
        teacher_token = self.tokens.get("teacher_counselor")
        if not teacher_token:
            self._record(group, "Prerequisite token", False, "Missing teacher_counselor token")
            return

        expected_cdc = int(self.pre_snap["cdc_count"])
        st_cdc, raw_cdc, data_cdc = self._request(
            "GET",
            "/api/kernel/cdc-audit",
            token=teacher_token,
        )
        is_intact = (data_cdc or {}).get("is_chain_intact") if isinstance(data_cdc, dict) else None
        total_entries = (data_cdc or {}).get("total_entries") if isinstance(data_cdc, dict) else None
        broken_ids = (data_cdc or {}).get("broken_audit_ids") if isinstance(data_cdc, dict) else None
        ok_cdc = (
            st_cdc == 200
            and is_intact is True
            and total_entries == expected_cdc
            and total_entries >= 100
            and broken_ids == []
        )
        self._record(
            group,
            f"GET /api/kernel/cdc-audit -> is_chain_intact=True, total_entries={expected_cdc}",
            ok_cdc,
            f"HTTP {st_cdc}, is_chain_intact={is_intact}, total_entries={total_entries}, broken={broken_ids}"
            + ("" if ok_cdc else f" | body={raw_cdc[:140]}"),
        )

        # Reconcile all 3 grade accounts against pre-test DB baseline + identity_check
        for cid in (1, 2, 3):
            exp_bal = float(self.pre_snap["balances"][cid])
            st_fin, raw_fin, data_fin = self._request(
                "GET",
                f"/api/finance/overview?class_id={cid}",
                token=teacher_token,
                headers={"X-Class-Id": str(cid)},
            )
            acc = (data_fin or {}).get("account") if isinstance(data_fin, dict) else None
            ident = (data_fin or {}).get("identity_check") if isinstance(data_fin, dict) else None
            bal_raw = acc.get("current_balance") if isinstance(acc, dict) else None
            bal_val = float(bal_raw) if bal_raw is not None else None
            is_balanced = ident.get("is_balanced") if isinstance(ident, dict) else None
            ok_fin = (
                st_fin == 200
                and isinstance(acc, dict)
                and int(acc.get("class_id") or 0) == cid
                and bal_val is not None
                and abs(bal_val - exp_bal) < 1e-6
                and is_balanced is True
            )
            self._record(
                group,
                f"GET /api/finance/overview?class_id={cid} -> balance {exp_bal:.2f}",
                ok_fin,
                f"HTTP {st_fin}, class_id={acc.get('class_id') if isinstance(acc, dict) else None}, "
                f"balance={bal_val:.2f} (db_baseline={exp_bal:.2f}), is_balanced={is_balanced}"
                if bal_val is not None
                else f"HTTP {st_fin}, missing account | body={raw_fin[:140]}",
            )

    # 6. Monthly Cashflow Role Separation
    def verify_monthly_cashflow_role_separation(self) -> None:
        group = "6. Monthly Cashflow Role Separation"
        teacher_token = self.tokens.get("teacher_counselor")
        stu_token = self.tokens.get("student_c1")
        if not teacher_token or not stu_token:
            self._record(group, "Prerequisite tokens", False, "Missing teacher_counselor or student_c1 token")
            return

        exp_c1_bal = float(self.pre_snap["balances"][1])
        st_t, raw_t, data_t = self._request(
            "GET",
            "/api/finance/overview?class_id=1",
            token=teacher_token,
            headers={"X-Class-Id": "1"},
        )
        cashflow = (data_t or {}).get("monthly_cashflow") if isinstance(data_t, dict) else None
        api_acc_bal = (
            float(((data_t or {}).get("account") or {}).get("current_balance"))
            if isinstance(data_t, dict) and isinstance((data_t or {}).get("account"), dict)
            else None
        )
        cashflow_entries_valid = (
            isinstance(cashflow, list)
            and len(cashflow) > 0
            and all(
                isinstance(item, dict)
                and isinstance(item.get("month"), str)
                and isinstance(item.get("income"), (int, float))
                and isinstance(item.get("expense"), (int, float))
                and isinstance(item.get("net"), (int, float))
                and isinstance(item.get("ending_balance"), (int, float))
                for item in cashflow
            )
        )
        final_ending_balance = (
            float(cashflow[-1]["ending_balance"])
            if cashflow_entries_valid
            else None
        )
        ok_t = (
            st_t == 200
            and cashflow_entries_valid
            and final_ending_balance is not None
            and api_acc_bal is not None
            and abs(final_ending_balance - api_acc_bal) < 1e-6
            and abs(final_ending_balance - exp_c1_bal) < 1e-6
        )
        self._record(
            group,
            f"TEACHER GET /api/finance/overview?class_id=1 -> monthly_cashflow[-1].ending_balance == {exp_c1_bal:.2f}",
            ok_t,
            f"HTTP {st_t}, months={len(cashflow) if isinstance(cashflow, list) else None}, "
            f"final_ending_balance={final_ending_balance}, api_balance={api_acc_bal}"
            + ("" if ok_t else f" | body={raw_t[:140]}"),
        )

        # 6b. STUDENT GET /api/finance/overview -> does NOT expose monthly_cashflow
        st_s, raw_s, data_s = self._request(
            "GET",
            "/api/finance/overview",
            token=stu_token,
        )
        has_cashflow_key = isinstance(data_s, dict) and ("monthly_cashflow" in data_s)
        view_scope = (data_s or {}).get("view_scope") if isinstance(data_s, dict) else None
        ok_s = st_s == 200 and view_scope == "STUDENT_APPLY" and not has_cashflow_key
        self._record(
            group,
            "STUDENT GET /api/finance/overview -> omits monthly_cashflow",
            ok_s,
            f"HTTP {st_s}, view_scope={view_scope}, has_monthly_cashflow={has_cashflow_key}"
            + ("" if ok_s else f" | body={raw_s[:140]}"),
        )

    # ------------------------------------------------------------------
    # 7. Leave-Activity Schedule Conflict Detection
    # ------------------------------------------------------------------
    def verify_leave_activity_conflict_detection(self) -> None:
        group = "7. Leave-Activity Conflict Detection"
        teacher_token = self.tokens.get("teacher_counselor")
        if not teacher_token:
            self._record(group, "Prerequisite token", False, "Missing teacher_counselor token")
            return

        st, raw, data = self._request(
            "GET",
            "/api/governance/leaves",
            token=teacher_token,
            headers={"X-Class-Id": "1"},
        )
        leaves = (data or {}).get("leaves") if isinstance(data, dict) else None
        all_have_list = (
            isinstance(leaves, list)
            and len(leaves) > 0
            and all(
                isinstance(row, dict)
                and "conflicting_activities" in row
                and isinstance(row["conflicting_activities"], list)
                for row in leaves
            )
        )
        overlaps = [
            row for row in (leaves or [])
            if isinstance(row, dict) and len(row.get("conflicting_activities") or []) > 0
        ]
        overlap_items_valid = len(overlaps) >= 1 and all(
            isinstance(act, dict)
            and isinstance(act.get("activity_id"), int)
            and isinstance(act.get("title"), str)
            and act.get("start_time") is not None
            and act.get("end_time") is not None
            for row in overlaps
            for act in row["conflicting_activities"]
        )
        ok = st == 200 and all_have_list and overlap_items_valid
        sample_conflict = (
            f"leave_id={overlaps[0].get('leave_id')}, conflicts={len(overlaps[0].get('conflicting_activities') or [])}"
            if overlaps
            else "none"
        )
        self._record(
            group,
            "TEACHER GET /api/governance/leaves (class_id=1) -> conflicting_activities overlap detected",
            ok,
            f"HTTP {st}, leaves={len(leaves) if isinstance(leaves, list) else None}, "
            f"leaves_with_conflicts={len(overlaps)}, sample=({sample_conflict})"
            + ("" if ok else f" | body={raw[:140]}"),
        )

    # ------------------------------------------------------------------
    # 8. Activities Check-In Countdown Metadata
    # ------------------------------------------------------------------
    @staticmethod
    def _validate_countdown_items(activities: Any) -> Tuple[bool, int, int]:
        if not isinstance(activities, list) or len(activities) == 0:
            return False, 0, 0
        active_count = 0
        for act in activities:
            if not isinstance(act, dict):
                return False, 0, 0
            if (
                "active_session_expires_at" not in act
                or "active_session_remaining_seconds" not in act
            ):
                return False, 0, 0
            exp_at = act.get("active_session_expires_at")
            rem_sec = act.get("active_session_remaining_seconds")
            if act.get("active_session") is None:
                if exp_at is not None or rem_sec is not None:
                    return False, 0, 0
            else:
                active_count += 1
                if exp_at is not None and (not isinstance(exp_at, str) or not exp_at.strip()):
                    return False, 0, 0
                if rem_sec is not None and (
                    not isinstance(rem_sec, int)
                    or isinstance(rem_sec, bool)
                    or rem_sec < 0
                ):
                    return False, 0, 0
        return True, len(activities), active_count

    def verify_activities_checkin_countdown_metadata(self) -> None:
        group = "8. Activities Check-In Countdown Metadata"
        comm_token = self.tokens.get("committee_c1")
        stu_token = self.tokens.get("student_c1")
        if not comm_token or not stu_token:
            self._record(group, "Prerequisite tokens", False, "Missing committee_c1 or student_c1 token")
            return

        for role_label, tok in (("COMMITTEE", comm_token), ("STUDENT", stu_token)):
            st, raw, data = self._request("GET", "/api/activities", token=tok)
            activities = (data or {}).get("activities") if isinstance(data, dict) else None
            typed_ok, total_acts, active_acts = self._validate_countdown_items(activities)
            ok = st == 200 and typed_ok and active_acts >= 1
            self._record(
                group,
                f"{role_label} GET /api/activities -> active_session countdown fields typed",
                ok,
                f"HTTP {st}, total_activities={total_acts}, active_sessions={active_acts}, typed_ok={typed_ok}"
                + ("" if ok else f" | body={raw[:140]}"),
            )

    # ------------------------------------------------------------------
    # 9. Transparent PBKDF2-SHA256 Hash Compatibility
    # ------------------------------------------------------------------
    def verify_pbkdf2_hash_compatibility(self) -> None:
        group = "9. PBKDF2-SHA256 Hash Compatibility"
        targets = [
            ("2024150065", "STUDENT"),
            ("2024401016", "COMMITTEE"),
        ]
        for account, expected_role in targets:
            attempts_ok = True
            statuses: List[int] = []
            last_err = ""
            for _ in range(2):
                st, raw, data = self._request(
                    "POST",
                    "/api/auth/login",
                    body={"account": account, "password": "123456"},
                )
                statuses.append(st)
                tok = (data or {}).get("token") or (data or {}).get("access_token") or ""
                role = ((data or {}).get("user") or {}).get("role")
                if not (st == 200 and bool(tok) and role == expected_role):
                    attempts_ok = False
                    last_err = raw[:140]
            self._record(
                group,
                f"Repeated login {account} ({expected_role}) -> HTTP 200",
                attempts_ok,
                f"statuses={statuses}, role={expected_role}"
                + ("" if attempts_ok else f" | body={last_err}"),
            )

    # ------------------------------------------------------------------
    # 11. Profile Column-Level RBAC & Validation (PUT /api/auth/profile)
    # ------------------------------------------------------------------
    @staticmethod
    def _fetch_student_profile_db(student_no: str) -> Optional[Tuple[Optional[str], Optional[str], Optional[str]]]:
        conn = _db_connect(autocommit=True)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT phone, email, avatar_color FROM student WHERE student_no = %s LIMIT 1",
                    (student_no,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                return (row[0], row[1], row[2])
        finally:
            conn.close()

    @staticmethod
    def _restore_student_profile_db(
        student_no: str,
        orig_phone: Optional[str],
        orig_email: Optional[str],
        orig_color: Optional[str],
    ) -> None:
        conn = _db_connect(autocommit=False)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE student SET phone = %s, email = %s, avatar_color = %s WHERE student_no = %s",
                    (orig_phone, orig_email, orig_color, student_no),
                )
            conn.commit()
        finally:
            conn.close()

    def verify_profile_update_and_permissions(self) -> None:
        group = "11. Profile Column-Level RBAC & Validation"
        stu_token = self.tokens.get("student_c1")
        if not stu_token:
            self._record(group, "Prerequisite token", False, "Missing student_c1 token")
            return

        target_student_no = "2024150065"

        # 11a. Unauthenticated PUT /api/auth/profile -> 401
        st_unauth, raw_unauth, data_unauth = self._request(
            "PUT",
            "/api/auth/profile",
            body={"phone": "13800138000"},
        )
        cn_unauth, msg_unauth = _is_clean_chinese_error(data_unauth, raw_unauth)
        ok_unauth = st_unauth == 401 and cn_unauth
        self._record(
            group,
            "Unauthenticated PUT /api/auth/profile -> 401",
            ok_unauth,
            f"HTTP {st_unauth}, msg={msg_unauth[:120]}"
            + ("" if ok_unauth else f" | raw={raw_unauth[:140]}"),
        )

        # 11b. Invalid phone format -> 400
        st_bad_phone, raw_bp, data_bp = self._request(
            "PUT",
            "/api/auth/profile",
            token=stu_token,
            body={"phone": "12345-bad"},
        )
        cn_bp, msg_bp = _is_clean_chinese_error(data_bp, raw_bp)
        ok_bp = st_bad_phone == 400 and cn_bp
        self._record(
            group,
            "STUDENT PUT /api/auth/profile invalid phone -> 400",
            ok_bp,
            f"HTTP {st_bad_phone}, msg={msg_bp[:120]}"
            + ("" if ok_bp else f" | raw={raw_bp[:140]}"),
        )

        # 11c. Invalid avatar_color format -> 400
        st_bad_color, raw_bc, data_bc = self._request(
            "PUT",
            "/api/auth/profile",
            token=stu_token,
            body={"avatar_color": "not-a-hex-color"},
        )
        cn_bc, msg_bc = _is_clean_chinese_error(data_bc, raw_bc)
        ok_bc = st_bad_color == 400 and cn_bc
        self._record(
            group,
            "STUDENT PUT /api/auth/profile invalid avatar_color -> 400",
            ok_bc,
            f"HTTP {st_bad_color}, msg={msg_bc[:120]}"
            + ("" if ok_bc else f" | raw={raw_bc[:140]}"),
        )

        # 11d. Student privilege escalation: modifying teacher-only office_location -> 403
        st_esc, raw_esc, data_esc = self._request(
            "PUT",
            "/api/auth/profile",
            token=stu_token,
            body={"office_location": "致真楼L3-999"},
        )
        cn_esc, msg_esc = _is_clean_chinese_error(data_esc, raw_esc)
        ok_esc = st_esc == 403 and cn_esc
        self._record(
            group,
            "STUDENT PUT /api/auth/profile office_location escalation -> 403",
            ok_esc,
            f"HTTP {st_esc}, msg={msg_esc[:120]}"
            + ("" if ok_esc else f" | raw={raw_esc[:140]}"),
        )

        # 11e & 11f. Valid update of phone/email/avatar_color for 2024150065 -> 200 persisted, then exact restore
        orig_db = self._fetch_student_profile_db(target_student_no)
        st_me0, raw_me0, data_me0 = self._request("GET", "/api/auth/me", token=stu_token)
        me0_user = (data_me0 or {}).get("user") if isinstance(data_me0, dict) else {}
        if orig_db is None or st_me0 != 200 or not isinstance(me0_user, dict):
            self._record(
                group,
                f"Capture original profile snapshot for {target_student_no}",
                False,
                f"db_row={orig_db}, GET /api/auth/me HTTP {st_me0} | body={raw_me0[:120]}",
            )
            return

        orig_phone, orig_email, orig_color = orig_db
        test_phone = "13912345678" if orig_phone != "13912345678" else "13987654321"
        test_email = f"verify_{self.run_tag}@mails.szu.edu.cn"
        test_color = "#7C3AED" if (orig_color or "").upper() != "#7C3AED" else "#0F766E"

        try:
            st_upd, raw_upd, data_upd = self._request(
                "PUT",
                "/api/auth/profile",
                token=stu_token,
                body={
                    "phone": test_phone,
                    "email": test_email,
                    "avatar_color": test_color,
                },
            )
            st_me1, raw_me1, data_me1 = self._request("GET", "/api/auth/me", token=stu_token)
            me1_user = (data_me1 or {}).get("user") if isinstance(data_me1, dict) else {}
            ok_upd = (
                st_upd == 200
                and isinstance(data_upd, dict)
                and data_upd.get("ok") is True
                and data_upd.get("phone") == test_phone
                and data_upd.get("email") == test_email
                and str(data_upd.get("avatar_color") or "").upper() == test_color
                and st_me1 == 200
                and isinstance(me1_user, dict)
                and me1_user.get("phone") == test_phone
                and me1_user.get("email") == test_email
                and str(me1_user.get("avatar_color") or "").upper() == test_color
            )
            self._record(
                group,
                f"STUDENT ({target_student_no}) PUT /api/auth/profile valid phone/email/avatar_color -> 200 & persisted",
                ok_upd,
                (
                    f"PUT HTTP {st_upd}, GET /me HTTP {st_me1}, "
                    f"phone={me1_user.get('phone')}, email={me1_user.get('email')}, "
                    f"avatar_color={me1_user.get('avatar_color')}"
                    + ("" if ok_upd else f" | put_body={raw_upd[:140]} | me_body={raw_me1[:100]}")
                ),
            )
        finally:
            restore_payload: Dict[str, Any] = {}
            if orig_phone is not None:
                restore_payload["phone"] = orig_phone
            if orig_email:
                restore_payload["email"] = orig_email
            if orig_color:
                restore_payload["avatar_color"] = orig_color

            st_res = 0
            raw_res = ""
            if restore_payload:
                st_res, raw_res, _ = self._request(
                    "PUT",
                    "/api/auth/profile",
                    token=stu_token,
                    body=restore_payload,
                )

            # 若原库字段含 NULL 或大小写差异，用数据库精准回写兜底确保零漂移
            after_db = self._fetch_student_profile_db(target_student_no)
            if after_db != orig_db:
                self._restore_student_profile_db(target_student_no, orig_phone, orig_email, orig_color)
                after_db = self._fetch_student_profile_db(target_student_no)

            st_me2, _, data_me2 = self._request("GET", "/api/auth/me", token=stu_token)
            me2_user = (data_me2 or {}).get("user") if isinstance(data_me2, dict) else {}
            ok_restore = (
                (not restore_payload or st_res == 200)
                and after_db == orig_db
                and st_me2 == 200
                and isinstance(me2_user, dict)
                and (me2_user.get("phone") or None) == (orig_phone or None)
                and me2_user.get("email") == orig_email
                and (
                    orig_color is None
                    or str(me2_user.get("avatar_color") or "").upper() == orig_color.upper()
                )
            )
            self._record(
                group,
                f"STUDENT ({target_student_no}) PUT /api/auth/profile exact original values restored (0 residue)",
                ok_restore,
                f"restore HTTP {st_res}, db_match={after_db == orig_db}, "
                f"phone={orig_phone}, email={orig_email}, avatar_color={orig_color}"
                + ("" if ok_restore else f" | after_db={after_db} | restore_body={raw_res[:120]}"),
            )

    # ------------------------------------------------------------------
    # 12. v12 New Features Full Round-Trip & Zero-Residue Cleanup
    # ------------------------------------------------------------------
    @staticmethod
    def _delete_waitlist_row_db(waitlist_id: int) -> None:
        conn = _db_connect(autocommit=False)
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM activity_waitlist WHERE waitlist_id = %s", (waitlist_id,))
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def _delete_consultation_row_db(consultation_id: int) -> None:
        conn = _db_connect(autocommit=False)
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM mentor_consultation WHERE consultation_id = %s", (consultation_id,))
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def _count_table_rows_db(table_name: str) -> int:
        conn = _db_connect(autocommit=True)
        try:
            with conn.cursor() as cur:
                cur.execute(f"SELECT COUNT(*) FROM `{table_name}`")
                return int(cur.fetchone()[0])
        finally:
            conn.close()

    def verify_v12_new_features(self) -> None:
        group = "12. v12 New Features Round-Trip"
        stu_tok = self.tokens.get("student_c1")
        com_tok = self.tokens.get("committee_c1")
        coun_tok = self.tokens.get("teacher_counselor")
        adv_tok = self.tokens.get("teacher_advisor")
        if not (stu_tok and com_tok and coun_tok and adv_tok):
            self._record(
                group,
                "Prerequisite tokens",
                False,
                f"stu={bool(stu_tok)}, com={bool(com_tok)}, coun={bool(coun_tok)}, adv={bool(adv_tok)}",
            )
            return

        # 12a. Full activity #5: POST /waitlist -> GET rank -> DELETE /waitlist -> cleanup exact row
        wl_baseline_cnt = int(self.pre_snap["table_counts"]["activity_waitlist"])
        created_wl_id: Optional[int] = None
        try:
            st_j, raw_j, data_j = self._request(
                "POST",
                "/api/activities/5/waitlist",
                token=stu_tok,
                body={"queue_note": f"[AUTO_TEST_{self.run_tag}] 满员活动候补往返回归"},
            )
            created_wl_id = (data_j or {}).get("waitlist_id") if isinstance(data_j, dict) else None
            q_pos = (data_j or {}).get("queue_position") if isinstance(data_j, dict) else None
            ok_j = (
                st_j == 200
                and isinstance(created_wl_id, int)
                and created_wl_id > 0
                and (data_j or {}).get("waitlist_status") == "WAITING"
                and isinstance(q_pos, int)
                and q_pos >= 1
            )
            self._record(
                group,
                "STUDENT POST /api/activities/5/waitlist -> 200 WAITING & queue_position",
                ok_j,
                f"HTTP {st_j}, waitlist_id={created_wl_id}, queue_position={q_pos}"
                + ("" if ok_j else f" | body={raw_j[:140]}"),
            )

            st_d5, raw_d5, data_d5 = self._request("GET", "/api/activities/5", token=stu_tok)
            ok_pos = (
                st_d5 == 200
                and isinstance(data_d5, dict)
                and data_d5.get("my_waitlist_status") == "WAITING"
                and data_d5.get("my_waitlist_position") == q_pos
                and data_d5.get("waitlist_roster") == []
            )
            self._record(
                group,
                "STUDENT GET /api/activities/5 -> verifies queue rank & empty waitlist_roster",
                ok_pos,
                f"HTTP {st_d5}, my_waitlist_status={(data_d5 or {}).get('my_waitlist_status')}, "
                f"my_waitlist_position={(data_d5 or {}).get('my_waitlist_position')}"
                + ("" if ok_pos else f" | body={raw_d5[:140]}"),
            )

            st_l, raw_l, data_l = self._request("DELETE", "/api/activities/5/waitlist", token=stu_tok)
            ok_l = (
                st_l == 200
                and isinstance(data_l, dict)
                and data_l.get("waitlist_status") == "CANCELLED"
            )
            self._record(
                group,
                "STUDENT DELETE /api/activities/5/waitlist -> 200 CANCELLED",
                ok_l,
                f"HTTP {st_l}, waitlist_status={(data_l or {}).get('waitlist_status')}"
                + ("" if ok_l else f" | body={raw_l[:140]}"),
            )
        finally:
            if created_wl_id is not None:
                self._delete_waitlist_row_db(created_wl_id)

        wl_after_cnt = self._count_table_rows_db("activity_waitlist")
        self._record(
            group,
            f"activity_waitlist cleanup restored to exact baseline ({wl_baseline_cnt})",
            wl_after_cnt == wl_baseline_cnt,
            f"activity_waitlist_rows={wl_after_cnt}/{wl_baseline_cnt}",
        )

        # 12b. Leave create -> DELETE /api/governance/leaves/{new_id} withdraw round-trip
        created_leave_id: Optional[int] = None
        try:
            st_lc, raw_lc, data_lc = self._request(
                "POST",
                "/api/governance/leaves",
                token=stu_tok,
                body={
                    "leave_type": "PERSONAL",
                    "start_time": "2027-07-10 09:00:00",
                    "end_time": "2027-07-10 18:00:00",
                    "destination": "深圳市南山区粤海街道",
                    "emergency_contact": "许家长 13800138000",
                    "reason": f"[AUTO_TEST_{self.run_tag}] 待审请假撤回往返测试",
                },
            )
            created_leave_id = (data_lc or {}).get("leave_id") if isinstance(data_lc, dict) else None
            ok_lc = (
                st_lc == 200
                and isinstance(created_leave_id, int)
                and created_leave_id > 0
                and (data_lc or {}).get("approval_status") == "PENDING"
            )
            self._record(
                group,
                "STUDENT POST /api/governance/leaves create PENDING -> 200",
                ok_lc,
                f"HTTP {st_lc}, leave_id={created_leave_id}"
                + ("" if ok_lc else f" | body={raw_lc[:140]}"),
            )

            if created_leave_id is not None:
                st_ld, raw_ld, data_ld = self._request(
                    "DELETE",
                    f"/api/governance/leaves/{created_leave_id}",
                    token=stu_tok,
                )
                st_ld2, _, _ = self._request(
                    "DELETE",
                    f"/api/governance/leaves/{created_leave_id}",
                    token=stu_tok,
                )
                ok_ld = (
                    st_ld == 200
                    and isinstance(data_ld, dict)
                    and data_ld.get("ok") is True
                    and st_ld2 == 404
                )
                if st_ld == 200:
                    created_leave_id = None
                self._record(
                    group,
                    "STUDENT DELETE /api/governance/leaves/{new_id} withdraw -> 200 & 404 after",
                    ok_ld,
                    f"DELETE HTTP {st_ld}, second DELETE HTTP {st_ld2}"
                    + ("" if ok_ld else f" | body={raw_ld[:140]}"),
                )
        finally:
            if created_leave_id is not None:
                self._request("DELETE", f"/api/governance/leaves/{created_leave_id}", token=stu_tok)

        # 12c. Expense claim create -> DELETE /api/finance/claims/{new_id} withdraw round-trip
        created_claim_id: Optional[int] = None
        try:
            st_cc, raw_cc, data_cc = self._request(
                "POST",
                "/api/finance/claims",
                token=stu_tok,
                body={
                    "budget_id": 1,
                    "claim_title": f"[AUTO_TEST_{self.run_tag}] 待审报销撤回测试",
                    "claim_amount": 25.50,
                    "expense_date": "2026-12-20",
                    "claim_reason": "自动化回归验证待审报销撤回闭环",
                },
            )
            created_claim_id = (data_cc or {}).get("claim_id") if isinstance(data_cc, dict) else None
            ok_cc = (
                st_cc == 200
                and isinstance(created_claim_id, int)
                and created_claim_id > 0
                and (data_cc or {}).get("audit_status") == "PENDING"
            )
            self._record(
                group,
                "STUDENT POST /api/finance/claims create PENDING -> 200",
                ok_cc,
                f"HTTP {st_cc}, claim_id={created_claim_id}"
                + ("" if ok_cc else f" | body={raw_cc[:140]}"),
            )

            if created_claim_id is not None:
                st_cd, raw_cd, data_cd = self._request(
                    "DELETE",
                    f"/api/finance/claims/{created_claim_id}",
                    token=stu_tok,
                )
                st_cd2, _, _ = self._request(
                    "DELETE",
                    f"/api/finance/claims/{created_claim_id}",
                    token=stu_tok,
                )
                ok_cd = (
                    st_cd == 200
                    and isinstance(data_cd, dict)
                    and data_cd.get("ok") is True
                    and st_cd2 == 404
                )
                if st_cd == 200:
                    created_claim_id = None
                self._record(
                    group,
                    "STUDENT DELETE /api/finance/claims/{new_id} withdraw -> 200 & 404 after",
                    ok_cd,
                    f"DELETE HTTP {st_cd}, second DELETE HTTP {st_cd2}"
                    + ("" if ok_cd else f" | body={raw_cd[:140]}"),
                )
        finally:
            if created_claim_id is not None:
                self._request("DELETE", f"/api/finance/claims/{created_claim_id}", token=stu_tok)

        # 12d. Mentoring consultations (POST REQUESTED + GET verify + zero-CDC cleanup), OLAP rollup, live-board
        mc_baseline_cnt = int(self.pre_snap["table_counts"]["mentor_consultation"])
        created_mc_id: Optional[int] = None
        try:
            st_mc_post, raw_mcp, data_mcp = self._request(
                "POST",
                "/api/mentoring/consultations",
                token=stu_tok,
                body={
                    "topic_category": "RESEARCH_LAB",
                    "topic_title": f"[AUTO_TEST_{self.run_tag}] 导师约谈预约回归验证",
                    "student_agenda": "自动化测试预约提纲：验证触发器时段冲突检查与服务端权威导师绑定，测完即时清理。",
                    "scheduled_start": "2027-08-18 15:00:00",
                    "scheduled_end": "2027-08-18 15:45:00",
                    "meeting_location": "致真楼L4-408导师办公室",
                },
            )
            created_mc_id = (data_mcp or {}).get("consultation_id") if isinstance(data_mcp, dict) else None
            ok_mcp = (
                st_mc_post == 200
                and isinstance(created_mc_id, int)
                and created_mc_id > 0
                and (data_mcp or {}).get("consultation_status") == "REQUESTED"
            )
            self._record(
                group,
                "STUDENT POST /api/mentoring/consultations -> 200 REQUESTED (zero CDC write)",
                ok_mcp,
                f"HTTP {st_mc_post}, consultation_id={created_mc_id}"
                + ("" if ok_mcp else f" | body={raw_mcp[:140]}"),
            )

            st_mc_get, raw_mcg, data_mcg = self._request(
                "GET",
                "/api/mentoring/consultations",
                token=adv_tok,
            )
            adv_rows = (data_mcg or {}).get("consultations") if isinstance(data_mcg, dict) else []
            found_new_mc = any(
                isinstance(r, dict) and r.get("consultation_id") == created_mc_id
                for r in (adv_rows or [])
            )
            ok_mcg = st_mc_get == 200 and isinstance(adv_rows, list) and (created_mc_id is None or found_new_mc)
            self._record(
                group,
                "ADVISOR GET /api/mentoring/consultations -> sees new REQUESTED appointment",
                ok_mcg,
                f"HTTP {st_mc_get}, total_rows={len(adv_rows or [])}, found_new_id={found_new_mc}"
                + ("" if ok_mcg else f" | body={raw_mcg[:140]}"),
            )
        finally:
            if created_mc_id is not None:
                self._delete_consultation_row_db(created_mc_id)

        mc_after_cnt = self._count_table_rows_db("mentor_consultation")
        self._record(
            group,
            f"mentor_consultation cleanup restored to exact baseline ({mc_baseline_cnt})",
            mc_after_cnt == mc_baseline_cnt,
            f"mentor_consultation_rows={mc_after_cnt}/{mc_baseline_cnt}",
        )

        # OLAP rollup by stored generated column trans_ym
        st_olap, raw_olap, data_olap = self._request(
            "GET",
            "/api/finance/olap-rollup?month=2026-12",
            token=coun_tok,
            headers={"X-Class-Id": "1"},
        )
        p_sum = (data_olap or {}).get("period_summary") if isinstance(data_olap, dict) else {}
        exp_c1_bal = float(self.pre_snap["balances"][1])
        ok_olap = (
            st_olap == 200
            and isinstance(data_olap, dict)
            and data_olap.get("selected_month") == "2026-12"
            and isinstance(p_sum, dict)
            and abs(float(p_sum.get("closing_balance", -1.0)) - exp_c1_bal) < 1e-6
        )
        self._record(
            group,
            "COUNSELOR GET /api/finance/olap-rollup?month=2026-12 -> 200 & closing_balance matches",
            ok_olap,
            f"HTTP {st_olap}, selected_month={(data_olap or {}).get('selected_month')}, "
            f"closing_balance={p_sum.get('closing_balance') if isinstance(p_sum, dict) else None} (exp {exp_c1_bal:.2f})"
            + ("" if ok_olap else f" | body={raw_olap[:140]}"),
        )

        # Active checkin session live-board
        active_sess_id = 5
        st_alist, _, data_alist = self._request("GET", "/api/activities", token=com_tok)
        if st_alist == 200 and isinstance(data_alist, dict):
            for act in data_alist.get("activities") or []:
                asess = act.get("active_session") if isinstance(act, dict) else None
                if isinstance(asess, dict) and asess.get("session_id"):
                    active_sess_id = int(asess["session_id"])
                    break
        st_lb, raw_lb, data_lb = self._request(
            "GET",
            f"/api/activities/sessions/{active_sess_id}/live-board",
            token=com_tok,
        )
        ok_lb = (
            st_lb == 200
            and isinstance(data_lb, dict)
            and int(data_lb.get("session_id") or 0) == active_sess_id
            and bool(str(data_lb.get("checkin_code") or "").strip())
            and isinstance(data_lb.get("recent_checkins"), list)
        )
        self._record(
            group,
            f"COMMITTEE GET /api/activities/sessions/{active_sess_id}/live-board -> 200",
            ok_lb,
            f"HTTP {st_lb}, session_id={(data_lb or {}).get('session_id')}, "
            f"expected={(data_lb or {}).get('expected_count')}, checked_in={(data_lb or {}).get('checked_in_count')}"
            + ("" if ok_lb else f" | body={raw_lb[:140]}"),
        )

        # 12e. PUT /api/auth/password -> old JWT 401 -> new JWT 200 -> immediately restore '123456'
        temp_pwd = f"V12Tmp_{self.run_tag}"
        new_stu_tok: Optional[str] = None
        pwd_changed = False
        try:
            st_p1, raw_p1, data_p1 = self._request(
                "PUT",
                "/api/auth/password",
                token=stu_tok,
                body={"old_password": "123456", "new_password": temp_pwd},
            )
            new_stu_tok = (data_p1 or {}).get("token") or (data_p1 or {}).get("access_token") if isinstance(data_p1, dict) else None
            pwd_changed = st_p1 == 200 and bool(new_stu_tok)
            self._record(
                group,
                "STUDENT PUT /api/auth/password -> 200 & issues refreshed JWT",
                pwd_changed,
                f"HTTP {st_p1}, ok={(data_p1 or {}).get('ok')}, new_token_len={len(new_stu_tok or '')}"
                + ("" if pwd_changed else f" | body={raw_p1[:140]}"),
            )

            if pwd_changed and new_stu_tok:
                st_old, raw_old, _ = self._request("GET", "/api/auth/me", token=stu_tok)
                self._record(
                    group,
                    "GET /api/auth/me with OLD JWT after password change -> 401 revoked",
                    st_old == 401,
                    f"HTTP {st_old}" + ("" if st_old == 401 else f" | body={raw_old[:140]}"),
                )

                st_new, raw_new, data_new = self._request("GET", "/api/auth/me", token=new_stu_tok)
                ok_new = st_new == 200 and isinstance(data_new, dict) and data_new.get("role") == "STUDENT"
                self._record(
                    group,
                    "GET /api/auth/me with NEW JWT after password change -> 200 valid",
                    ok_new,
                    f"HTTP {st_new}, role={(data_new or {}).get('role')}"
                    + ("" if ok_new else f" | body={raw_new[:140]}"),
                )
        finally:
            if pwd_changed and new_stu_tok:
                st_rst, raw_rst, data_rst = self._request(
                    "PUT",
                    "/api/auth/password",
                    token=new_stu_tok,
                    body={"old_password": temp_pwd, "new_password": "123456"},
                )
                restored_tok = (data_rst or {}).get("token") if isinstance(data_rst, dict) else None
                if restored_tok:
                    self.tokens["student_c1"] = restored_tok
                st_relogin, raw_relogin, _ = self._request(
                    "POST",
                    "/api/auth/login",
                    body={"account": "2024150065", "password": "123456"},
                )
                ok_rst = st_rst == 200 and st_relogin == 200
                self._record(
                    group,
                    "STUDENT PUT /api/auth/password restored to '123456' & login verified -> 200",
                    ok_rst,
                    f"restore HTTP {st_rst}, relogin HTTP {st_relogin}"
                    + ("" if ok_rst else f" | rst={raw_rst[:100]} | relogin={raw_relogin[:100]}"),
                )

    def verify_post_test_zero_pollution(self) -> None:
        group = "10. Post-Test Zero-Pollution Gate"
        post_snap = _snapshot_db_baseline()
        diff_tables = {
            t: (self.pre_snap["table_counts"][t], post_snap["table_counts"][t])
            for t in EXPECTED_26_TABLES
            if self.pre_snap["table_counts"][t] != post_snap["table_counts"][t]
        }
        ok = (
            post_snap["total_rows"] == self.pre_snap["total_rows"]
            and not diff_tables
            and post_snap["cdc_count"] == self.pre_snap["cdc_count"]
            and post_snap["balances"] == self.pre_snap["balances"]
        )
        self._record(
            group,
            "26-table row counts, CDC length & 3 fund balances conserved (0 residue)",
            ok,
            f"rows={post_snap['total_rows']:,}/{self.pre_snap['total_rows']:,}, "
            f"cdc={post_snap['cdc_count']}/{self.pre_snap['cdc_count']}, "
            f"diff_tables={diff_tables or 'NONE'}",
        )

    def run_all(self) -> int:
        print(f"=== API Workflow & CRUD Round-Trip Suite against {self.base_url} ===")
        self.pre_snap = _snapshot_db_baseline()
        self._record(
            "0. Pre-Test DB Baseline",
            f"26-table total_rows >= {MIN_TOTAL_ROWS:,} & 3 fund accounts balanced",
            self.pre_snap["total_rows"] >= MIN_TOTAL_ROWS and set(self.pre_snap["balances"].keys()) == {1, 2, 3},
            f"total_rows={self.pre_snap['total_rows']:,}, cdc={self.pre_snap['cdc_count']}, "
            f"balances={[str(self.pre_snap['balances'].get(i)) for i in (1, 2, 3)]}",
        )

        self._login("committee_c1", "2024401016", "123456", "COMMITTEE")
        self._login("student_c1", "2024150065", "123456", "STUDENT")
        self._login("teacher_counselor", "T2024001", "123456", "TEACHER")
        self._login("teacher_advisor", "T2024007", "123456", "TEACHER")

        self.verify_registration_validation()
        self.verify_activity_crud_and_triggers()
        self.verify_activity_summaries_hub()
        self.verify_notices_and_announcements_crud()
        self.verify_cdc_and_finance_baseline()
        self.verify_monthly_cashflow_role_separation()
        self.verify_leave_activity_conflict_detection()
        self.verify_activities_checkin_countdown_metadata()
        self.verify_pbkdf2_hash_compatibility()
        self.verify_profile_update_and_permissions()
        self.verify_v12_new_features()
        self.verify_post_test_zero_pollution()

        total = len(self.results)
        passed = sum(1 for r in self.results if r.passed)
        failed = total - passed
        print("\n=== Summary ===")
        print(f"Total assertions: {total} | Passed: {passed} | Failed: {failed}")
        if failed > 0:
            print("Failed checks:")
            for r in self.results:
                if not r.passed:
                    print(f"  - [{r.group}] {r.name}: {r.detail}")
            return 1
        print("ALL API WORKFLOWS & CRUD ROUND-TRIPS VERIFIED (100% PASS, ZERO LEFTOVERS).")
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Automated API CRUD Round-Trip & Workflow Verification Suite."
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"Target FastAPI server URL (default: {DEFAULT_BASE_URL})",
    )
    args = parser.parse_args()
    runner = ApiWorkflowRunner(base_url=args.base_url)
    return runner.run_all()


if __name__ == "__main__":
    sys.exit(main())
