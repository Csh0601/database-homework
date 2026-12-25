#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/verify_concurrency_acid.py
16-Thread ACID Concurrency, Row-Locking & Deadlock-Freedom Stress Test Suite.

Tests:
  A. 16-Thread Last-Seat Activity Rush (`sp_register_activity_safe`):
     1 success, 15 MySQL 1644 rejections, 0 deadlocks (1213), current_participants == 1.
  B. 6-Thread Concurrent Multi-Candidate Over-Voting (`trg_before_award_vote_insert`):
     2 successes, 4 MySQL 1644 rejections, 0 deadlocks (1213), COUNT(*) == 2.
  C. 8-Thread Concurrent Double-Approval Torture (`POST /api/finance/claims/1/audit`):
     8/8 blocked with HTTP 409/400, 0 HTTP 200/500, sys_audit_change_log unchanged.
  D. 12-Thread Register + Cancel Deadlock Torture Test (lock ordering):
     0 MySQL 1213 deadlocks, current_participants == COUNT(REGISTERED) == 6.
  E. 6-Thread Concurrent Waitlist Join + Cancel-Triggered Atomic Promotion (`sp_promote_waitlist_safe`):
     0 MySQL 1213 deadlocks, promotes exact #1 FIFO waiting student, maintains 2/2 FULL.
  F. Post-Test Zero-Pollution Gate:
     exact pre/post conservation across all 26 tables, CDC chain length, and 3 fund balances.

