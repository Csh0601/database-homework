"""FastAPI 应用入口：中间件、全局触发器异常处理、业务路由挂载与 SPA 静态托管。"""

from __future__ import annotations

import importlib
import json
import logging
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, List

# 保证从项目根目录或 backend/ 启动时包导入路径一致
BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders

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

APP_VERSION = "11.0.0"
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
    expose_headers=["X-DB-Trace-Count", "X-DB-Trace", "X-Process-Time-Ms"],
)

_TRIGGER_NAME_PATTERN = re.compile(
    r"\b(trg_[a-zA-Z0-9_]+|tr_[a-zA-Z0-9_]+|uk_[a-zA-Z0-9_]+)\b",
    re.IGNORECASE,
)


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

        try:
            parsed: Any = json.loads(raw_bytes.decode("utf-8"))
            if isinstance(parsed, dict):
                parsed["_db_trace"] = traces
                return Response(
                    content=json.dumps(parsed, ensure_ascii=False, cls=DBJSONEncoder).encode("utf-8"),
                    status_code=response.status_code,
                    headers=new_headers,
                    media_type="application/json",
                    background=response.background,
                )
            if isinstance(parsed, list) and traces:
                compact_trace = json.dumps(traces, ensure_ascii=True, cls=DBJSONEncoder)
                if len(compact_trace) < 6000:
                    new_headers["X-DB-Trace"] = compact_trace
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
            logger.debug("跳过非 JSON 响应体的 _db_trace 注入 (%s): %s", path, exc)

        return Response(
            content=raw_bytes,
            status_code=response.status_code,
            headers=new_headers,
            media_type=response.media_type or "application/json",
            background=response.background,
        )

    response.headers["X-DB-Trace-Count"] = str(len(traces))
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
    return response


class SecurityHeadersMiddleware:
    """零缓冲 ASGI 中间件，为所有 HTTP 响应附加基础安全头。"""

    _SECURITY_HEADERS = (
        ("X-Content-Type-Options", "nosniff"),
        ("X-Frame-Options", "SAMEORIGIN"),
        ("Referrer-Policy", "strict-origin-when-cross-origin"),
    )

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_security_headers(message: dict) -> None:
            if message.get("type") == "http.response.start":
                headers = MutableHeaders(scope=message)
                for header_name, header_val in self._SECURITY_HEADERS:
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
