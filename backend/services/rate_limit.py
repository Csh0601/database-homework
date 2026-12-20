"""基于 (account, client_ip) 维度的线程安全滑动窗口登录限流器。"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, Tuple


class LoginRateLimiter:
    """线程安全滑动窗口登录防爆破限流器（默认 60 秒内最多 8 次失败）。"""

    def __init__(self, max_attempts: int = 8, window_seconds: int = 60) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if window_seconds < 1:
            raise ValueError("window_seconds must be >= 1")
        self.max_attempts = int(max_attempts)
        self.window_seconds = int(window_seconds)
        self._lock = threading.Lock()
        self._attempts: Dict[Tuple[str, str], Deque[float]] = {}

    @staticmethod
    def _make_key(account: str, client_ip: str) -> Tuple[str, str]:
        return ((account or "").strip().lower(), (client_ip or "").strip() or "127.0.0.1")

    def _prune_locked(self, bucket: Deque[float], now: float) -> None:
        cutoff = now - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

    def check_allowed(self, account: str, client_ip: str) -> Tuple[bool, int]:
        """校验是否允许尝试登录，受限时返回 (False, retry_after_seconds)。"""
        key = self._make_key(account, client_ip)
        now = time.monotonic()
        with self._lock:
            bucket = self._attempts.get(key)
            if not bucket:
                return True, 0
            self._prune_locked(bucket, now)
            if not bucket:
                self._attempts.pop(key, None)
                return True, 0
            if len(bucket) >= self.max_attempts:
                remaining = self.window_seconds - (now - bucket[0])
                return False, max(1, int(math.ceil(remaining)))
            return True, 0

    def record_failure(self, account: str, client_ip: str) -> int:
        """记录登录失败并返回当前窗口剩余次数。"""
        key = self._make_key(account, client_ip)
        now = time.monotonic()
        with self._lock:
            bucket = self._attempts.get(key)
            if bucket is None:
                bucket = deque()
                self._attempts[key] = bucket
            else:
                self._prune_locked(bucket, now)
            bucket.append(now)
            return max(0, self.max_attempts - len(bucket))

    def record_success(self, account: str, client_ip: str) -> None:
        key = self._make_key(account, client_ip)
        with self._lock:
            self._attempts.pop(key, None)

    def reset_all(self) -> None:
        with self._lock:
            self._attempts.clear()


def extract_client_ip(request: Any) -> str:
    """从 Request 中安全提取来源 IP（依次回退 X-Forwarded-For、client.host、127.0.0.1）。"""
    if request is None:
        return "127.0.0.1"

    headers = getattr(request, "headers", None)
    if headers is not None:
        forwarded_for = headers.get("X-Forwarded-For") or headers.get("x-forwarded-for")
        if forwarded_for:
            first_ip = str(forwarded_for).split(",")[0].strip()
            if first_ip:
                return first_ip

    client = getattr(request, "client", None)
    host = getattr(client, "host", None) if client is not None else None
    if host:
        cleaned = str(host).strip()
        if cleaned:
            return cleaned

    return "127.0.0.1"


login_rate_limiter = LoginRateLimiter()

__all__ = [
    "LoginRateLimiter",
    "extract_client_ip",
    "login_rate_limiter",
]
