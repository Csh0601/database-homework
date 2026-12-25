"""轻量线程安全进程内只读聚合缓存与按班级/全量即时失效器。"""

from __future__ import annotations

import copy
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Dict, Hashable, Optional, Tuple


_IMMUTABLE_SCALARS = (str, int, float, bool, bytes)


def _fast_deep_clone(obj: Any) -> Any:
    """面向 JSON 风格嵌套容器的高速深拷贝（较 copy.deepcopy 快 ~4x），其他类型安全回退。"""
    if obj is None:
        return None
    obj_type = type(obj)
    if obj_type in _IMMUTABLE_SCALARS:
        return obj
    if obj_type is dict:
        return {k: _fast_deep_clone(v) for k, v in obj.items()}
    if obj_type is list:
        return [_fast_deep_clone(v) for v in obj]
    if obj_type is tuple:
        return tuple(_fast_deep_clone(v) for v in obj)
    if obj_type is set:
        return {_fast_deep_clone(v) for v in obj}
    return copy.deepcopy(obj)


@dataclass
class _CacheEntry:
    value: Any
    expires_at: float
    class_id: Optional[int]


class ReadThroughCache:
    """线程安全、带最大条目上限（LRU 淘汰）与短 TTL 的只读聚合缓存。

    特性：
    - 命名空间隔离：内部键为 ``(namespace, key)``；
    - 防污染隔离：写入与读取均返回深拷贝，避免调用方原地修改污染缓存；
    - 精准失效：支持按 ``class_id`` 失效（同时清理 ``class_id=None`` 的跨班全局条目）或全量清空；
    - 内存保护：超过 ``max_entries`` 时先淘汰已过期条目，再按 LRU 淘汰最久未用条目。
    """

    def __init__(self, *, max_entries: int = 256, default_ttl: float = 15.0) -> None:
        self._max_entries = max(1, int(max_entries))
        self._default_ttl = max(0.0, float(default_ttl))
        self._lock = threading.RLock()
        self._store: OrderedDict[Tuple[str, Hashable], _CacheEntry] = OrderedDict()
        self._hits = 0
        self._misses = 0
        self._sets = 0
        self._evictions = 0
        self._invalidations = 0
        self._invalidated_entries = 0

    def _purge_expired_locked(self, now: float) -> int:
        expired_keys = [k for k, entry in self._store.items() if now >= entry.expires_at]
        for k in expired_keys:
            self._store.pop(k, None)
        return len(expired_keys)

    def get(self, namespace: str, key: Hashable) -> Any:
        """读取缓存，命中时返回深拷贝防污染；未命中或已过期返回 None。"""
        composite_key = (str(namespace), key)
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(composite_key)
            if entry is None:
                self._misses += 1
                return None
            if now >= entry.expires_at:
                self._store.pop(composite_key, None)
                self._misses += 1
                return None
            self._store.move_to_end(composite_key)
            self._hits += 1
            cached_value = entry.value
        return _fast_deep_clone(cached_value)

    def set(
        self,
        namespace: str,
        key: Hashable,
        value: Any,
        *,
        ttl: Optional[float] = None,
        class_id: Optional[int] = None,
    ) -> None:
        """写入只读聚合缓存；内部保存深拷贝，按需绑定 class_id 便于精准失效。"""
        effective_ttl = self._default_ttl if ttl is None else float(ttl)
        composite_key = (str(namespace), key)
        if effective_ttl <= 0:
            with self._lock:
                self._store.pop(composite_key, None)
            return

        stored_value = _fast_deep_clone(value)
        normalized_cid = int(class_id) if class_id is not None else None
        now = time.monotonic()
        entry = _CacheEntry(
            value=stored_value,
            expires_at=now + effective_ttl,
            class_id=normalized_cid,
        )

        with self._lock:
            if composite_key in self._store:
                self._store[composite_key] = entry
                self._store.move_to_end(composite_key)
            else:
                if len(self._store) >= self._max_entries:
                    self._purge_expired_locked(now)
                while len(self._store) >= self._max_entries:
                    self._store.popitem(last=False)
                    self._evictions += 1
                self._store[composite_key] = entry
            self._sets += 1

    def invalidate_class(self, class_id: int) -> int:
        """失效指定班级的所有缓存条目（同时清除 class_id=None 的全局跨班缓存）。"""
        target_cid = int(class_id)
        with self._lock:
            keys_to_remove = [
                k
                for k, entry in self._store.items()
                if entry.class_id is None or entry.class_id == target_cid
            ]
            for k in keys_to_remove:
                self._store.pop(k, None)
            removed = len(keys_to_remove)
            self._invalidations += 1
            self._invalidated_entries += removed
            return removed

    def invalidate_namespace(self, namespace: str, class_id: Optional[int] = None) -> int:
        """按命名空间（可选叠加 class_id）定向失效缓存。"""
        ns = str(namespace)
        target_cid = int(class_id) if class_id is not None else None
        with self._lock:
            keys_to_remove = [
                k
                for k, entry in self._store.items()
                if k[0] == ns and (target_cid is None or entry.class_id is None or entry.class_id == target_cid)
            ]
            for k in keys_to_remove:
                self._store.pop(k, None)
            removed = len(keys_to_remove)
            self._invalidations += 1
            self._invalidated_entries += removed
            return removed

    def invalidate_all(self) -> int:
        """立即清空全部只读聚合缓存条目。"""
        with self._lock:
            removed = len(self._store)
            self._store.clear()
            self._invalidations += 1
            self._invalidated_entries += removed
            return removed

    def get_stats(self) -> Dict[str, Any]:
        """导出线程安全的缓存命中与容量统计。"""
        now = time.monotonic()
        with self._lock:
            self._purge_expired_locked(now)
            total_lookups = self._hits + self._misses
            hit_rate_pct = round((self._hits * 100.0) / total_lookups, 2) if total_lookups > 0 else 0.0
            ns_counts: Dict[str, int] = {}
            for ns, _ in self._store.keys():
                ns_counts[ns] = ns_counts.get(ns, 0) + 1
            return {
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate_pct": hit_rate_pct,
                "sets": self._sets,
                "evictions": self._evictions,
                "invalidations": self._invalidations,
                "invalidated_entries": self._invalidated_entries,
                "current_entries": len(self._store),
                "max_entries": self._max_entries,
                "default_ttl_seconds": self._default_ttl,
                "namespaces": ns_counts,
            }


read_cache = ReadThroughCache(max_entries=256, default_ttl=15.0)


def invalidate_class_read_caches(class_id: Optional[int] = None) -> int:
    """快捷失效进程内只读聚合缓存：传入 class_id 时按班精准清理，未传时全量清空。"""
    if class_id is None:
        return read_cache.invalidate_all()
    return read_cache.invalidate_class(int(class_id))


def get_read_cache_stats() -> Dict[str, Any]:
    """获取全局只读聚合缓存实时命中统计。"""
    return read_cache.get_stats()