Usage:
    python scripts/verify_concurrency_acid.py [--base-url http://127.0.0.1:8000]
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

import pymysql
from pymysql.cursors import DictCursor

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


DEFAULT_BASE_URL = "http://127.0.0.1:8000"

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


def get_db_config() -> Dict[str, Any]:
    env = os.environ
    return {
        "host": env.get("DB_HOST") or env.get("MYSQL_HOST") or "127.0.0.1",
        "port": int(env.get("DB_PORT") or env.get("MYSQL_PORT") or 3306),
        "user": env.get("DB_USER") or env.get("MYSQL_USER") or "root",
        "password": env["DB_PASSWORD"] if "DB_PASSWORD" in env else env.get("MYSQL_PASSWORD", env.get("DB_PASS", "")),
        "database": env.get("DB_NAME") or env.get("MYSQL_DATABASE") or env.get("DB_DATABASE") or "class_affairs_db",
        "charset": env.get("DB_CHARSET", "utf8mb4"),
        "cursorclass": DictCursor,
    }


def open_conn(*, autocommit: bool = False) -> pymysql.connections.Connection:
    cfg = get_db_config()
    cfg["autocommit"] = autocommit
    return pymysql.connect(**cfg)


def extract_mysql_err(exc: Exception) -> Tuple[Optional[int], str]:
    if isinstance(exc, pymysql.MySQLError) and exc.args:
        code = exc.args[0] if isinstance(exc.args[0], int) else None
        msg = str(exc.args[1]) if len(exc.args) > 1 else str(exc)
        return code, msg
    return None, str(exc)


def http_json(
    method: str,
    url: str,
    *,
    token: Optional[str] = None,
    body: Optional[Dict[str, Any]] = None,
    timeout: float = 20.0,
) -> Tuple[int, Any, str, float]:
    headers: Dict[str, str] = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data_bytes: Optional[bytes] = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(url=url, data=data_bytes, headers=headers, method=method.upper())
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            status = resp.getcode()
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        status = exc.code
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    try:
        parsed = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        parsed = None
    return status, parsed, raw, elapsed_ms


def snapshot_db_integrity() -> Dict[str, Any]:
    conn = open_conn(autocommit=True)
    try:
        table_counts: Dict[str, int] = {}
        total_rows = 0
        with conn.cursor() as cur:
            for tname in EXPECTED_26_TABLES:
                cur.execute(f"SELECT COUNT(*) AS cnt FROM `{tname}`")
                cnt = int(cur.fetchone()["cnt"])
                table_counts[tname] = cnt
                total_rows += cnt

            cdc_count = table_counts["sys_audit_change_log"]
            cur.execute("SELECT class_id, current_balance FROM class_fund_account ORDER BY class_id")
            balances = {int(r["class_id"]): Decimal(str(r["current_balance"])) for r in cur.fetchall()}

        return {
            "total_rows": total_rows,
            "cdc_count": cdc_count,
            "balances": balances,
            "table_counts": table_counts,
        }
    finally:
        conn.close()


@dataclass
class ThreadOutcome:
    worker_id: int
    role: str
    status: str  # "OK", "REJECTED_1644", "DEADLOCK_1213", "HTTP_BLOCKED", "ERROR"
    code: Optional[int]
    detail: str
    elapsed_ms: float


@dataclass
class SuiteTestReport:
    name: str
    passed: bool
    elapsed_ms: float
    summary: str
    outcomes: List[ThreadOutcome] = field(default_factory=list)


# Test A: 16-Thread Last-Seat Activity Rush (sp_register_activity_safe)

def run_test_a(run_tag: str) -> SuiteTestReport:
    name = "Test A: 16-Thread Last-Seat Activity Rush (sp_register_activity_safe)"
    t_start = time.perf_counter()
    temp_act_id: Optional[int] = None
    outcomes: List[ThreadOutcome] = []

    try:
        conn = open_conn(autocommit=False)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT student_id
                    FROM student
                    WHERE class_id = 1 AND account_status = 'ACTIVE'
                    ORDER BY student_id ASC
                    LIMIT 16
                    """
                )
                student_ids = [int(r["student_id"]) for r in cur.fetchall()]
                if len(student_ids) != 16:
                    raise RuntimeError(f"Expected 16 active students in class_id=1, got {len(student_ids)}")

                cur.execute(
                    """
                    INSERT INTO activity (
                        class_id, category_id, publisher_id, budget_id,
                        title, subtitle, location,
                        start_time, end_time, reg_deadline,
                        max_participants, current_participants, reward_points,
                        is_mandatory, activity_status, cover_tag, description
                    ) VALUES (
                        1, 1, 1, NULL,
                        %s, '16线程最后1席并发抢报压力测试', '致真楼并发压测实验室',
                        '2027-06-01 14:00:00', '2027-06-01 16:00:00', '2027-06-01 13:00:00',
                        1, 0, 2,
                        0, 'OPEN', '并发压测', 'ACID 16-thread last-seat stress test (auto-cleaned).'
                    )
                    """,
                    (f"[ACID_TEST_A_{run_tag}] 16线程抢报最后1席",),
                )
                temp_act_id = int(cur.lastrowid)
            conn.commit()
        finally:
            conn.close()

        barrier = threading.Barrier(16, timeout=15.0)

        def worker(idx: int, sid: int) -> ThreadOutcome:
            w_conn = open_conn(autocommit=True)
            try:
                barrier.wait()
                t0 = time.perf_counter()
                try:
                    with w_conn.cursor() as w_cur:
                        w_cur.execute(
                            "CALL sp_register_activity_safe(%s, %s, %s)",
                            (temp_act_id, sid, f"T{idx}-concurrent-rush"),
                        )
                    ms = (time.perf_counter() - t0) * 1000.0
                    return ThreadOutcome(idx, f"stu={sid}", "OK", 0, "REGISTERED", ms)
                except Exception as exc:
                    ms = (time.perf_counter() - t0) * 1000.0
                    code, msg = extract_mysql_err(exc)
                    if code == 1213:
                        return ThreadOutcome(idx, f"stu={sid}", "DEADLOCK_1213", code, msg, ms)
                    if code == 1644:
                        return ThreadOutcome(idx, f"stu={sid}", "REJECTED_1644", code, msg, ms)
                    return ThreadOutcome(idx, f"stu={sid}", "ERROR", code, msg, ms)
            finally:
                w_conn.close()

        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
            futs = [pool.submit(worker, i, sid) for i, sid in enumerate(student_ids)]
            outcomes = [f.result() for f in futs]

        ok_cnt = sum(1 for o in outcomes if o.status == "OK")
        rej_cnt = sum(1 for o in outcomes if o.status == "REJECTED_1644")
        dl_cnt = sum(1 for o in outcomes if o.status == "DEADLOCK_1213")
        err_cnt = sum(1 for o in outcomes if o.status == "ERROR")

        # Verify DB state before cleanup
        v_conn = open_conn(autocommit=True)
        try:
            with v_conn.cursor() as v_cur:
                v_cur.execute(
                    "SELECT current_participants, activity_status FROM activity WHERE activity_id = %s",
                    (temp_act_id,),
                )
                act_row = v_cur.fetchone()
                v_cur.execute(
                    "SELECT COUNT(*) AS cnt FROM activity_registration WHERE activity_id = %s AND reg_status = 'REGISTERED'",
                    (temp_act_id,),
                )
                reg_cnt = int(v_cur.fetchone()["cnt"])
        finally:
            v_conn.close()

        curr_part = int(act_row["current_participants"])
        act_status = str(act_row["activity_status"])
        passed = (
            ok_cnt == 1
            and rej_cnt == 15
            and dl_cnt == 0
            and err_cnt == 0
            and curr_part == 1
            and reg_cnt == 1
            and act_status == "FULL"
        )
        summary = (
            f"OK={ok_cnt}/1, REJECTED_1644={rej_cnt}/15, DEADLOCK_1213={dl_cnt}, OTHER_ERR={err_cnt}, "
            f"DB current_participants={curr_part}, COUNT(REGISTERED)={reg_cnt}, status={act_status}"
        )
        return SuiteTestReport(name, passed, (time.perf_counter() - t_start) * 1000.0, summary, outcomes)

    finally:
        if temp_act_id is not None:
            c_conn = open_conn(autocommit=False)
            try:
                with c_conn.cursor() as c_cur:
                    c_cur.execute("DELETE FROM activity_registration WHERE activity_id = %s", (temp_act_id,))
                    c_cur.execute("DELETE FROM activity WHERE activity_id = %s", (temp_act_id,))
                c_conn.commit()
            finally:
                c_conn.close()


# Test B: 6-Thread Concurrent Multi-Candidate Over-Voting

def run_test_b(run_tag: str) -> SuiteTestReport:
    name = "Test B: 6-Thread Concurrent Multi-Candidate Over-Voting (trg_before_award_vote_insert)"
    t_start = time.perf_counter()
    temp_poll_id: Optional[int] = None
    candidate_ids: List[int] = []
    outcomes: List[ThreadOutcome] = []
    voter_student_id = 7

    try:
        conn = open_conn(autocommit=False)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT student_id
                    FROM student
                    WHERE class_id = 1 AND account_status = 'ACTIVE'
                    ORDER BY student_id ASC
                    LIMIT 6
                    """
                )
                cand_students = [int(r["student_id"]) for r in cur.fetchall()]
                if len(cand_students) != 6:
                    raise RuntimeError(f"Expected 6 candidate students, got {len(cand_students)}")

                cur.execute(
                    """
                    INSERT INTO award_poll (
                        class_id, creator_id, supervisor_teacher_id,
                        poll_title, term_name, poll_category,
                        award_quota, max_votes_per_student, is_anonymous,
                        description, start_time, end_time, poll_status
                    ) VALUES (
                        1, 1, 1,
                        %s, '2026-2027-2', '并发压测评优',
                        2, 2, 1,
                        '6-thread concurrent over-voting FOR UPDATE verification.',
                        '2026-01-01 00:00:00', '2027-12-31 23:59:59', 'VOTING'
                    )
                    """,
                    (f"[ACID_TEST_B_{run_tag}] 6线程并发超投测试",),
                )
                temp_poll_id = int(cur.lastrowid)

                for sid in cand_students:
                    cur.execute(
                        """
                        INSERT INTO award_candidate (
                            poll_id, student_id, milestone_count,
                            honor_tags, achievement_statement, qualify_status,
                            review_remark, vote_count
                        ) VALUES (
                            %s, %s, 3,
                            '并发压测', '临时候选人，测试完成后清理。', 'QUALIFIED',
                            '并发压测自动通过', 0
                        )
                        """,
                        (temp_poll_id, sid),
                    )
                    candidate_ids.append(int(cur.lastrowid))
            conn.commit()
        finally:
            conn.close()

        barrier = threading.Barrier(6, timeout=15.0)

        def worker(idx: int, cid: int) -> ThreadOutcome:
            w_conn = open_conn(autocommit=True)
            try:
                barrier.wait()
                t0 = time.perf_counter()
                try:
                    with w_conn.cursor() as w_cur:
                        w_cur.execute(
                            """
                            INSERT INTO award_vote (candidate_id, voter_student_id, voter_comment)
                            VALUES (%s, %s, %s)
                            """,
                            (cid, voter_student_id, f"T{idx}-concurrent-vote"),
                        )
                    ms = (time.perf_counter() - t0) * 1000.0
                    return ThreadOutcome(idx, f"cand={cid}", "OK", 0, "VOTED", ms)
                except Exception as exc:
                    ms = (time.perf_counter() - t0) * 1000.0
                    code, msg = extract_mysql_err(exc)
                    if code == 1213:
                        return ThreadOutcome(idx, f"cand={cid}", "DEADLOCK_1213", code, msg, ms)
                    if code == 1644:
                        return ThreadOutcome(idx, f"cand={cid}", "REJECTED_1644", code, msg, ms)
                    return ThreadOutcome(idx, f"cand={cid}", "ERROR", code, msg, ms)
            finally:
                w_conn.close()

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            futs = [pool.submit(worker, i, cid) for i, cid in enumerate(candidate_ids)]
            outcomes = [f.result() for f in futs]

        ok_cnt = sum(1 for o in outcomes if o.status == "OK")
        rej_cnt = sum(1 for o in outcomes if o.status == "REJECTED_1644")
        dl_cnt = sum(1 for o in outcomes if o.status == "DEADLOCK_1213")
        err_cnt = sum(1 for o in outcomes if o.status == "ERROR")

        v_conn = open_conn(autocommit=True)
        try:
            with v_conn.cursor() as v_cur:
                v_cur.execute(
                    """
                    SELECT COUNT(*) AS vote_cnt
                    FROM award_vote av
                    JOIN award_candidate ac ON ac.candidate_id = av.candidate_id
                    WHERE ac.poll_id = %s AND av.voter_student_id = %s
                    """,
                    (temp_poll_id, voter_student_id),
                )
                vote_cnt = int(v_cur.fetchone()["vote_cnt"])
                v_cur.execute(
                    "SELECT COALESCE(SUM(vote_count), 0) AS total_cand_votes FROM award_candidate WHERE poll_id = %s",
                    (temp_poll_id,),
                )
                cand_votes_sum = int(v_cur.fetchone()["total_cand_votes"])
        finally:
            v_conn.close()

        passed = (
            ok_cnt == 2
            and rej_cnt == 4
            and dl_cnt == 0
            and err_cnt == 0
            and vote_cnt == 2
            and cand_votes_sum == 2
        )
        summary = (
            f"OK={ok_cnt}/2, REJECTED_1644={rej_cnt}/4, DEADLOCK_1213={dl_cnt}, OTHER_ERR={err_cnt}, "
            f"DB COUNT(award_vote)={vote_cnt}, SUM(candidate.vote_count)={cand_votes_sum}"
        )
        return SuiteTestReport(name, passed, (time.perf_counter() - t_start) * 1000.0, summary, outcomes)

    finally:
        if temp_poll_id is not None:
            c_conn = open_conn(autocommit=False)
            try:
                with c_conn.cursor() as c_cur:
                    if candidate_ids:
                        placeholders = ",".join(["%s"] * len(candidate_ids))
                        c_cur.execute(f"DELETE FROM award_vote WHERE candidate_id IN ({placeholders})", tuple(candidate_ids))
                    c_cur.execute("DELETE FROM award_candidate WHERE poll_id = %s", (temp_poll_id,))
                    c_cur.execute("DELETE FROM award_poll WHERE poll_id = %s", (temp_poll_id,))
                c_conn.commit()
            finally:
                c_conn.close()


