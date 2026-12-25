"""FastAPI 应用入口：中间件、全局触发器异常处理、业务路由挂载与 SPA 静态托管。"""

from __future__ import annotations

import importlib
import json
import logging
import os
import re
import secrets
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# 保证从项目根目录或 backend/ 启动时包导入路径一致
BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import Headers, MutableHeaders

from backend import db as db_module
from backend.db import (
    DBJSONEncoder,
    DatabaseTriggerError,
    get_current_traces,
    init_sql_trace,
    load_project_env,
    query_one,
)
from backend.routers import dashboard_auth

load_project_env()

logger = logging.getLogger("szu_ieee.backend")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

APP_VERSION = "12.0.0"
APP_SERVICE_NAME = "SZU School of AI × BDSC IEEE Honors Class Affairs & Activity Platform"
APP_HOST = os.environ.get("APP_HOST", "127.0.0.1").strip() or "127.0.0.1"
APP_PORT = int(os.environ.get("APP_PORT") or "8000")


def _parse_cors_origins(raw: str) -> List[str]:
    items = [item.strip() for item in (raw or "").split(",") if item.strip()]
    return items or ["*"]


CORS_ORIGINS: List[str] = _parse_cors_origins(os.environ.get("CORS_ORIGINS", "*"))

app = FastAPI(
    title=APP_SERVICE_NAME,
    description=(
        "深圳大学人工智能学院 × 大数据系统计算技术国家工程实验室（BDSC）IEEE 荣誉班（2024–2026 三届）"
        "班级事务与活动管理平台后端服务 · 内置 MySQL 8.0 视图 / 存储过程 / 存储函数 / 触发器强约束实时透视追踪引擎"
    ),
    version=APP_VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-DB-Trace-Count", "X-DB-Trace", "X-Process-Time-Ms", "X-Request-Id"],
)

_TRIGGER_NAME_PATTERN = re.compile(
    r"\b(trg_[a-zA-Z0-9_]+|tr_[a-zA-Z0-9_]+|uk_[a-zA-Z0-9_]+)\b",
    re.IGNORECASE,
)
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9-]{1,64}$")
_CSP_EXEMPT_PATHS = frozenset({"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"})
_APP_CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)
_STATIC_SECURITY_HEADERS: Tuple[Tuple[str, str], ...] = (
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "strict-origin-when-cross-origin"),
    ("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()"),
)
_HSTS_HEADER_VALUE = "max-age=31536000; includeSubDomains"


def _resolve_request_id(raw_value: Optional[str]) -> str:
    """校验外部 X-Request-Id（仅允许安全字母数字短横线 <= 64 字符），否则生成 16 位 hex ID。"""
    candidate = (raw_value or "").strip()
    if candidate and _REQUEST_ID_RE.fullmatch(candidate):
        return candidate
    return secrets.token_hex(8)


def _is_https_request(*, scheme: Optional[str], forwarded_proto: Optional[str]) -> bool:
    if (scheme or "").strip().lower() == "https":
        return True
    if forwarded_proto:
        first_proto = str(forwarded_proto).split(",")[0].strip().lower()
        if first_proto == "https":
            return True
    return False


def _should_apply_csp(path: str) -> bool:
    normalized = path or "/"
    if normalized in _CSP_EXEMPT_PATHS:
        return False
    if normalized.startswith("/docs/") or normalized.startswith("/redoc/"):
        return False
    return True


def _build_security_headers(
    path: str,
    *,
    is_https: bool,
    request_id: str,
) -> List[Tuple[str, str]]:
    headers_list: List[Tuple[str, str]] = [
        ("X-Request-Id", request_id),
        *_STATIC_SECURITY_HEADERS,
    ]
    if _should_apply_csp(path):
        headers_list.append(("Content-Security-Policy", _APP_CSP_POLICY))
    if is_https:
        headers_list.append(("Strict-Transport-Security", _HSTS_HEADER_VALUE))
    return headers_list


