"""基于滑动窗口的线程安全限流器（登录防爆破 + 通用接口多维度限流）。"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from typing import Any, Callable, Deque, Dict, Optional, Tuple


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


class EndpointRateLimiter:
    """通用线程安全滑动窗口限流器，支持按 (bucket, key) 维度限流并惰性回收过期桶防内存泄漏。"""

    def __init__(
        self,
        *,
        gc_interval_sec: float = 60.0,
        gc_threshold: int = 1024,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if gc_interval_sec <= 0:
            raise ValueError("gc_interval_sec must be > 0")
        if gc_threshold < 1:
            raise ValueError("gc_threshold must be >= 1")
        self._lock = threading.Lock()
        # (bucket, key) -> (timestamps_deque, window_sec)
        self._entries: Dict[Tuple[str, str], Tuple[Deque[float], int]] = {}
        self._gc_interval_sec = float(gc_interval_sec)
        self._gc_threshold = int(gc_threshold)
        self._clock = clock
        self._last_gc_at: float = self._clock()
        self._ops_since_gc: int = 0

    @staticmethod
    def _make_key(bucket: str, key: str) -> Tuple[str, str]:
        norm_bucket = (bucket or "default").strip().lower() or "default"
        norm_key = (key or "anonymous").strip().lower() or "anonymous"
        return norm_bucket, norm_key

    @staticmethod
    def _prune_deque(dq: Deque[float], now: float, window_sec: int) -> None:
        cutoff = now - window_sec
        while dq and dq[0] <= cutoff:
            dq.popleft()

    def _gc_locked(self, now: float) -> int:
        purged = 0
        for composite_key, (dq, entry_window) in list(self._entries.items()):
            self._prune_deque(dq, now, entry_window)
            if not dq:
                self._entries.pop(composite_key, None)
                purged += 1
        self._last_gc_at = now
        self._ops_since_gc = 0
        return purged

    def check_and_hit(
        self,
        bucket: str,
        key: str,
        limit: int,
        window_sec: int,
    ) -> Tuple[bool, int]:
        """校验并记录一次请求命中：允许返回 (True, 0)，超限返回 (False, retry_after_seconds)。"""
        if limit < 1:
            raise ValueError("limit must be >= 1")
        if window_sec < 1:
            raise ValueError("window_sec must be >= 1")

        limit_int = int(limit)
        window_int = int(window_sec)
        composite_key = self._make_key(bucket, key)
        now = self._clock()

        with self._lock:
            self._ops_since_gc += 1
            if (
                (now - self._last_gc_at) >= self._gc_interval_sec
                or (self._ops_since_gc >= 256 and len(self._entries) > self._gc_threshold)
            ):
                self._gc_locked(now)

            entry = self._entries.get(composite_key)
            if entry is None:
                dq: Deque[float] = deque([now])
                self._entries[composite_key] = (dq, window_int)
                return True, 0

            dq, _ = entry
            self._prune_deque(dq, now, window_int)
            if len(dq) >= limit_int:
                remaining = window_int - (now - dq[0])
                self._entries[composite_key] = (dq, window_int)
                return False, max(1, int(math.ceil(remaining)))

            dq.append(now)
            self._entries[composite_key] = (dq, window_int)
            return True, 0

    def cleanup_expired(self) -> int:
        """主动清理全部已过期桶，返回清理的桶数量。"""
        now = self._clock()
        with self._lock:
            return self._gc_locked(now)

    def bucket_count(self) -> int:
        with self._lock:
            return len(self._entries)

    def reset(self, bucket: Optional[str] = None, key: Optional[str] = None) -> None:
        with self._lock:
            if bucket is None and key is None:
                self._entries.clear()
                return
            if bucket is not None and key is not None:
                self._entries.pop(self._make_key(bucket, key), None)
                return
            norm_bucket = (bucket or "").strip().lower()
            for composite_key in list(self._entries.keys()):
                if composite_key[0] == norm_bucket:
                    self._entries.pop(composite_key, None)

    def reset_all(self) -> None:
        with self._lock:
            self._entries.clear()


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
api_rate_limiter = EndpointRateLimiter()

__all__ = [
    "EndpointRateLimiter",
    "LoginRateLimiter",
    "api_rate_limiter",
    "extract_client_ip",
    "login_rate_limiter",
]