# Test C: 8-Thread Concurrent Double-Approval Torture

def run_test_c(base_url: str, expected_cdc_count: int) -> SuiteTestReport:
    name = "Test C: 8-Thread Concurrent Double-Approval Torture (POST /api/finance/claims/1/audit)"
    t_start = time.perf_counter()

    # Pre-check claim_id=1 status
    conn = open_conn(autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT audit_status FROM expense_claim WHERE claim_id = 1")
            row = cur.fetchone()
            if not row or row["audit_status"] != "APPROVED":
                raise RuntimeError(f"Pre-condition failed: claim_id=1 audit_status={row}")
    finally:
        conn.close()

    login_status, login_data, login_raw, _ = http_json(
        "POST",
        f"{base_url}/api/auth/login",
        body={"account": "T2024001", "password": "123456"},
    )
    token = (login_data or {}).get("token") or (login_data or {}).get("access_token") or ""
    if login_status != 200 or not token:
        raise RuntimeError(f"Counselor T2024001 login failed: HTTP {login_status} {login_raw[:200]}")

    barrier = threading.Barrier(8, timeout=15.0)
    url = f"{base_url}/api/finance/claims/1/audit"
    payload = {"decision": "APPROVED", "audit_remark": "concurrency test", "audit_opinion": "concurrency test"}

    def worker(idx: int) -> ThreadOutcome:
        barrier.wait()
        status, parsed, raw, ms = http_json("POST", url, token=token, body=payload)
        detail = ""
        if isinstance(parsed, dict):
            detail = str(parsed.get("detail") or parsed.get("message") or "")
        if not detail:
            detail = raw[:120]

        if status in (409, 400):
            return ThreadOutcome(idx, "POST /claims/1/audit", "HTTP_BLOCKED", status, detail, ms)
        if status == 200:
            return ThreadOutcome(idx, "POST /claims/1/audit", "ERROR", status, f"SILENT_200_OVERWRITE: {detail}", ms)
        return ThreadOutcome(idx, "POST /claims/1/audit", "ERROR", status, detail, ms)

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(worker, i) for i in range(8)]
        outcomes = [f.result() for f in futs]

    blocked_409 = sum(1 for o in outcomes if o.status == "HTTP_BLOCKED" and o.code == 409)
    blocked_400 = sum(1 for o in outcomes if o.status == "HTTP_BLOCKED" and o.code == 400)
    http_200 = sum(1 for o in outcomes if o.code == 200)
    http_500 = sum(1 for o in outcomes if o.code is not None and o.code >= 500)
    other_err = sum(1 for o in outcomes if o.status == "ERROR")

    snap = snapshot_db_integrity()
    cdc_cnt = snap["cdc_count"]

    passed = (
        (blocked_409 + blocked_400) == 8
        and http_200 == 0
        and http_500 == 0
        and other_err == 0
        and cdc_cnt == expected_cdc_count
    )
    summary = (
        f"BLOCKED={blocked_409 + blocked_400}/8 (HTTP_409={blocked_409}, HTTP_400={blocked_400}), "
        f"HTTP_200={http_200}, HTTP_500={http_500}, sys_audit_change_log={cdc_cnt}/{expected_cdc_count}"
    )
    return SuiteTestReport(name, passed, (time.perf_counter() - t_start) * 1000.0, summary, outcomes)