@app.exception_handler(DatabaseTriggerError)
async def database_trigger_exception_handler(
    request: Request,
    exc: DatabaseTriggerError,
) -> JSONResponse:
    """将 MySQL 1644 (SIGNAL SQLSTATE '45000') 转为结构化 HTTP 400 响应并附带 _db_trace。"""
    traces = get_current_traces()
    trig_match = _TRIGGER_NAME_PATTERN.search(f"{exc.message} {exc.sql}")
    inferred_from_trace = next(
        (t.get("trigger_name") for t in reversed(traces) if t.get("trigger_name")),
        None,
    )
    trigger_name = trig_match.group(1) if trig_match else inferred_from_trace
    return JSONResponse(
        status_code=400,
        content={
            "detail": exc.message,
            "message": exc.message,
            "trigger_blocked": True,
            "sqlstate": "45000",
            "trigger_name": trigger_name,
            "engine": "MySQL 8.0 Trigger / Constraint",
            "_db_trace": traces,
        },
        headers={"X-DB-Trace-Count": str(len(traces))},
    )


@app.exception_handler(Exception)
async def global_unhandled_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """全局未捕获异常安全兜底：服务端记录带 request_id 与路径的完整堆栈，客户端仅返安全脱敏 JSON。"""
    req_id = getattr(request.state, "request_id", None) or _resolve_request_id(
        request.headers.get("x-request-id")
    )
    path = request.url.path or ""
    method = request.method or "UNKNOWN"
    logger.exception(
        "未捕获服务端异常 [request_id=%s] %s %s",
        req_id,
        method,
        path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    is_https = _is_https_request(
        scheme=request.url.scheme,
        forwarded_proto=request.headers.get("x-forwarded-proto"),
    )
    resp_headers = dict(_build_security_headers(path, is_https=is_https, request_id=req_id))
    return JSONResponse(
        status_code=500,
        content={
            "detail": "服务暂时繁忙，请稍后重试",
            "request_id": req_id,
        },
        headers=resp_headers,
    )


def _inject_db_trace_bytes(
    raw_bytes: bytes,
    traces: List[dict],
) -> tuple[bytes, str | None]:
    """零反序列化向 JSON 对象响应体尾部拼接 `_db_trace`，非对象或已含该键时安全回退。"""
    stripped = raw_bytes.strip()
    if (
        stripped.startswith(b"{")
        and stripped.endswith(b"}")
        and b'"_db_trace"' not in stripped
    ):
        trace_bytes = json.dumps(
            traces,
            ensure_ascii=False,
            separators=(",", ":"),
            cls=DBJSONEncoder,
        ).encode("utf-8")
        if not stripped[1:-1].strip():
            return b'{"_db_trace":' + trace_bytes + b"}", None
        return b"".join((memoryview(stripped)[:-1], b',"_db_trace":', trace_bytes, b"}")), None

    parsed: Any = json.loads(raw_bytes.decode("utf-8"))
    if isinstance(parsed, dict):
        parsed["_db_trace"] = traces
        return (
            json.dumps(
                parsed,
                ensure_ascii=False,
                separators=(",", ":"),
                cls=DBJSONEncoder,
            ).encode("utf-8"),
            None,
        )
    if isinstance(parsed, list) and traces:
        compact_trace = json.dumps(traces, ensure_ascii=True, cls=DBJSONEncoder)
        if len(compact_trace) < 6000:
            return raw_bytes, compact_trace
    return raw_bytes, None


@app.middleware("http")
async def db_trace_injection_middleware(request: Request, call_next) -> Response:
    """初始化请求级 SQL 追踪，并为 /api/* JSON 响应自动注入 _db_trace。"""
    init_sql_trace()
    t0 = time.perf_counter()

    response: Response = await call_next(request)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    traces = get_current_traces()

    path = request.url.path or ""
    content_type = (response.headers.get("content-type") or "").lower()

    if (
        path.startswith("/api/")
        and "application/json" in content_type
        and path not in {"/api/openapi.json"}
    ):
        raw_bytes = b"".join([chunk async for chunk in response.body_iterator])
        new_headers = {k: v for k, v in response.headers.items() if k.lower() != "content-length"}
        new_headers["X-DB-Trace-Count"] = str(len(traces))
        new_headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"

        out_bytes = raw_bytes
        try:
            out_bytes, trace_header = _inject_db_trace_bytes(raw_bytes, traces)
            if trace_header is not None:
                new_headers["X-DB-Trace"] = trace_header
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
            logger.debug("跳过非 JSON 响应体的 _db_trace 注入 (%s): %s", path, exc)

        new_headers["Content-Length"] = str(len(out_bytes))
        return Response(
            content=out_bytes,
            status_code=response.status_code,
            headers=new_headers,
            media_type=response.media_type or "application/json",
            background=response.background,
        )

    response.headers["X-DB-Trace-Count"] = str(len(traces))
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
    return response


class SecurityHeadersMiddleware:
    """零缓冲 ASGI 中间件：全链路 X-Request-Id 追踪与企业级 HTTP 安全响应头注入。"""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        req_headers = Headers(scope=scope)
        request_id = _resolve_request_id(req_headers.get("x-request-id"))
        state = scope.setdefault("state", {})
        if isinstance(state, dict):
            state["request_id"] = request_id

        path = str(scope.get("path") or "")
        is_https = _is_https_request(
            scheme=scope.get("scheme"),
            forwarded_proto=req_headers.get("x-forwarded-proto"),
        )
        headers_to_apply = _build_security_headers(
            path,
            is_https=is_https,
            request_id=request_id,
        )

        async def send_with_security_headers(message: dict) -> None:
            if message.get("type") == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Request-Id"] = request_id
                for header_name, header_val in headers_to_apply:
                    if header_name != "X-Request-Id":
                        headers.setdefault(header_name, header_val)
            await send(message)

        await self.app(scope, receive, send_with_security_headers)


app.add_middleware(SecurityHeadersMiddleware)

MOUNTED_ROUTERS: List[str] = []


def _mount_router_module(module_obj: Any, name: str) -> None:
    router_obj = getattr(module_obj, "router", None)
    if router_obj is None:
        logger.warning("路由模块 %s 未导出 `router` 对象，已跳过", name)
        return

    route_paths = [getattr(r, "path", "") for r in getattr(router_obj, "routes", [])]
    if any(p == "/api" or p.startswith("/api/") for p in route_paths):
        app.include_router(router_obj)
    else:
        app.include_router(router_obj, prefix="/api")
    MOUNTED_ROUTERS.append(name)
    logger.info("已成功挂载路由模块: %s", name)


_mount_router_module(dashboard_auth, "dashboard_auth")

OPTIONAL_BUSINESS_ROUTERS = (
    "activities_checkin",
    "finance_budget",
    "affairs_governance",
    "chronicle_dossier",
    "mentor_guidance",
    "kernel_lab",
)

for _router_name in OPTIONAL_BUSINESS_ROUTERS:
    if not (BACKEND_DIR / "routers" / f"{_router_name}.py").is_file():
        logger.info("业务路由文件 %s.py 尚未生成，跳过挂载", _router_name)
        continue
    try:
        _mount_router_module(importlib.import_module(f"backend.routers.{_router_name}"), _router_name)
    except Exception as _exc:
        logger.exception("加载业务路由模块 %s 时发生异常: %s", _router_name, _exc)


@app.get("/api/health", tags=["System"])
def health_check() -> dict:
    """服务存活与 MySQL 8.0 连通性及对象数量自检。"""
    mysql_online = False
    tables = views = functions = 0

    try:
        meta = query_one(
            """
            SELECT
                1 AS mysql_ping,
                (SELECT COUNT(*)
                   FROM information_schema.TABLES
                  WHERE TABLE_SCHEMA = DATABASE()
                    AND TABLE_TYPE = 'BASE TABLE') AS tables_count,
                (SELECT COUNT(*)
                   FROM information_schema.VIEWS
                  WHERE TABLE_SCHEMA = DATABASE()) AS views_count,
                (SELECT COUNT(*)
                   FROM information_schema.ROUTINES
                  WHERE ROUTINE_SCHEMA = DATABASE()
                    AND ROUTINE_TYPE = 'FUNCTION') AS functions_count
            """,
            tag="生产健康检查：探测 MySQL 8.0 连通性与表/视图/函数计数",
        )
        if meta is not None:
            mysql_online = True
            tables = int(meta.get("tables_count") or 0)
            views = int(meta.get("views_count") or 0)
            functions = int(meta.get("functions_count") or 0)
    except Exception as exc:
        logger.warning("健康检查探测 MySQL 失败 (%s)", type(exc).__name__)

    return {
        "status": "ok" if mysql_online else "degraded",
        "version": APP_VERSION,
        "mysql_online": mysql_online,
        "tables": tables,
        "views": views,
        "functions": functions,
        "service": APP_SERVICE_NAME,
        "mounted_routers": MOUNTED_ROUTERS,
        "db_inspector_enabled": True,
    }


def _collect_cache_metrics() -> Optional[Dict[str, Any]]:
    """安全采集只读聚合缓存实时运维指标，不可用或失败时静默略过。"""
    try:
        from backend.services.cache_invalidator import get_read_cache_stats
    except ImportError:
        try:
            from services.cache_invalidator import get_read_cache_stats  # type: ignore[import-not-found]
        except Exception:
            return None
    except Exception as exc:
        logger.warning("就绪探针导入读缓存指标模块失败 (%s)", type(exc).__name__)
        return None

    try:
        raw_stats = get_read_cache_stats()
        if not isinstance(raw_stats, dict):
            return None
        stats = dict(raw_stats)
        if "entries" not in stats and "current_entries" in stats:
            stats["entries"] = stats["current_entries"]
        return stats
    except Exception as exc:
        logger.warning("就绪探针采集读缓存指标失败 (%s)", type(exc).__name__)
        return None


@app.get("/api/health/ready", tags=["System"])
def readiness_probe() -> JSONResponse:
    """标准 K8s/工业运维就绪探针：校验 MySQL 连通性与核心基表可读性，不可达返回 HTTP 503。"""
    db_metrics: Optional[Dict[str, Any]] = None
    metrics_fn = getattr(db_module, "get_db_runtime_metrics", None)
    if callable(metrics_fn):
        try:
            raw_metrics = metrics_fn()
            if isinstance(raw_metrics, dict):
                db_metrics = raw_metrics
        except Exception as metrics_exc:
            logger.warning("就绪探针采集数据库运行指标失败 (%s)", type(metrics_exc).__name__)

    cache_metrics = _collect_cache_metrics()

    try:
        probe = query_one(
            """
            SELECT
                1 AS mysql_ping,
                (SELECT COUNT(*) FROM class_info) AS class_count,
                (SELECT COUNT(*) FROM student) AS student_count,
                (SELECT COUNT(*) FROM teacher) AS teacher_count
            """,
            tag="K8s 就绪探针：校验 MySQL 连通性与核心基表可读性",
        )
        if not probe or int(probe.get("mysql_ping") or 0) != 1:
            raise RuntimeError("MySQL readiness ping returned empty result")

        payload: Dict[str, Any] = {
            "status": "ready",
            "version": APP_VERSION,
            "service": APP_SERVICE_NAME,
            "checks": {
                "mysql": "ok",
                "core_tables": {
                    "class_info": int(probe.get("class_count") or 0),
                    "student": int(probe.get("student_count") or 0),
                    "teacher": int(probe.get("teacher_count") or 0),
                },
            },
        }
        if db_metrics is not None:
            payload["db_metrics"] = db_metrics
        if cache_metrics is not None:
            payload["cache_metrics"] = cache_metrics
        return JSONResponse(status_code=200, content=payload)
    except Exception as exc:
        logger.warning("就绪探针检测数据库失败 (%s)", type(exc).__name__)
        fail_payload: Dict[str, Any] = {
            "status": "not_ready",
            "version": APP_VERSION,
            "service": APP_SERVICE_NAME,
            "detail": "数据库暂不可达，服务未就绪",
            "checks": {
                "mysql": "unavailable",
            },
        }
        if db_metrics is not None:
            fail_payload["db_metrics"] = db_metrics
        if cache_metrics is not None:
            fail_payload["cache_metrics"] = cache_metrics
        return JSONResponse(status_code=503, content=fail_payload)


# 静态前端 SPA 托管置于末尾，避免遮蔽 /api/*
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"

if FRONTEND_DIST_DIR.is_dir() and (FRONTEND_DIST_DIR / "index.html").is_file():
    _assets_dir = FRONTEND_DIST_DIR / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa_frontend(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail=f"未找到 API 接口: /{full_path}")

        if full_path:
            dist_root = FRONTEND_DIST_DIR.resolve()
            candidate = (dist_root / full_path).resolve()
            if candidate.is_relative_to(dist_root) and candidate.is_file():
                return FileResponse(str(candidate))

        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))


if __name__ == "__main__":
    import uvicorn

    _reload = os.environ.get("APP_RELOAD", "true").strip().lower() in {"1", "true", "yes", "on"}
    uvicorn.run("backend.main:app", host=APP_HOST, port=APP_PORT, reload=_reload)
