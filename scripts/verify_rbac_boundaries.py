"""
scripts/verify_rbac_boundaries.py
=================================
3-Role x 3-Grade API RBAC Penetration & Privacy Boundary Verification Suite.

Executes read-only GET probes and non-mutating 401/403 boundary checks against
a live FastAPI server (default: http://127.0.0.1:8000) using only Python's
standard library (`urllib.request`), leaving MySQL golden demo state untouched.

Usage:
    python scripts/verify_rbac_boundaries.py
    python scripts/verify_rbac_boundaries.py --base-url http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_BASE_URL = "http://127.0.0.1:8000"


@dataclass
class CheckResult:
    group: str
    name: str
    passed: bool
    detail: str


class RbacPenetrationRunner:
    """Read-only HTTP penetration verifier for 3-role x 3-grade RBAC boundaries."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.results: List[CheckResult] = []
        self.tokens: Dict[str, str] = {}
        self.users: Dict[str, Dict[str, Any]] = {}

    def _request_full(
        self,
        method: str,
        path: str,
        *,
        token: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
        body: Optional[Dict[str, Any]] = None,
        timeout: float = 15.0,
    ) -> Tuple[int, Dict[str, str], str, Any]:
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
            raise RuntimeError(f"Failed to connect to {url}: {exc}") from exc

        try:
            parsed = json.loads(raw_text) if raw_text else None
        except json.JSONDecodeError:
            parsed = None

        return status_code, resp_headers, raw_text, parsed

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
        status_code, _, raw_text, parsed = self._request_full(
            method,
            path,
            token=token,
            headers=headers,
            body=body,
            timeout=timeout,
        )
        return status_code, raw_text, parsed

    def _record(self, group: str, name: str, condition: bool, detail: str) -> None:
        self.results.append(
            CheckResult(group=group, name=name, passed=bool(condition), detail=detail)
        )
        tag = "PASS" if condition else "FAIL"
        print(f"[{tag}] [{group}] {name} -> {detail}")

    # ------------------------------------------------------------------
    # 1. Unauthenticated 401 Guard
    # ------------------------------------------------------------------
    def verify_unauthenticated_401(self) -> None:
        group = "1. Unauthenticated 401 Guard"
        targets = [
            "/api/dashboard/overview",
            "/api/chronicle/overview",
            "/api/kernel/search?q=2026",
        ]
        for path in targets:
            status_code, raw_text, _ = self._request("GET", path)
            self._record(
                group,
                f"GET {path} (no token)",
                status_code == 401,
                f"HTTP {status_code}" + ("" if status_code == 401 else f" | body={raw_text[:180]}"),
            )

    # ------------------------------------------------------------------
    # 2. Real Logins (POST /api/auth/login, password 123456)
    # ------------------------------------------------------------------
    def verify_real_logins(self) -> None:
        group = "2. Real Logins"
        accounts = [
            {
                "key": "student_c1",
                "account": "2024150065",
                "expected_name": "许明川",
                "expected_role": "STUDENT",
                "expected_class_id": 1,
            },
            {
                "key": "committee_c1",
                "account": "2024401016",
                "expected_name": "顾景行",
                "expected_role": "COMMITTEE",
                "expected_class_id": 1,
            },
            {
                "key": "committee_c2",
                "account": "2025681126",
                "expected_name": "林书瑶",
                "expected_role": "COMMITTEE",
                "expected_class_id": 2,
            },
            {
                "key": "teacher_counselor",
                "account": "陆承安",
                "expected_name": "陆承安",
                "expected_role": "TEACHER",
                "expected_class_id": None,
            },
        ]

        for spec in accounts:
            status_code, raw_text, data = self._request(
                "POST",
                "/api/auth/login",
                body={"account": spec["account"], "password": "123456"},
            )
            if status_code != 200 or not isinstance(data, dict):
                self._record(
                    group,
                    f"Login {spec['account']}",
                    False,
                    f"Expected HTTP 200 JSON, got HTTP {status_code}: {raw_text[:200]}",
                )
                continue

            token = data.get("token") or data.get("access_token") or ""
            user = data.get("user") or {}
            actual_name = user.get("real_name") or user.get("name")
            actual_role = user.get("role")
            actual_class_id = user.get("class_id")

            ok = (
                bool(token)
                and actual_name == spec["expected_name"]
                and actual_role == spec["expected_role"]
                and (
                    spec["expected_class_id"] is None
                    or actual_class_id == spec["expected_class_id"]
                )
            )
            if token:
                self.tokens[spec["key"]] = token
                self.users[spec["key"]] = user

            self._record(
                group,
                f"Login {spec['account']} ({spec['expected_name']})",
                ok,
                (
                    f"HTTP {status_code}, name={actual_name}, role={actual_role}, "
                    f"class_id={actual_class_id}, student_id={user.get('student_id')}, "
                    f"token_len={len(token)}"
                ),
            )

    # ------------------------------------------------------------------
    # 3. Ordinary STUDENT Privacy Assertions
    # ------------------------------------------------------------------
    def verify_student_privacy(self) -> None:
        group = "3. STUDENT Privacy"
        token = self.tokens.get("student_c1")
        if not token:
            self._record(group, "Prerequisite token", False, "Missing student_c1 token")
            return

        # 3a. GET /api/finance/overview
        st, _, data = self._request("GET", "/api/finance/overview", token=token)
        ok_fin = (
            st == 200
            and isinstance(data, dict)
            and data.get("account") is None
            and data.get("transactions") == []
            and data.get("view_scope") == "STUDENT_APPLY"
        )
        self._record(
            group,
            "GET /api/finance/overview isolation",
            ok_fin,
            (
                f"HTTP {st}, account={data.get('account') if isinstance(data, dict) else 'N/A'}, "
                f"tx_len={len(data.get('transactions', [])) if isinstance(data, dict) else 'N/A'}, "
                f"view_scope={data.get('view_scope') if isinstance(data, dict) else 'N/A'}"
            ),
        )

        # 3b. GET /api/finance/olap-rollup -> HTTP 403
        st, raw_text, _ = self._request("GET", "/api/finance/olap-rollup", token=token)
        self._record(
            group,
            "GET /api/finance/olap-rollup -> 403",
            st == 403,
            f"HTTP {st}" + ("" if st == 403 else f" | body={raw_text[:180]}"),
        )

        # 3c. GET /api/activities -> approved_budgets == [] and every item budget_title is None
        st, _, data = self._request("GET", "/api/activities", token=token)
        activities = data.get("activities") if isinstance(data, dict) else None
        approved_budgets = data.get("approved_budgets") if isinstance(data, dict) else None
        leaked_budget_titles = [
            a.get("activity_id")
            for a in (activities or [])
            if a.get("budget_title") is not None
        ]
        ok_act = (
            st == 200
            and approved_budgets == []
            and isinstance(activities, list)
            and len(activities) > 0
            and len(leaked_budget_titles) == 0
        )
        self._record(
            group,
            "GET /api/activities hides budget metadata",
            ok_act,
            (
                f"HTTP {st}, approved_budgets={approved_budgets}, "
                f"activity_count={len(activities or [])}, leaked_ids={leaked_budget_titles}"
            ),
        )

        # 3d. GET /api/governance/notices -> read_rate_pct is None and unread_count is None
        st, _, data = self._request("GET", "/api/governance/notices", token=token)
        notices = data.get("notices") if isinstance(data, dict) else None
        leaked_notices = [
            n.get("notice_id")
            for n in (notices or [])
            if n.get("read_rate_pct") is not None or n.get("unread_count") is not None
        ]
        ok_notices = (
            st == 200
            and isinstance(notices, list)
            and len(notices) > 0
            and len(leaked_notices) == 0
        )
        self._record(
            group,
            "GET /api/governance/notices hides read stats",
            ok_notices,
            f"HTTP {st}, notice_count={len(notices or [])}, leaked_ids={leaked_notices}",
        )

        # 3e. GET /api/chronicle/overview -> 0 FINANCE events, fund_current_balance is None
        st, _, data = self._request("GET", "/api/chronicle/overview", token=token)
        timeline = data.get("timeline_events") if isinstance(data, dict) else []
        finance_events = [ev for ev in (timeline or []) if ev.get("track") == "FINANCE"]
        kpis = data.get("milestone_kpis") if isinstance(data, dict) else {}
        fund_bal = kpis.get("fund_current_balance") if isinstance(kpis, dict) else "MISSING"
        ok_chronicle = (
            st == 200
            and isinstance(timeline, list)
            and len(finance_events) == 0
            and fund_bal is None
        )
        self._record(
            group,
            "GET /api/chronicle/overview hides FINANCE & balance",
            ok_chronicle,
            (
                f"HTTP {st}, timeline_len={len(timeline or [])}, "
                f"finance_events={len(finance_events)}, fund_current_balance={fund_bal}"
            ),
        )

        # 3f. GET /api/chronicle/students/1 (许明川 student_id=7 viewing 顾景行 student_id=1) -> 403
        st, raw_text, _ = self._request("GET", "/api/chronicle/students/1", token=token)
        self._record(
            group,
            "GET /api/chronicle/students/1 (classmate dossier) -> 403",
            st == 403,
            f"HTTP {st}" + ("" if st == 403 else f" | body={raw_text[:180]}"),
        )

        # 3g. GET /api/kernel/search?q=预算 -> 0 budget results leaked to STUDENT
        q_encoded = urllib.parse.quote("预算")
        st, _, data = self._request("GET", f"/api/kernel/search?q={q_encoded}", token=token)
        groups = data.get("groups") if isinstance(data, dict) else []
        leaked_budgets: List[Dict[str, Any]] = []
        for g in groups or []:
            for item in g.get("items") or []:
                item_id = str(item.get("id") or "")
                title = str(item.get("title") or "")
                if item_id.startswith("budget-") or "[预算]" in title:
                    leaked_budgets.append({"id": item_id, "title": title})
        ok_search = st == 200 and isinstance(groups, list) and len(leaked_budgets) == 0
        self._record(
            group,
            "GET /api/kernel/search?q=预算 hides budgets",
            ok_search,
            (
                f"HTTP {st}, total_hits={data.get('total_hits') if isinstance(data, dict) else 'N/A'}, "
                f"leaked_budget_items={leaked_budgets}"
            ),
        )

    # ------------------------------------------------------------------
    # 4. COMMITTEE Boundaries & Cross-Grade 403 Isolation
    # ------------------------------------------------------------------
    def verify_committee_boundaries(self) -> None:
        group = "4. COMMITTEE Boundaries"
        token = self.tokens.get("committee_c1")
        if not token:
            self._record(group, "Prerequisite token", False, "Missing committee_c1 token")
            return

        # 4a. GET /api/dashboard/overview as 顾景行 -> leave_count is None & poll_votes_cast is None
        st, _, data = self._request("GET", "/api/dashboard/overview", token=token)
        matrix = data.get("cohort_engagement_matrix") if isinstance(data, dict) else None
        leaked_rows = [
            row.get("student_id")
            for row in (matrix or [])
            if row.get("leave_count") is not None or row.get("poll_votes_cast") is not None
        ]
        ok_dash = (
            st == 200
            and isinstance(matrix, list)
            and len(matrix) > 0
            and len(leaked_rows) == 0
        )
        self._record(
            group,
            "GET /api/dashboard/overview masks leave_count & poll_votes_cast",
            ok_dash,
            f"HTTP {st}, matrix_rows={len(matrix or [])}, leaked_student_ids={leaked_rows}",
        )

        # 4b. GET /api/chronicle/students/61 (C1 monitor -> C2 student 林书瑶) -> HTTP 403
        st, raw_text, _ = self._request("GET", "/api/chronicle/students/61", token=token)
        self._record(
            group,
            "GET /api/chronicle/students/61 (cross-grade C1->C2) -> 403",
            st == 403,
            f"HTTP {st}" + ("" if st == 403 else f" | body={raw_text[:180]}"),
        )

        # 4c. GET /api/finance/batches/2/payments (C1 monitor -> C2 fee roster) -> HTTP 403
        st, raw_text, _ = self._request("GET", "/api/finance/batches/2/payments", token=token)
        self._record(
            group,
            "GET /api/finance/batches/2/payments (cross-grade C1->C2) -> 403",
            st == 403,
            f"HTTP {st}" + ("" if st == 403 else f" | body={raw_text[:180]}"),
        )

    # ------------------------------------------------------------------
    # 5. TEACHER Multi-Grade Switching & Zero-GPA Payload Audit
    # ------------------------------------------------------------------
    def verify_teacher_multigrade_and_zero_gpa(self) -> None:
        group = "5. TEACHER Multi-Grade & Zero-GPA"
        token = self.tokens.get("teacher_counselor")
        if not token:
            self._record(group, "Prerequisite token", False, "Missing teacher_counselor token")
            return

        expected_grades = [
            (1, 60),
            (2, 62),
            (3, 49),
        ]

        # 5a. GET /api/dashboard/overview across X-Class-Id: 1, 2, 3 (cross-check against finance overview)
        for cid, exp_students in expected_grades:
            st, _, data = self._request(
                "GET",
                "/api/dashboard/overview",
                token=token,
                headers={"X-Class-Id": str(cid)},
            )
            st_fin, _, fin_data = self._request(
                "GET",
                "/api/finance/overview",
                token=token,
                headers={"X-Class-Id": str(cid)},
            )
            class_info = data.get("class_info") if isinstance(data, dict) else {}
            fund_acc = data.get("fund_account") if isinstance(data, dict) else {}
            fin_acc = fin_data.get("account") if isinstance(fin_data, dict) else {}
            act_students = class_info.get("student_count") if isinstance(class_info, dict) else None
            act_balance_raw = fund_acc.get("current_balance") if isinstance(fund_acc, dict) else None
            exp_balance_raw = fin_acc.get("current_balance") if isinstance(fin_acc, dict) else None
            act_balance = float(act_balance_raw) if act_balance_raw is not None else None
            exp_balance = float(exp_balance_raw) if exp_balance_raw is not None else None
            ok = (
                st == 200
                and st_fin == 200
                and act_students == exp_students
                and act_balance is not None
                and exp_balance is not None
                and act_balance > 0
                and abs(act_balance - exp_balance) < 1e-6
            )
            self._record(
                group,
                f"GET /api/dashboard/overview (X-Class-Id={cid})",
                ok,
                f"HTTP {st}, student_count={act_students} (exp {exp_students}), balance={act_balance} (finance={exp_balance})",
            )

        # 5b. GET /api/activities/summaries/list across X-Class-Id: 1, 2, 3 (>= 5 per grade)
        for cid, _ in expected_grades:
            st, _, data = self._request(
                "GET",
                "/api/activities/summaries/list",
                token=token,
                headers={"X-Class-Id": str(cid)},
            )
            summaries = data.get("summaries") if isinstance(data, dict) else None
            ret_cid = data.get("class_id") if isinstance(data, dict) else None
            ok_sum = (
                st == 200
                and ret_cid == cid
                and isinstance(summaries, list)
                and len(summaries) >= 5
            )
            self._record(
                group,
                f"GET /api/activities/summaries/list (X-Class-Id={cid})",
                ok_sum,
                f"HTTP {st}, class_id={ret_cid}, summaries_count={len(summaries or [])} (>= 5)",
            )

        # 5c. GET /api/governance/polls -> 0 occurrences of "gpa_score" and includes "milestone_count"
        for cid, _ in expected_grades:
            st, raw_text, data = self._request(
                "GET",
                "/api/governance/polls",
                token=token,
                headers={"X-Class-Id": str(cid)},
            )
            serialized = json.dumps(data, ensure_ascii=False) if data is not None else raw_text
            gpa_count = serialized.count("gpa_score")
            has_milestone = "milestone_count" in serialized
            ok_polls = st == 200 and gpa_count == 0 and has_milestone
            self._record(
                group,
                f"GET /api/governance/polls Zero-GPA audit (X-Class-Id={cid})",
                ok_polls,
                f"HTTP {st}, gpa_score_occurrences={gpa_count}, has_milestone_count={has_milestone}",
            )

    # ------------------------------------------------------------------
    # 6. Academic Advisor Cross-Grade Mentee View & Student 403s
    # ------------------------------------------------------------------
    def verify_advisor_and_student_403s(self) -> None:
        group = "6. Advisor Cross-Grade & Student 403s"

        # 6a. Login as Academic Advisor T2024007 (程砚秋)
        st, raw_text, data = self._request(
            "POST",
            "/api/auth/login",
            body={"account": "T2024007", "password": "123456"},
        )
        token = (data.get("token") or data.get("access_token") or "") if isinstance(data, dict) else ""
        user = (data.get("user") or {}) if isinstance(data, dict) else {}
        ok_login = (
            st == 200
            and bool(token)
            and user.get("real_name") == "程砚秋"
            and user.get("role") == "TEACHER"
        )
        if token:
            self.tokens["teacher_advisor"] = token
            self.users["teacher_advisor"] = user
        self._record(
            group,
            "Login T2024007 (程砚秋)",
            ok_login,
            f"HTTP {st}, name={user.get('real_name')}, role={user.get('role')}, token_len={len(token)}",
        )

        # 6b. GET /api/dashboard/mentees -> 200, total_mentees == 5, len(grade_breakdown) == 3 (2024/2025/2026)
        if token:
            st, _, mdata = self._request("GET", "/api/dashboard/mentees", token=token)
            total_mentees = mdata.get("total_mentees") if isinstance(mdata, dict) else None
            mentees_list = mdata.get("mentees") if isinstance(mdata, dict) else None
            breakdown = mdata.get("grade_breakdown") if isinstance(mdata, dict) else None
            grades_set = {
                int(g["grade_year"])
                for g in (breakdown or [])
                if isinstance(g, dict) and g.get("grade_year") is not None
            }
            ok_mentees = (
                st == 200
                and total_mentees == 5
                and isinstance(mentees_list, list)
                and len(mentees_list) == 5
                and isinstance(breakdown, list)
                and len(breakdown) == 3
                and grades_set == {2024, 2025, 2026}
            )
            self._record(
                group,
                "GET /api/dashboard/mentees (T2024007 cross-grade)",
                ok_mentees,
                f"HTTP {st}, total_mentees={total_mentees}, grades={sorted(grades_set)}",
            )
        else:
            self._record(
                group,
                "GET /api/dashboard/mentees (T2024007 cross-grade)",
                False,
                f"Missing teacher_advisor token | login_body={raw_text[:180]}",
            )

        # 6c. STUDENT (2024150065) calling privileged v9 endpoints -> 403
        stu_token = self.tokens.get("student_c1")
        if not stu_token:
            self._record(group, "STUDENT 403 prerequisite token", False, "Missing student_c1 token")
            return

        for path in (
            "/api/dashboard/mentees",
            "/api/dashboard/grades-summary",
            "/api/governance/followup-digest",
        ):
            st, rtext, _ = self._request("GET", path, token=stu_token)
            self._record(
                group,
                f"GET {path} (STUDENT) -> 403",
                st == 403,
                f"HTTP {st}" + ("" if st == 403 else f" | body={rtext[:180]}"),
            )

    # ------------------------------------------------------------------
    # 7. Student Workbench Enrichment & Counselor/Committee Digests
    # ------------------------------------------------------------------
    def verify_enrichment_and_digests(self) -> None:
        group = "7. Enrichment & Digests"
        stu_token = self.tokens.get("student_c1")
        counselor_token = self.tokens.get("teacher_counselor")
        committee_token = self.tokens.get("committee_c1")

        # 7a & 7b. STUDENT (2024150065) /api/dashboard/overview mentor & attendance + zero finance leak
        if not stu_token:
            self._record(group, "STUDENT overview prerequisite", False, "Missing student_c1 token")
        else:
            st, _, data = self._request("GET", "/api/dashboard/overview", token=stu_token)
            my_mentor = data.get("my_mentor") if isinstance(data, dict) else None
            stu_prof = data.get("student_profile") if isinstance(data, dict) else None
            my_sum = data.get("my_summary") if isinstance(data, dict) else None
            att_rate = None
            if isinstance(stu_prof, dict) and stu_prof.get("personal_attendance_rate") is not None:
                att_rate = float(stu_prof["personal_attendance_rate"])
            elif isinstance(my_sum, dict) and my_sum.get("personal_attendance_rate") is not None:
                att_rate = float(my_sum["personal_attendance_rate"])

            mentor_name = my_mentor.get("mentor_name") if isinstance(my_mentor, dict) else None
            mentor_office = my_mentor.get("mentor_office") if isinstance(my_mentor, dict) else None
            ok_enrich = (
                st == 200
                and mentor_name == "程砚秋"
                and bool(str(mentor_office or "").strip())
                and att_rate is not None
                and 0.0 <= att_rate <= 100.0
            )
            self._record(
                group,
                "GET /api/dashboard/overview (STUDENT mentor & attendance)",
                ok_enrich,
                f"HTTP {st}, mentor_name={mentor_name}, mentor_office={mentor_office}, personal_attendance_rate={att_rate}",
            )

            ok_no_fin = (
                st == 200
                and isinstance(data, dict)
                and data.get("fund_account") is None
                and data.get("budget_execution") == []
                and data.get("recent_transactions") == []
                and data.get("finance_view_scope") == "STUDENT_APPLY"
            )
            self._record(
                group,
                "GET /api/dashboard/overview (STUDENT zero finance leak)",
                ok_no_fin,
                (
                    f"HTTP {st}, fund_account={data.get('fund_account') if isinstance(data, dict) else 'N/A'}, "
                    f"budget_len={len(data.get('budget_execution') or []) if isinstance(data, dict) else 'N/A'}, "
                    f"tx_len={len(data.get('recent_transactions') or []) if isinstance(data, dict) else 'N/A'}, "
                    f"scope={data.get('finance_view_scope') if isinstance(data, dict) else 'N/A'}"
                ),
            )

        # 7c. Counselor T2024001 -> GET /api/dashboard/grades-summary (3 grades: 2024/2025/2026)
        if not counselor_token:
            self._record(group, "Counselor grades-summary prerequisite", False, "Missing teacher_counselor token")
        else:
            st, _, gdata = self._request("GET", "/api/dashboard/grades-summary", token=counselor_token)
            grades = gdata.get("grades") if isinstance(gdata, dict) else None
            grade_years = {
                int(g["grade_year"])
                for g in (grades or [])
                if isinstance(g, dict) and g.get("grade_year") is not None
            }
            counselor_no = (self.users.get("teacher_counselor") or {}).get("teacher_no")
            ok_grades = (
                st == 200
                and isinstance(grades, list)
                and len(grades) == 3
                and grade_years == {2024, 2025, 2026}
            )
            self._record(
                group,
                "GET /api/dashboard/grades-summary (T2024001 3 grades)",
                ok_grades,
                f"HTTP {st}, teacher_no={counselor_no}, grades={sorted(grade_years)}",
            )

        # 7d. Committee 2024401016 -> GET /api/governance/followup-digest
        if not committee_token:
            self._record(group, "Committee followup-digest prerequisite", False, "Missing committee_c1 token")
        else:
            st, _, fdata = self._request("GET", "/api/governance/followup-digest", token=committee_token)
            unpaid_fees = fdata.get("unpaid_fees") if isinstance(fdata, dict) else None
            unread_notices = fdata.get("unread_notices") if isinstance(fdata, dict) else None
            ok_digest = (
                st == 200
                and isinstance(fdata, dict)
                and fdata.get("class_id") == 1
                and isinstance(unpaid_fees, list)
                and isinstance(unread_notices, list)
            )
            self._record(
                group,
                "GET /api/governance/followup-digest (2024401016)",
                ok_digest,
                (
                    f"HTTP {st}, class_id={fdata.get('class_id') if isinstance(fdata, dict) else 'N/A'}, "
                    f"unpaid_fees={len(unpaid_fees or [])}, unread_notices={len(unread_notices or [])}"
                ),
            )

    # ------------------------------------------------------------------
    # 8. v9 Closed Cross-Class Security Gaps
    # ------------------------------------------------------------------
    def verify_v9_cross_class_gaps(self) -> None:
        group = "8. v9 Cross-Class Security Gaps"
        stu_c1 = self.tokens.get("student_c1")
        com_c1 = self.tokens.get("committee_c1")
        com_c2 = self.tokens.get("committee_c2")
        counselor = self.tokens.get("teacher_counselor")

        # 8a. 2024级 Committee & Student cannot read 2025级 announcement detail -> 403
        c2_ann_id: Optional[int] = None
        if com_c2:
            st, _, adata = self._request("GET", "/api/governance/announcements", token=com_c2)
            anns = adata.get("announcements") if isinstance(adata, dict) else None
            if st == 200 and isinstance(anns, list) and anns:
                c2_ann_id = int(anns[0]["announcement_id"])

        if c2_ann_id is None or not com_c1 or not stu_c1:
            self._record(
                group,
                "Cross-class announcement detail prerequisite",
                False,
                f"c2_ann_id={c2_ann_id}, com_c1={bool(com_c1)}, stu_c1={bool(stu_c1)}",
            )
        else:
            for actor_label, tok in (("COMMITTEE C1", com_c1), ("STUDENT C1", stu_c1)):
                st, rtext, _ = self._request(
                    "GET",
                    f"/api/governance/announcements/{c2_ann_id}",
                    token=tok,
                )
                self._record(
                    group,
                    f"GET /api/governance/announcements/{c2_ann_id} ({actor_label} -> C2) -> 403",
                    st == 403,
                    f"HTTP {st}" + ("" if st == 403 else f" | body={rtext[:180]}"),
                )

        # 8b. Counselor locked on X-Class-Id: 1 reviewing 2025级 budget/claim/leave/candidate -> 403
        if not counselor:
            self._record(group, "Counselor cross-class review prerequisite", False, "Missing teacher_counselor token")
            return

        c2_headers = {"X-Class-Id": "2"}
        c1_headers = {"X-Class-Id": "1"}

        _, _, fin_c2 = self._request("GET", "/api/finance/overview", token=counselor, headers=c2_headers)
        c2_budgets = (fin_c2.get("budgets") or []) if isinstance(fin_c2, dict) else []
        c2_claims = (fin_c2.get("claims") or []) if isinstance(fin_c2, dict) else []
        c2_budget_id = int(c2_budgets[0]["budget_id"]) if c2_budgets else None
        c2_claim_id = int(c2_claims[0]["claim_id"]) if c2_claims else None

        _, _, leaves_c2 = self._request("GET", "/api/governance/leaves", token=counselor, headers=c2_headers)
        c2_leaves = (leaves_c2.get("leaves") or []) if isinstance(leaves_c2, dict) else []
        c2_leave_id = int(c2_leaves[0]["leave_id"]) if c2_leaves else None

        _, _, polls_c2 = self._request("GET", "/api/governance/polls", token=counselor, headers=c2_headers)
        c2_candidate_id: Optional[int] = None
        for poll in (polls_c2.get("polls") or []) if isinstance(polls_c2, dict) else []:
            cands = poll.get("candidates") or []
            if cands:
                c2_candidate_id = int(cands[0]["candidate_id"])
                break

        review_targets: List[Tuple[str, Optional[int], str, Dict[str, Any]]] = [
            ("budget", c2_budget_id, "/api/finance/budgets/{id}/review", {"decision": "APPROVED"}),
            ("claim", c2_claim_id, "/api/finance/claims/{id}/audit", {"decision": "APPROVED"}),
            ("leave", c2_leave_id, "/api/governance/leaves/{id}/review", {"decision": "APPROVED"}),
            ("candidate", c2_candidate_id, "/api/governance/candidates/{id}/review", {"qualify_status": "QUALIFIED"}),
        ]

        for label, target_id, path_tpl, payload in review_targets:
            if target_id is None:
                self._record(
                    group,
                    f"POST {path_tpl} (X-Class-Id=1 -> C2 {label}) -> 403",
                    False,
                    f"No C2 {label} fixture found via X-Class-Id=2",
                )
                continue
            path = path_tpl.format(id=target_id)
            st, rtext, _ = self._request(
                "POST",
                path,
                token=counselor,
                headers=c1_headers,
                body=payload,
            )
            self._record(
                group,
                f"POST {path} (X-Class-Id=1 -> C2 {label}) -> 403",
                st == 403,
                f"HTTP {st}" + ("" if st == 403 else f" | body={rtext[:180]}"),
            )

    # ------------------------------------------------------------------
    # 9. v12 RBAC Boundaries (Inbox / Mentoring / Live-Board / Withdrawals)
    # ------------------------------------------------------------------
    def verify_v12_rbac_boundaries(self) -> None:
        group = "9. v12 RBAC Boundaries"
        stu_tok = self.tokens.get("student_c1")
        com_tok = self.tokens.get("committee_c1")
        coun_tok = self.tokens.get("teacher_counselor")
        adv_tok = self.tokens.get("teacher_advisor")

        # 9a. GET /api/auth/inbox unauthenticated -> 401
        st_unauth, raw_unauth, _ = self._request("GET", "/api/auth/inbox")
        self._record(
            group,
            "GET /api/auth/inbox (no token) -> 401",
            st_unauth == 401,
            f"HTTP {st_unauth}" + ("" if st_unauth == 401 else f" | body={raw_unauth[:160]}"),
        )

        # 9b. GET /api/auth/inbox across all 4 roles
        if not (stu_tok and com_tok and coun_tok and adv_tok):
            self._record(
                group,
                "GET /api/auth/inbox 4-role prerequisite tokens",
                False,
                f"stu={bool(stu_tok)}, com={bool(com_tok)}, coun={bool(coun_tok)}, adv={bool(adv_tok)}",
            )
        else:
            # Student (许明川)
            st_s, raw_s, d_s = self._request("GET", "/api/auth/inbox", token=stu_tok)
            items_s = d_s.get("items") if isinstance(d_s, dict) else None
            ok_s = (
                st_s == 200
                and isinstance(d_s, dict)
                and d_s.get("role") == "STUDENT"
                and isinstance(items_s, list)
            )
            self._record(
                group,
                "GET /api/auth/inbox (STUDENT 许明川) -> 200",
                ok_s,
                f"HTTP {st_s}, total={d_s.get('total_count') if isinstance(d_s, dict) else 'N/A'}"
                + ("" if ok_s else f" | body={raw_s[:160]}"),
            )

            # Committee (顾景行): 200 and strictly ZERO other students' leaves or mentor consultations
            st_c, raw_c, d_c = self._request("GET", "/api/auth/inbox", token=com_tok)
            items_c = d_c.get("items") if isinstance(d_c, dict) else None
            forbidden_com_cats = {
                "PENDING_LEAVE_REVIEW",
                "OVERDUE_LEAVE_ALERT",
                "MENTEE_PENDING_LEAVE",
                "MENTEE_OVERDUE_LEAVE",
                "MENTOR_CONSULT_REQUESTED",
                "MENTOR_CONSULT_UPCOMING",
                "PENDING_CLAIM_AUDIT",
                "PENDING_BUDGET_REVIEW",
                "PENDING_AWARD_CANDIDATE",
            }
            leaked_com_items = [
                {"id": it.get("id"), "category": it.get("category")}
                for it in (items_c or [])
                if isinstance(it, dict)
                and (
                    str(it.get("category") or "") in forbidden_com_cats
                    or str(it.get("id") or "").startswith(("teacher-", "advisor-"))
                )
            ]
            ok_c = (
                st_c == 200
                and isinstance(d_c, dict)
                and d_c.get("role") == "COMMITTEE"
                and isinstance(items_c, list)
                and len(leaked_com_items) == 0
            )
            self._record(
                group,
                "GET /api/auth/inbox (COMMITTEE 顾景行) -> 200 & zero others' leaves/consultations",
                ok_c,
                f"HTTP {st_c}, total={d_c.get('total_count') if isinstance(d_c, dict) else 'N/A'}, "
                f"leaked={leaked_com_items}"
                + ("" if ok_c else f" | body={raw_c[:160]}"),
            )

            # Counselor (陆承安)
            st_t, raw_t, d_t = self._request("GET", "/api/auth/inbox", token=coun_tok)
            items_t = d_t.get("items") if isinstance(d_t, dict) else None
            ok_t = (
                st_t == 200
                and isinstance(d_t, dict)
                and d_t.get("role") == "TEACHER"
                and d_t.get("teacher_role_type") == "COUNSELOR"
                and isinstance(items_t, list)
                and len(items_t) > 0
            )
            self._record(
                group,
                "GET /api/auth/inbox (COUNSELOR 陆承安) -> 200",
                ok_t,
                f"HTTP {st_t}, total={d_t.get('total_count') if isinstance(d_t, dict) else 'N/A'}, "
                f"urgent={d_t.get('urgent_count') if isinstance(d_t, dict) else 'N/A'}"
                + ("" if ok_t else f" | body={raw_t[:160]}"),
            )

            # Academic Advisor (程砚秋): 200, cross-grade mentee aggregation only
            st_a, raw_a, d_a = self._request("GET", "/api/auth/inbox", token=adv_tok)
            items_a = d_a.get("items") if isinstance(d_a, dict) else None
            allowed_adv_cats = {
                "MENTOR_CONSULT_REQUESTED",
                "MENTOR_CONSULT_UPCOMING",
                "MENTEE_PENDING_LEAVE",
                "MENTEE_OVERDUE_LEAVE",
            }
            unexpected_adv_items = [
                it.get("category")
                for it in (items_a or [])
                if isinstance(it, dict) and str(it.get("category") or "") not in allowed_adv_cats
            ]
            adv_titles_blob = " ".join(str(it.get("title") or "") for it in (items_a or []) if isinstance(it, dict))
            adv_grades_hit = sorted(g for g in ("2024级", "2025级", "2026级") if g in adv_titles_blob)
            ok_a = (
                st_a == 200
                and isinstance(d_a, dict)
                and d_a.get("role") == "TEACHER"
                and d_a.get("teacher_role_type") == "ACADEMIC_ADVISOR"
                and isinstance(items_a, list)
                and len(items_a) > 0
                and len(unexpected_adv_items) == 0
                and len(adv_grades_hit) >= 2
            )
            self._record(
                group,
                "GET /api/auth/inbox (ADVISOR 程砚秋) -> 200 & cross-grade mentee-only aggregation",
                ok_a,
                f"HTTP {st_a}, total={d_a.get('total_count') if isinstance(d_a, dict) else 'N/A'}, "
                f"grades_hit={adv_grades_hit}, unexpected_cats={unexpected_adv_items}"
                + ("" if ok_a else f" | body={raw_a[:160]}"),
            )

        # 9c. GET /api/mentoring/consultations isolation & cross-grade mentor visibility
        if com_tok:
            com_sid = int((self.users.get("committee_c1") or {}).get("student_id") or 1)
            st_mc, raw_mc, d_mc = self._request(
                "GET",
                "/api/mentoring/consultations?student_id=7",
                token=com_tok,
            )
            rows_mc = d_mc.get("consultations") if isinstance(d_mc, dict) else None
            returned_sids = sorted({int(r["student_id"]) for r in (rows_mc or []) if isinstance(r, dict)})
            ok_mc = (
                st_mc == 200
                and isinstance(rows_mc, list)
                and all(sid == com_sid for sid in returned_sids)
                and 7 not in returned_sids
            )
            self._record(
                group,
                "GET /api/mentoring/consultations?student_id=7 (COMMITTEE 顾景行) -> self-only",
                ok_mc,
                f"HTTP {st_mc}, count={len(rows_mc or [])}, returned_student_ids={returned_sids} (expected only {com_sid})"
                + ("" if ok_mc else f" | body={raw_mc[:160]}"),
            )

        if adv_tok:
            adv_tid = int((self.users.get("teacher_advisor") or {}).get("teacher_id") or 8)
            st_ma, raw_ma, d_ma = self._request(
                "GET",
                "/api/mentoring/consultations",
                token=adv_tok,
            )
            rows_ma = d_ma.get("consultations") if isinstance(d_ma, dict) else None
            mentees_ma = d_ma.get("mentees") if isinstance(d_ma, dict) else None
            c_grades = sorted({int(r["grade_year"]) for r in (rows_ma or []) if isinstance(r, dict) and r.get("grade_year")})
            m_grades = sorted({int(m["grade_year"]) for m in (mentees_ma or []) if isinstance(m, dict) and m.get("grade_year")})
            foreign_mentor_rows = [
                r.get("consultation_id")
                for r in (rows_ma or [])
                if isinstance(r, dict) and int(r.get("mentor_teacher_id") or -1) != adv_tid
            ]
            ok_ma = (
                st_ma == 200
                and isinstance(rows_ma, list)
                and len(rows_ma) > 0
                and len(foreign_mentor_rows) == 0
                and set(m_grades) == {2024, 2025, 2026}
                and set(c_grades) == {2024, 2025, 2026}
            )
            self._record(
                group,
                "GET /api/mentoring/consultations (ADVISOR 程砚秋) -> 200 & 3-grade mentees",
                ok_ma,
                f"HTTP {st_ma}, consultations={len(rows_ma or [])}, consult_grades={c_grades}, "
                f"mentee_grades={m_grades}, foreign_ids={foreign_mentor_rows}"
                + ("" if ok_ma else f" | body={raw_ma[:160]}"),
            )

        # 9d. GET /api/mentoring/coverage-summary -> STUDENT 403 / COMMITTEE 403 / ADVISOR 403 / COUNSELOR 200 (0 mentor_minutes leak)
        for label, tok in (
            ("STUDENT", stu_tok),
            ("COMMITTEE", com_tok),
            ("ADVISOR", adv_tok),
        ):
            if not tok:
                self._record(group, f"GET /api/mentoring/coverage-summary ({label}) -> 403", False, f"Missing {label} token")
                continue
            st_cov, raw_cov, _ = self._request("GET", "/api/mentoring/coverage-summary", token=tok)
            self._record(
                group,
                f"GET /api/mentoring/coverage-summary ({label}) -> 403",
                st_cov == 403,
                f"HTTP {st_cov}" + ("" if st_cov == 403 else f" | body={raw_cov[:160]}"),
            )

        if coun_tok:
            st_cc, raw_cc, d_cc = self._request("GET", "/api/mentoring/coverage-summary", token=coun_tok)
            serialized_cc = json.dumps(d_cc, ensure_ascii=False) if d_cc is not None else raw_cc
            leaked_minutes = "mentor_minutes" in serialized_cc or "student_agenda" in serialized_cc
            ok_cc = (
                st_cc == 200
                and isinstance(d_cc, dict)
                and d_cc.get("total_students") == 60
                and isinstance(d_cc.get("coverage_rate"), (int, float))
                and not leaked_minutes
            )
            self._record(
                group,
                "GET /api/mentoring/coverage-summary (COUNSELOR 陆承安) -> 200 & zero mentor_minutes leak",
                ok_cc,
                f"HTTP {st_cc}, total_students={d_cc.get('total_students') if isinstance(d_cc, dict) else 'N/A'}, "
                f"coverage_rate={d_cc.get('coverage_rate') if isinstance(d_cc, dict) else 'N/A'}, "
                f"leaked_private_fields={leaked_minutes}"
                + ("" if ok_cc else f" | body={raw_cc[:160]}"),
            )

        # 9e. GET /api/activities/sessions/1/live-board & PATCH /api/activities/sessions/1/records/7 -> STUDENT 403
        if stu_tok:
            st_lb, raw_lb, _ = self._request("GET", "/api/activities/sessions/1/live-board", token=stu_tok)
            self._record(
                group,
                "GET /api/activities/sessions/1/live-board (STUDENT) -> 403",
                st_lb == 403,
                f"HTTP {st_lb}" + ("" if st_lb == 403 else f" | body={raw_lb[:160]}"),
            )

            st_pr, raw_pr, _ = self._request(
                "PATCH",
                "/api/activities/sessions/1/records/7",
                token=stu_tok,
                body={"attendance_status": "PRESENT", "remark": "普通学生越权补录测试"},
            )
            self._record(
                group,
                "PATCH /api/activities/sessions/1/records/7 (STUDENT) -> 403",
                st_pr == 403,
                f"HTTP {st_pr}" + ("" if st_pr == 403 else f" | body={raw_pr[:160]}"),
            )

        # 9f. DELETE /api/governance/leaves/6 (other's pending leave) & DELETE /api/finance/claims/{other_pending} -> 403
        other_claim_id = 9
        if coun_tok:
            _, _, fin_c1 = self._request(
                "GET",
                "/api/finance/overview",
                token=coun_tok,
                headers={"X-Class-Id": "1"},
            )
            for cl in (fin_c1.get("claims") or []) if isinstance(fin_c1, dict) else []:
                if (
                    isinstance(cl, dict)
                    and cl.get("audit_status") == "PENDING"
                    and int(cl.get("applicant_id") or 0) not in (1, 7)
                ):
                    other_claim_id = int(cl["claim_id"])
                    break

        for actor_label, tok in (("STUDENT 许明川", stu_tok), ("COMMITTEE 顾景行", com_tok)):
            if not tok:
                continue
            st_dl, raw_dl, _ = self._request("DELETE", "/api/governance/leaves/6", token=tok)
            self._record(
                group,
                f"DELETE /api/governance/leaves/6 ({actor_label} -> other's pending leave) -> 403",
                st_dl == 403,
                f"HTTP {st_dl}" + ("" if st_dl == 403 else f" | body={raw_dl[:160]}"),
            )

            st_dc, raw_dc, _ = self._request("DELETE", f"/api/finance/claims/{other_claim_id}", token=tok)
            self._record(
                group,
                f"DELETE /api/finance/claims/{other_claim_id} ({actor_label} -> other's pending claim) -> 403",
                st_dc == 403,
                f"HTTP {st_dc}" + ("" if st_dc == 403 else f" | body={raw_dc[:160]}"),
            )

    # ------------------------------------------------------------------
    # 10. Login Brute-Force Rate Limit Verification (429 Retry-After)
    # ------------------------------------------------------------------
    def verify_login_rate_limit(self) -> None:
        group = "10. Login Brute-Force Rate Limit"
        synthetic_account = "2099887766"
        bad_payload = {"account": synthetic_account, "password": "wrong-password-probe"}

        statuses_1_to_8: List[int] = []
        leaked_123456 = False
        for _ in range(8):
            st, _, raw_text, data = self._request_full(
                "POST",
                "/api/auth/login",
                body=bad_payload,
            )
            statuses_1_to_8.append(st)
            detail_str = str(data.get("detail") if isinstance(data, dict) else raw_text)
            if "123456" in raw_text or "123456" in detail_str:
                leaked_123456 = True

        ok_first_8 = all(s == 401 for s in statuses_1_to_8) and not leaked_123456
        self._record(
            group,
            f"8 bad logins on synthetic {synthetic_account} -> 401 & no '123456' leak",
            ok_first_8,
            f"statuses={statuses_1_to_8}, leaked_123456={leaked_123456}",
        )

        st9, hdrs9, raw9, _ = self._request_full(
            "POST",
            "/api/auth/login",
            body=bad_payload,
        )
        retry_after = hdrs9.get("retry-after")
        retry_after_int: Optional[int] = None
        if retry_after is not None:
            try:
                retry_after_int = int(str(retry_after).strip())
            except ValueError:
                retry_after_int = None

        ok_9th = st9 == 429 and retry_after_int is not None and retry_after_int >= 1
        self._record(
            group,
            f"9th login on synthetic {synthetic_account} -> 429 with Retry-After",
            ok_9th,
            f"HTTP {st9}, Retry-After={retry_after!r}" + ("" if ok_9th else f" | body={raw9[:180]}"),
        )

    def run_all(self) -> int:
        print(f"=== RBAC Penetration Suite against {self.base_url} (Read-Only + 401/403 Probes) ===")
        self.verify_unauthenticated_401()
        self.verify_real_logins()
        self.verify_student_privacy()
        self.verify_committee_boundaries()
        self.verify_teacher_multigrade_and_zero_gpa()
        self.verify_advisor_and_student_403s()
        self.verify_enrichment_and_digests()
        self.verify_v9_cross_class_gaps()
        self.verify_v12_rbac_boundaries()
        self.verify_login_rate_limit()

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
        print("ALL RBAC & PRIVACY BOUNDARIES VERIFIED (100% PASS).")
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read-only 3-role x 3-grade RBAC penetration test suite."
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"Target FastAPI server URL (default: {DEFAULT_BASE_URL})",
    )
    args = parser.parse_args()
    runner = RbacPenetrationRunner(base_url=args.base_url)
    return runner.run_all()


if __name__ == "__main__":
    sys.exit(main())