# Test D: 12-Thread Register + Cancel Deadlock Torture Test

def run_test_d(run_tag: str) -> SuiteTestReport:
    name = "Test D: 12-Thread Register + Cancel Deadlock Torture Test (Lock-Ordering)"
    t_start = time.perf_counter()
    temp_act_id: Optional[int] = None
    outcomes: List[ThreadOutcome] = []

    try:
        conn = open_conn(autocommit=False)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT student_id
                    FROM student
                    WHERE class_id = 1 AND account_status = 'ACTIVE'
                    ORDER BY student_id ASC
                    LIMIT 12
                    """
                )
                sids = [int(r["student_id"]) for r in cur.fetchall()]
                if len(sids) != 12:
                    raise RuntimeError(f"Expected 12 active students in class_id=1, got {len(sids)}")

                cancel_sids = sids[0:6]
                register_sids = sids[6:12]

                cur.execute(
                    """
                    INSERT INTO activity (
                        class_id, category_id, publisher_id, budget_id,
                        title, subtitle, location,
                        start_time, end_time, reg_deadline,
                        max_participants, current_participants, reward_points,
                        is_mandatory, activity_status, cover_tag, description
                    ) VALUES (
                        1, 1, 1, NULL,
                        %s, '12线程报名与退报死锁压测', '致真楼并发压测实验室',
                        '2027-06-02 14:00:00', '2027-06-02 16:00:00', '2027-06-02 13:00:00',
                        20, 0, 2,
                        0, 'OPEN', '死锁压测', 'ACID 12-thread register+cancel lock-ordering test (auto-cleaned).'
                    )
                    """,
                    (f"[ACID_TEST_D_{run_tag}] 12线程并发报名退报死锁压测",),
                )
                temp_act_id = int(cur.lastrowid)
            conn.commit()
        finally:
            conn.close()

        # Pre-register 6 students using sp_register_activity_safe
        pre_conn = open_conn(autocommit=True)
        try:
            with pre_conn.cursor() as p_cur:
                for sid in cancel_sids:
                    p_cur.execute(
                        "CALL sp_register_activity_safe(%s, %s, %s)",
                        (temp_act_id, sid, "pre-registered-for-cancel"),
                    )
        finally:
            pre_conn.close()

        barrier = threading.Barrier(12, timeout=15.0)

        def register_worker(idx: int, sid: int) -> ThreadOutcome:
            w_conn = open_conn(autocommit=True)
            try:
                barrier.wait()
                t0 = time.perf_counter()
                try:
                    with w_conn.cursor() as w_cur:
                        w_cur.execute(
                            "CALL sp_register_activity_safe(%s, %s, %s)",
                            (temp_act_id, sid, f"T{idx}-concurrent-reg"),
                        )
                    ms = (time.perf_counter() - t0) * 1000.0
                    return ThreadOutcome(idx, f"REG stu={sid}", "OK", 0, "REGISTERED", ms)
                except Exception as exc:
                    ms = (time.perf_counter() - t0) * 1000.0
                    code, msg = extract_mysql_err(exc)
                    if code == 1213:
                        return ThreadOutcome(idx, f"REG stu={sid}", "DEADLOCK_1213", code, msg, ms)
                    return ThreadOutcome(idx, f"REG stu={sid}", "ERROR", code, msg, ms)
            finally:
                w_conn.close()

        def cancel_worker(idx: int, sid: int) -> ThreadOutcome:
            # Exact lock order matching backend/routers/activities_checkin.py:
            # 1) activity FOR UPDATE -> 2) activity_registration UPDATE
            w_conn = open_conn(autocommit=False)
            try:
                barrier.wait()
                t0 = time.perf_counter()
                try:
                    w_conn.begin()
                    with w_conn.cursor() as w_cur:
                        w_cur.execute(
                            "SELECT activity_id, class_id FROM activity WHERE activity_id = %s FOR UPDATE",
                            (temp_act_id,),
                        )
                        affected = w_cur.execute(
                            """
                            UPDATE activity_registration
                            SET reg_status = 'CANCELLED', cancelled_at = NOW()
                            WHERE activity_id = %s AND student_id = %s AND reg_status = 'REGISTERED'
                            """,
                            (temp_act_id, sid),
                        )
                    w_conn.commit()
                    ms = (time.perf_counter() - t0) * 1000.0
                    if affected == 1:
                        return ThreadOutcome(idx, f"CANCEL stu={sid}", "OK", 0, "CANCELLED", ms)
                    return ThreadOutcome(idx, f"CANCEL stu={sid}", "ERROR", None, f"affected={affected}", ms)
                except Exception as exc:
                    w_conn.rollback()
                    ms = (time.perf_counter() - t0) * 1000.0
                    code, msg = extract_mysql_err(exc)
                    if code == 1213:
                        return ThreadOutcome(idx, f"CANCEL stu={sid}", "DEADLOCK_1213", code, msg, ms)
                    return ThreadOutcome(idx, f"CANCEL stu={sid}", "ERROR", code, msg, ms)
            finally:
                w_conn.close()

        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
            futs = []
            for i, sid in enumerate(register_sids):
                futs.append(pool.submit(register_worker, i, sid))
            for j, sid in enumerate(cancel_sids):
                futs.append(pool.submit(cancel_worker, 6 + j, sid))
            outcomes = [f.result() for f in futs]

        ok_reg = sum(1 for o in outcomes if o.role.startswith("REG") and o.status == "OK")
        ok_cancel = sum(1 for o in outcomes if o.role.startswith("CANCEL") and o.status == "OK")
        dl_cnt = sum(1 for o in outcomes if o.status == "DEADLOCK_1213")
        err_cnt = sum(1 for o in outcomes if o.status == "ERROR")

        v_conn = open_conn(autocommit=True)
        try:
            with v_conn.cursor() as v_cur:
                v_cur.execute(
                    "SELECT current_participants, activity_status FROM activity WHERE activity_id = %s",
                    (temp_act_id,),
                )
                act_row = v_cur.fetchone()
                v_cur.execute(
                    "SELECT COUNT(*) AS cnt FROM activity_registration WHERE activity_id = %s AND reg_status = 'REGISTERED'",
                    (temp_act_id,),
                )
                reg_cnt = int(v_cur.fetchone()["cnt"])
                v_cur.execute(
                    "SELECT COUNT(*) AS cnt FROM activity_registration WHERE activity_id = %s AND reg_status = 'CANCELLED'",
                    (temp_act_id,),
                )
                can_cnt = int(v_cur.fetchone()["cnt"])
        finally:
            v_conn.close()

        curr_part = int(act_row["current_participants"])
        act_status = str(act_row["activity_status"])
        passed = (
            ok_reg == 6
            and ok_cancel == 6
            and dl_cnt == 0
            and err_cnt == 0
            and curr_part == reg_cnt == 6
            and can_cnt == 6
            and act_status == "OPEN"
        )
        summary = (
            f"REG_OK={ok_reg}/6, CANCEL_OK={ok_cancel}/6, DEADLOCK_1213={dl_cnt}, OTHER_ERR={err_cnt}, "
            f"current_participants={curr_part} == COUNT(REGISTERED)={reg_cnt}, CANCELLED={can_cnt}, status={act_status}"
        )
        return SuiteTestReport(name, passed, (time.perf_counter() - t_start) * 1000.0, summary, outcomes)

    finally:
        if temp_act_id is not None:
            c_conn = open_conn(autocommit=False)
            try:
                with c_conn.cursor() as c_cur:
                    c_cur.execute("DELETE FROM activity_registration WHERE activity_id = %s", (temp_act_id,))
                    c_cur.execute("DELETE FROM activity WHERE activity_id = %s", (temp_act_id,))
                c_conn.commit()
            finally:
                c_conn.close()


# Test E: 6-Thread Concurrent Waitlist Join + Atomic Promotion (sp_promote_waitlist_safe)

def run_test_e(run_tag: str) -> SuiteTestReport:
    name = "Test E: 6-Thread Concurrent Waitlist Join + Atomic Promotion (sp_promote_waitlist_safe)"
    t_start = time.perf_counter()
    temp_act_id: Optional[int] = None
    outcomes: List[ThreadOutcome] = []

    try:
        conn = open_conn(autocommit=False)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT student_id
                    FROM student
                    WHERE class_id = 1 AND account_status = 'ACTIVE'
                    ORDER BY student_id ASC
                    LIMIT 8
                    """
                )
                sids = [int(r["student_id"]) for r in cur.fetchall()]
                if len(sids) != 8:
                    raise RuntimeError(f"Expected 8 active students in class_id=1, got {len(sids)}")

                reg_sids = sids[0:2]
                wl_sids = sids[2:8]

                cur.execute(
                    """
                    INSERT INTO activity (
                        class_id, category_id, publisher_id, budget_id,
                        title, subtitle, location,
                        start_time, end_time, reg_deadline,
                        max_participants, current_participants, reward_points,
                        is_mandatory, activity_status, cover_tag, description
                    ) VALUES (
                        1, 1, 1, NULL,
                        %s, '6线程并发候补入队与退报原子递补压测', '致真楼并发压测实验室',
                        '2027-06-03 14:00:00', '2027-06-03 16:00:00', '2027-06-03 13:00:00',
                        2, 0, 2,
                        0, 'OPEN', '候补压测', 'ACID 6-thread waitlist join + sp_promote_waitlist_safe test (auto-cleaned).'
                    )
                    """,
                    (f"[ACID_TEST_E_{run_tag}] 6线程候补入队与原子递补压测",),
                )
                temp_act_id = int(cur.lastrowid)
            conn.commit()
        finally:
            conn.close()

        # Fill both seats (2/2) so activity transitions to FULL
        pre_conn = open_conn(autocommit=True)
        try:
            with pre_conn.cursor() as p_cur:
                for sid in reg_sids:
                    p_cur.execute(
                        "CALL sp_register_activity_safe(%s, %s, %s)",
                        (temp_act_id, sid, "pre-fill-full-2-of-2"),
                    )
        finally:
            pre_conn.close()

        barrier = threading.Barrier(6, timeout=15.0)

        def waitlist_worker(idx: int, sid: int) -> ThreadOutcome:
            # Exact lock order matching backend/routers/activities_checkin.py:
            # 1) activity FOR UPDATE -> 2) activity_waitlist INSERT
            w_conn = open_conn(autocommit=False)
            try:
                barrier.wait()
                t0 = time.perf_counter()
                try:
                    w_conn.begin()
                    with w_conn.cursor() as w_cur:
                        w_cur.execute(
                            "SELECT activity_id, activity_status FROM activity WHERE activity_id = %s FOR UPDATE",
                            (temp_act_id,),
                        )
                        w_cur.execute(
                            """
                            INSERT INTO activity_waitlist (
                                activity_id, student_id, waitlist_status, queue_note, joined_at
                            ) VALUES (%s, %s, 'WAITING', %s, NOW())
                            """,
                            (temp_act_id, sid, f"T{idx}-concurrent-waitlist"),
                        )
                    w_conn.commit()
                    ms = (time.perf_counter() - t0) * 1000.0
                    return ThreadOutcome(idx, f"WL stu={sid}", "OK", 0, "WAITING", ms)
                except Exception as exc:
                    w_conn.rollback()
                    ms = (time.perf_counter() - t0) * 1000.0
                    code, msg = extract_mysql_err(exc)
                    if code == 1213:
                        return ThreadOutcome(idx, f"WL stu={sid}", "DEADLOCK_1213", code, msg, ms)
                    if code == 1644:
                        return ThreadOutcome(idx, f"WL stu={sid}", "REJECTED_1644", code, msg, ms)
                    return ThreadOutcome(idx, f"WL stu={sid}", "ERROR", code, msg, ms)
            finally:
                w_conn.close()

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            futs = [pool.submit(waitlist_worker, i, sid) for i, sid in enumerate(wl_sids)]
            outcomes = [f.result() for f in futs]

        wl_ok = sum(1 for o in outcomes if o.status == "OK")
        dl_cnt = sum(1 for o in outcomes if o.status == "DEADLOCK_1213")
        err_cnt = sum(1 for o in outcomes if o.status in ("ERROR", "REJECTED_1644"))

        # Identify the exact #1 FIFO waiting student before triggering cancellation + promotion
        q_conn = open_conn(autocommit=True)
        try:
            with q_conn.cursor() as q_cur:
                q_cur.execute(
                    """
                    SELECT waitlist_id, student_id
                    FROM activity_waitlist
                    WHERE activity_id = %s AND waitlist_status = 'WAITING'
                    ORDER BY joined_at ASC, waitlist_id ASC
                    LIMIT 1
                    """,
                    (temp_act_id,),
                )
                first_row = q_cur.fetchone()
        finally:
            q_conn.close()

        expected_first_wl_id = int(first_row["waitlist_id"]) if first_row else None
        expected_first_stu_id = int(first_row["student_id"]) if first_row else None

        # Cancel 1 registered student and invoke sp_promote_waitlist_safe in the same transaction
        promoted_stu_id: Optional[int] = None
        promoted_wl_id: Optional[int] = None
        promote_err: Optional[str] = None
        t_prom0 = time.perf_counter()
        p_conn = open_conn(autocommit=False)
        try:
            p_conn.begin()
            with p_conn.cursor() as p_cur:
                p_cur.execute(
                    "SELECT activity_id FROM activity WHERE activity_id = %s FOR UPDATE",
                    (temp_act_id,),
                )
                p_cur.execute(
                    """
                    UPDATE activity_registration
                    SET reg_status = 'CANCELLED', cancelled_at = NOW()
                    WHERE activity_id = %s AND student_id = %s AND reg_status = 'REGISTERED'
                    """,
                    (temp_act_id, reg_sids[0]),
                )
                p_cur.execute("CALL sp_promote_waitlist_safe(%s, @p_stu_id, @p_wl_id)", (temp_act_id,))
                p_cur.execute("SELECT @p_stu_id AS promoted_student_id, @p_wl_id AS promoted_waitlist_id")
                p_res = p_cur.fetchone() or {}
                promoted_stu_id = int(p_res["promoted_student_id"]) if p_res.get("promoted_student_id") is not None else None
                promoted_wl_id = int(p_res["promoted_waitlist_id"]) if p_res.get("promoted_waitlist_id") is not None else None
            p_conn.commit()
            outcomes.append(
                ThreadOutcome(
                    6,
                    f"PROMOTE act={temp_act_id}",
                    "OK",
                    0,
                    f"promoted stu={promoted_stu_id} (wl={promoted_wl_id})",
                    (time.perf_counter() - t_prom0) * 1000.0,
                )
            )
        except Exception as exc:
            p_conn.rollback()
            code, msg = extract_mysql_err(exc)
            promote_err = f"code={code} {msg}"
            if code == 1213:
                dl_cnt += 1
            else:
                err_cnt += 1
            outcomes.append(
                ThreadOutcome(
                    6,
                    f"PROMOTE act={temp_act_id}",
                    "DEADLOCK_1213" if code == 1213 else "ERROR",
                    code,
                    msg,
                    (time.perf_counter() - t_prom0) * 1000.0,
                )
            )
        finally:
            p_conn.close()

        # Verify post-promotion invariants
        v_conn = open_conn(autocommit=True)
        try:
            with v_conn.cursor() as v_cur:
                v_cur.execute(
                    "SELECT current_participants, max_participants, activity_status FROM activity WHERE activity_id = %s",
                    (temp_act_id,),
                )
                act_row = v_cur.fetchone()
                v_cur.execute(
                    "SELECT student_id FROM activity_registration WHERE activity_id = %s AND reg_status = 'REGISTERED'",
                    (temp_act_id,),
                )
                active_reg_sids = {int(r["student_id"]) for r in v_cur.fetchall()}
                v_cur.execute(
                    """
                    SELECT
                        SUM(CASE WHEN waitlist_status = 'PROMOTED' THEN 1 ELSE 0 END) AS promoted_cnt,
                        SUM(CASE WHEN waitlist_status = 'WAITING' THEN 1 ELSE 0 END) AS waiting_cnt
                    FROM activity_waitlist
                    WHERE activity_id = %s
                    """,
                    (temp_act_id,),
                )
                wl_stats = v_cur.fetchone() or {}
        finally:
            v_conn.close()

        curr_part = int(act_row["current_participants"])
        max_part = int(act_row["max_participants"])
        act_status = str(act_row["activity_status"])
        promoted_cnt = int(wl_stats.get("promoted_cnt") or 0)
        waiting_cnt = int(wl_stats.get("waiting_cnt") or 0)

        passed = (
            wl_ok == 6
            and dl_cnt == 0
            and err_cnt == 0
            and promote_err is None
            and expected_first_stu_id is not None
            and promoted_stu_id == expected_first_stu_id
            and promoted_wl_id == expected_first_wl_id
            and curr_part == 2
            and max_part == 2
            and act_status == "FULL"
            and active_reg_sids == {reg_sids[1], expected_first_stu_id}
            and promoted_cnt == 1
            and waiting_cnt == 5
        )
        summary = (
            f"WL_OK={wl_ok}/6, DEADLOCK_1213={dl_cnt}, OTHER_ERR={err_cnt}, "
            f"promoted_stu={promoted_stu_id}/{expected_first_stu_id} (wl={promoted_wl_id}/{expected_first_wl_id}), "
            f"participants={curr_part}/{max_part} ({act_status}), PROMOTED={promoted_cnt}, WAITING={waiting_cnt}"
        )
        return SuiteTestReport(name, passed, (time.perf_counter() - t_start) * 1000.0, summary, outcomes)

    finally:
        if temp_act_id is not None:
            c_conn = open_conn(autocommit=False)
            try:
                with c_conn.cursor() as c_cur:
                    c_cur.execute("DELETE FROM activity_waitlist WHERE activity_id = %s", (temp_act_id,))
                    c_cur.execute("DELETE FROM activity_registration WHERE activity_id = %s", (temp_act_id,))
                    c_cur.execute("DELETE FROM activity WHERE activity_id = %s", (temp_act_id,))
                c_conn.commit()
            finally:
                c_conn.close()


# Runner & Output

def print_report(report: SuiteTestReport) -> None:
    tag = "PASS" if report.passed else "FAIL"
    print(f"\n[{tag}] {report.name} ({report.elapsed_ms:.1f} ms)")
    print(f"       Summary: {report.summary}")
    for o in report.outcomes:
        code_str = f"code={o.code}" if o.code is not None else "code=-"
        print(f"         - worker#{o.worker_id:02d} [{o.role:<14}] -> {o.status:<14} ({code_str}, {o.elapsed_ms:6.1f} ms) | {o.detail[:90]}")


def main() -> int:
    parser = argparse.ArgumentParser(description="16-Thread ACID Concurrency & Deadlock Stress Test Suite")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"FastAPI base URL (default: {DEFAULT_BASE_URL})")
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    run_tag = uuid.uuid4().hex[:8]
    suite_t0 = time.perf_counter()

    print("=" * 88)
    print(f"ACID Concurrency & Deadlock Stress Test Suite | run_tag={run_tag} | backend={base_url}")
    print("=" * 88)

    pre_snap = snapshot_db_integrity()
    assert pre_snap["total_rows"] >= MIN_TOTAL_ROWS, (
        f"Pre-check failed: total_rows={pre_snap['total_rows']} < {MIN_TOTAL_ROWS}"
    )
    assert set(pre_snap["balances"].keys()) == {1, 2, 3}, (
        f"Pre-check failed: expected 3 fund accounts, got {pre_snap['balances']}"
    )
    pre_bal_str = " / ".join(f"{pre_snap['balances'][i]:.2f}" for i in (1, 2, 3))
    print(
        f"[PRE-CHECK] 26-table total_rows={pre_snap['total_rows']:,} (>= {MIN_TOTAL_ROWS:,}), "
        f"sys_audit_change_log={pre_snap['cdc_count']}, balances={pre_bal_str}"
    )

    reports: List[SuiteTestReport] = [
        run_test_a(run_tag),
        run_test_b(run_tag),
        run_test_c(base_url, expected_cdc_count=pre_snap["cdc_count"]),
        run_test_d(run_tag),
        run_test_e(run_tag),
    ]

    for r in reports:
        print_report(r)

    post_snap = snapshot_db_integrity()
    diff_tables = {
        t: (pre_snap["table_counts"][t], post_snap["table_counts"][t])
        for t in EXPECTED_26_TABLES
        if pre_snap["table_counts"][t] != post_snap["table_counts"][t]
    }
    zero_pollution_ok = (
        post_snap["total_rows"] == pre_snap["total_rows"]
        and not diff_tables
        and post_snap["cdc_count"] == pre_snap["cdc_count"]
        and post_snap["balances"] == pre_snap["balances"]
    )

    total_ms = (time.perf_counter() - suite_t0) * 1000.0
    post_bal_str = " / ".join(f"{post_snap['balances'][i]:.2f}" for i in (1, 2, 3))
    print("\n" + "=" * 88)
    print(f"[POST-TEST ZERO-POLLUTION GATE] ({'PASS' if zero_pollution_ok else 'FAIL'})")
    print(
        f"  - 26 tables total rows : {post_snap['total_rows']:,} (baseline {pre_snap['total_rows']:,}, diff_tables={diff_tables or 'NONE'})\n"
        f"  - sys_audit_change_log : {post_snap['cdc_count']} (baseline {pre_snap['cdc_count']})\n"
        f"  - class_fund_account   : {post_bal_str} (baseline {pre_bal_str})"
    )

    all_passed = all(r.passed for r in reports) and zero_pollution_ok
    passed_cnt = sum(1 for r in reports if r.passed) + (1 if zero_pollution_ok else 0)
    print(f"\nFINAL RESULT: {passed_cnt}/6 gates PASSED in {total_ms:.1f} ms")
    print("=" * 88)
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
