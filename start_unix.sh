#!/usr/bin/env bash
# ==============================================================================
# 深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台 (v12.0.0)
# macOS / Linux / WSL 跨平台一键启动脚本 (严格 LF 行尾)
#
# 用法:
#   ./start_unix.sh [--no-venv] [--use-venv] [--init-db] [--skip-db-init]
#                   [--rebuild-frontend] [--no-browser] [--host HOST] [--port PORT]
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

NO_VENV=0
USE_VENV=0
INIT_DB=0
SKIP_DB_INIT=0
REBUILD_FRONTEND=0
NO_BROWSER=0
BIND_HOST=""
BIND_PORT=""

usage() {
    cat <<'EOF'
Usage: ./start_unix.sh [OPTIONS]

Options:
  --no-venv            Use system Python directly instead of .venv
  --use-venv           Force creating and using .venv even if global deps exist
  --init-db            Force re-initialize database via scripts/init_database.py
  --skip-db-init       Skip automatic database initialization check
  --rebuild-frontend   Rebuild frontend/dist via npm even if dist already exists
  --no-browser         Do not attempt to open browser automatically
  --host <HOST>        Override APP_HOST (default: from .env or 127.0.0.1)
  --port <PORT>        Override APP_PORT (default: from .env or 8000)
  -h, --help           Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --no-venv)          NO_VENV=1; shift ;;
        --use-venv)         USE_VENV=1; shift ;;
        --init-db)          INIT_DB=1; shift ;;
        --skip-db-init)     SKIP_DB_INIT=1; shift ;;
        --rebuild-frontend) REBUILD_FRONTEND=1; shift ;;
        --no-browser)       NO_BROWSER=1; shift ;;
        --host)             BIND_HOST="${2:-}"; shift 2 ;;
        --port)             BIND_PORT="${2:-}"; shift 2 ;;
        -h|--help)          usage; exit 0 ;;
        *)
            echo "[FAIL] Unknown option: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

# 终端着色（非 TTY 自动降级）
if [[ -t 1 ]]; then
    C_RESET='\033[0m'
    C_CYAN='\033[0;36m'
    C_GREEN='\033[0;32m'
    C_YELLOW='\033[1;33m'
    C_RED='\033[0;31m'
    C_BOLD='\033[1m'
else
    C_RESET='' C_CYAN='' C_GREEN='' C_YELLOW='' C_RED='' C_BOLD=''
fi

log_step() { printf "${C_CYAN}[%s] %s${C_RESET}\n" "$1" "$2"; }
log_ok()   { printf "      ${C_GREEN}[OK]${C_RESET}   %s\n" "$1"; }
log_info() { printf "      [INFO] %s\n" "$1"; }
log_warn() { printf "      ${C_YELLOW}[WARN]${C_RESET} %s\n" "$1"; }
log_err()  { printf "      ${C_RED}[FAIL]${C_RESET} %s\n" "$1" >&2; }

print_banner() {
    printf "${C_CYAN}============================================================================${C_RESET}\n"
    printf "${C_BOLD}  深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台${C_RESET}\n"
    printf "  SZU School of AI x BDSC · IEEE Honors Class Affairs Platform (v12.0.0)\n"
    printf "  MySQL 8.0 InnoDB · 26 表 / 23,689 行 / 27 复合 + 5 全文索引 / 848 CDC 链\n"
    printf "${C_CYAN}============================================================================${C_RESET}\n\n"
}

find_base_python() {
    local cand
    for cand in python3 python; do
        if command -v "$cand" >/dev/null 2>&1; then
            if "$cand" -c 'import sys; sys.exit(0 if (sys.version_info.major == 3 and sys.version_info.minor >= 9) else 1)' >/dev/null 2>&1; then
                command -v "$cand"
                return 0
            fi
        fi
    done
    return 1
}

deps_ready() {
    local py="$1"
    "$py" -c 'import fastapi, uvicorn, pymysql, jwt, pydantic, cryptography, dotenv' >/dev/null 2>&1
}

compute_req_sig() {
    local py="$1"
    "$py" - "$SCRIPT_DIR" <<'PYEOF'
import hashlib
import sys
from pathlib import Path

root = Path(sys.argv[1])
parts = []
for rel in ("requirements.txt", "backend/requirements.txt"):
    p = root / rel
    if p.is_file():
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        parts.append(f"{rel}={digest}")
print(";".join(parts))
PYEOF
}

print_access_summary() {
    local access_url="$1"
    local listen_host="$2"
    local listen_port="$3"
    printf "\n${C_GREEN}============================================================================${C_RESET}\n"
    printf "${C_BOLD}  v12.0.0 服务访问入口与 4 类演示账号速查（统一初始测试密码：123456）${C_RESET}\n"
    printf "  数据底座：26 表 / 23,689 行 / 27 复合 + 5 全文索引 / 848 CDC 链\n"
    printf "----------------------------------------------------------------------------\n"
    printf "  平台首页       : ${C_CYAN}%s${C_RESET}\n" "$access_url"
    printf "  Swagger 文档   : ${C_CYAN}%s/docs${C_RESET}\n" "$access_url"
    printf "  就绪探针接口   : ${C_CYAN}%s/api/health/ready${C_RESET}\n" "$access_url"
    printf "  存活自检接口   : ${C_CYAN}%s/api/health${C_RESET}\n" "$access_url"
    if [[ "$listen_host" == "0.0.0.0" || "$listen_host" == "::" ]]; then
        printf "  监听地址       : %s:%s（已对局域网开放）\n" "$listen_host" "$listen_port"
    fi
    printf "----------------------------------------------------------------------------\n"
    printf "  [1] 普通学生         : 2024150065  (许明川 · 2024级学生)             / 123456\n"
    printf "  [2] 班委干部         : 2024401016  (顾景行 · 2024级班长)             / 123456\n"
    printf "                         2025681126  (林书瑶 · 2025级班长)             / 123456\n"
    printf "  [3] 专职辅导员       : T2024001    (陆承安 · 跨三届统筹)             / 123456\n"
    printf "  [4] 学业导师         : T2024007    (程砚秋 · 跨三届指导学生视图)     / 123456\n"
    printf "${C_GREEN}============================================================================${C_RESET}\n\n"
}

probe_service_ready() {
    local py="$1"
    local ready_url="$2"
    local health_url="$3"
    "$py" - "$ready_url" "$health_url" <<'PYEOF'
import json
import sys
import urllib.request

ready_url, health_url = sys.argv[1], sys.argv[2]

try:
    with urllib.request.urlopen(ready_url, timeout=2) as resp:
        if resp.status == 200:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            if data.get("status") == "ready":
                sys.exit(0)
except Exception:
    pass

try:
    with urllib.request.urlopen(health_url, timeout=2) as resp:
        body = resp.read().decode("utf-8", errors="ignore")
        if resp.status == 200 and "mysql_online" in body:
            sys.exit(0)
except Exception:
    pass

sys.exit(1)
PYEOF
}

open_browser_if_possible() {
    local url="$1"
    if [[ "$(uname -s)" == "Darwin" ]] && command -v open >/dev/null 2>&1; then
        open "$url" >/dev/null 2>&1 || true
    elif [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]] && command -v xdg-open >/dev/null 2>&1; then
        xdg-open "$url" >/dev/null 2>&1 || true
    fi
}

# ==============================================================================
# 主流程开始
# ==============================================================================
print_banner

# ------------------------------------------------------------------------------
# Step 1: 检查 Python 3 与依赖环境
# ------------------------------------------------------------------------------
log_step "1/5" "检查 Python 3 与依赖环境..."
if ! BASE_PY="$(find_base_python)"; then
    log_err "未检测到 Python 3.9+（推荐 Python 3.10+）。请先安装 Python 3。"
    exit 1
fi
PY_VER="$("$BASE_PY" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")')"
log_ok "检测到系统 Python $PY_VER ($BASE_PY)"

REQ_FILE=""
if [[ -f "$SCRIPT_DIR/requirements.txt" ]]; then
    REQ_FILE="$SCRIPT_DIR/requirements.txt"
elif [[ -f "$SCRIPT_DIR/backend/requirements.txt" ]]; then
    REQ_FILE="$SCRIPT_DIR/backend/requirements.txt"
fi

VENV_DIR="$SCRIPT_DIR/.venv"
VENV_PY="$VENV_DIR/bin/python"
DEPS_STAMP="$VENV_DIR/.deps_sha256"
PYTHON_BIN="$BASE_PY"

if [[ "$NO_VENV" -eq 1 ]]; then
    log_info "已启用 --no-venv，将直接使用当前 Python 环境。"
    if ! deps_ready "$PYTHON_BIN"; then
        if [[ -z "$REQ_FILE" ]]; then
            log_err "缺少运行依赖且未找到 requirements.txt。"
            exit 1
        fi
        log_info "检测到缺失依赖，正在安装 $(basename "$REQ_FILE") ..."
        "$PYTHON_BIN" -m pip install -r "$REQ_FILE"
    fi
    log_ok "当前 Python 依赖就绪。"
elif [[ -x "$VENV_PY" ]]; then
    PYTHON_BIN="$VENV_PY"
    log_ok "复用项目虚拟环境 .venv ($PYTHON_BIN)"
    if [[ -n "$REQ_FILE" ]]; then
        CUR_SIG="$(compute_req_sig "$PYTHON_BIN")"
        OLD_SIG=""
        [[ -f "$DEPS_STAMP" ]] && OLD_SIG="$(cat "$DEPS_STAMP" 2>/dev/null || true)"
        if [[ "$CUR_SIG" != "$OLD_SIG" ]] || ! deps_ready "$PYTHON_BIN"; then
            log_info "正在同步 .venv 依赖 ($REQ_FILE)..."
            "$PYTHON_BIN" -m pip install -r "$REQ_FILE"
            printf "%s" "$CUR_SIG" > "$DEPS_STAMP"
        fi
    fi
    log_ok ".venv 依赖就绪。"
elif [[ "$USE_VENV" -eq 0 ]] && deps_ready "$PYTHON_BIN"; then
    log_ok "当前 Python 环境已安装全部必需依赖，直接兼容复用（如需隔离虚拟环境可加 --use-venv）。"
else
    log_info "正在创建独立虚拟环境 .venv ..."
    "$BASE_PY" -m venv "$VENV_DIR"
    PYTHON_BIN="$VENV_PY"
    if [[ -n "$REQ_FILE" ]]; then
        log_info "正在安装 Python 依赖 ($REQ_FILE)..."
        "$PYTHON_BIN" -m pip install --upgrade pip >/dev/null 2>&1 || true
        "$PYTHON_BIN" -m pip install -r "$REQ_FILE"
        compute_req_sig "$PYTHON_BIN" > "$DEPS_STAMP"
    fi
    log_ok "已创建并初始化虚拟环境 .venv。"
fi
printf "\n"

# ------------------------------------------------------------------------------
# Step 2: 检查 .env 配置并解析运行参数（兼容零配置）
# ------------------------------------------------------------------------------
log_step "2/5" "检查环境配置 (.env)..."
if [[ ! -f "$SCRIPT_DIR/.env" && ! -f "$SCRIPT_DIR/backend/.env" ]]; then
    if [[ -f "$SCRIPT_DIR/.env.example" ]]; then
        cp "$SCRIPT_DIR/.env.example" "$SCRIPT_DIR/.env"
        log_warn "未找到 .env，已自动从 .env.example 生成默认配置文件：.env"
        log_warn "若本机 MySQL 8.0 设置了非空密码，请编辑 .env 中的 DB_PASSWORD 后重新运行。"
    else
        log_info "未找到 .env（也无 .env.example），将使用零配置默认参数（127.0.0.1:3306 / root / 空密码 / class_affairs_db）。"
    fi
else
    FOUND_ENVS=""
    [[ -f "$SCRIPT_DIR/.env" ]] && FOUND_ENVS=".env"
    [[ -f "$SCRIPT_DIR/backend/.env" ]] && FOUND_ENVS="${FOUND_ENVS:+$FOUND_ENVS, }backend/.env"
    log_ok "已检测到环境配置文件：$FOUND_ENVS"
fi

APP_META="$("$PYTHON_BIN" - <<'PYEOF'
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from backend.db import load_project_env

load_project_env(force=True)
host = (os.environ.get("APP_HOST") or "127.0.0.1").strip() or "127.0.0.1"
port = (os.environ.get("APP_PORT") or "8000").strip() or "8000"
print(f"{host}|{port}")
PYEOF
)"

APP_HOST="${BIND_HOST:-${APP_META%%|*}}"
APP_PORT="${BIND_PORT:-${APP_META##*|}}"
DISPLAY_HOST="$APP_HOST"
if [[ "$DISPLAY_HOST" == "0.0.0.0" || "$DISPLAY_HOST" == "::" ]]; then
    DISPLAY_HOST="127.0.0.1"
fi
ACCESS_URL="http://${DISPLAY_HOST}:${APP_PORT}"
READY_URL="${ACCESS_URL}/api/health/ready"
HEALTH_URL="${ACCESS_URL}/api/health"
printf "\n"

# ------------------------------------------------------------------------------
# Step 3: 探测 MySQL 8.0 连通性并按需自动初始化数据库
# ------------------------------------------------------------------------------
log_step "3/5" "探测 MySQL 8.0 连通性与数据库状态..."

PROBE_LINE="$("$PYTHON_BIN" - <<'PYEOF'
import sys
from pathlib import Path
import pymysql

sys.path.insert(0, str(Path.cwd()))
from backend.db import get_db_config, load_project_env

load_project_env(force=True)
cfg = get_db_config()
host = cfg["host"]
port = int(cfg["port"])
user = cfg["user"]
password = cfg["password"]
db_name = cfg["database"]
charset = cfg.get("charset", "utf8mb4")

try:
    conn = pymysql.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        charset=charset,
        connect_timeout=5,
        read_timeout=5,
    )
except Exception as exc:
    msg = str(exc).replace("\r", " ").replace("\n", " ")
    print(f"CONN_ERR|{host}|{port}|{user}|{db_name}|{msg}")
    sys.exit(0)

try:
    with conn.cursor() as cur:
        cur.execute("SHOW DATABASES LIKE %s", (db_name,))
        if not cur.fetchone():
            print(f"NEED_INIT|{host}|{port}|{user}|{db_name}|0|0")
            sys.exit(0)
        cur.execute(
            "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=%s AND TABLE_TYPE='BASE TABLE'",
            (db_name,),
        )
        tables = int(cur.fetchone()[0] or 0)
        students = 0
        if tables >= 26:
            try:
                cur.execute(f"SELECT COUNT(*) FROM `{db_name}`.`student`")
                students = int(cur.fetchone()[0] or 0)
            except Exception:
                students = 0
        if tables >= 26 and students > 0:
            print(f"OK_READY|{host}|{port}|{user}|{db_name}|{tables}|{students}")
        else:
            print(f"NEED_INIT|{host}|{port}|{user}|{db_name}|{tables}|{students}")
finally:
    conn.close()
PYEOF
)"

IFS='|' read -r DB_STATE DB_HOST DB_PORT DB_USER DB_NAME DB_TABLES DB_STUDENTS <<< "$PROBE_LINE"

if [[ "$DB_STATE" == "CONN_ERR" ]]; then
    log_err "无法连接到 MySQL (${DB_USER}@${DB_HOST}:${DB_PORT})：${DB_TABLES}"
    log_info "排查建议："
    log_info "  1) 启动 MySQL 8.0 服务（macOS: brew services start mysql；Linux: sudo systemctl start mysql）；"
    log_info "  2) 核对项目根目录 .env 中的 DB_HOST / DB_PORT / DB_USER / DB_PASSWORD；"
    log_info "  3) 如安装了 Docker，亦可直接执行：docker compose up -d --build"
    exit 1
fi

INIT_SCRIPT="$SCRIPT_DIR/scripts/init_database.py"

if [[ "$INIT_DB" -eq 1 ]]; then
    log_warn "已指定 --init-db，将调用 scripts/init_database.py 重新初始化数据库 '$DB_NAME'..."
    if [[ ! -f "$INIT_SCRIPT" ]]; then
        log_err "未找到初始化脚本：$INIT_SCRIPT"
        exit 1
    fi
    if "$PYTHON_BIN" "$INIT_SCRIPT" --help 2>&1 | grep -q -- "--force"; then
        "$PYTHON_BIN" "$INIT_SCRIPT" --force
    else
        "$PYTHON_BIN" "$INIT_SCRIPT"
    fi
    log_ok "数据库 '$DB_NAME' 强制初始化完成。"
elif [[ "$DB_STATE" == "NEED_INIT" ]]; then
    if [[ "$SKIP_DB_INIT" -eq 1 ]]; then
        log_warn "数据库 '$DB_NAME' 尚未完整初始化（当前表数：$DB_TABLES，v12.0.0 标准 26 表），因指定 --skip-db-init 已跳过自动建库。"
    else
        log_info "检测到数据库 '$DB_NAME' 尚未建库或未升级至 26 表（当前表数：$DB_TABLES），自动执行纯 Python 建库导入..."
        if [[ ! -f "$INIT_SCRIPT" ]]; then
            log_err "未找到初始化脚本：$INIT_SCRIPT，请手动导入 database/01~03 SQL 文件。"
            exit 1
        fi
        "$PYTHON_BIN" "$INIT_SCRIPT"
        log_ok "数据库 '$DB_NAME' 自动初始化完成。"
    fi
else
    log_ok "MySQL 连通正常（${DB_USER}@${DB_HOST}:${DB_PORT}/${DB_NAME}，已就绪 ${DB_TABLES} 张表 / ${DB_STUDENTS} 名在籍学生），自动跳过建库以保护现有数据。"
fi
printf "\n"

# ------------------------------------------------------------------------------
# Step 4: 检查前端静态产物（无 Node.js 亦可直接开箱运行）
# ------------------------------------------------------------------------------
log_step "4/5" "检查前端静态构建产物 (frontend/dist)..."
DIST_INDEX="$SCRIPT_DIR/frontend/dist/index.html"

if [[ -f "$DIST_INDEX" && "$REBUILD_FRONTEND" -eq 0 ]]; then
    log_ok "检测到预编译前端产物 frontend/dist/index.html（无需 Node.js，直接开箱运行）。"
else
    if command -v npm >/dev/null 2>&1; then
        log_info "检测到 npm，正在自动构建前端 SPA..."
        (
            cd "$SCRIPT_DIR/frontend"
            if [[ ! -d node_modules ]]; then
                if [[ -f package-lock.json ]]; then
                    npm ci || npm install
                else
                    npm install
                fi
            fi
            npm run build
        )
        log_ok "前端生产产物构建成功。"
    else
        if [[ -f "$DIST_INDEX" ]]; then
            log_warn "未检测到 npm，跳过重新构建并继续使用现有 frontend/dist/index.html。"
        else
            log_warn "缺少 frontend/dist/index.html 且系统未安装 Node.js / npm；将以纯后端 API 模式启动（可访问 /docs）。"
        fi
    fi
fi
printf "\n"

# ------------------------------------------------------------------------------
# Step 5: 启动 FastAPI Uvicorn 服务并优先通过 /api/health/ready 探活
# ------------------------------------------------------------------------------
log_step "5/5" "启动 FastAPI + Vue 3 SPA 全栈服务 v12.0.0 ($ACCESS_URL)..."

if probe_service_ready "$PYTHON_BIN" "$READY_URL" "$HEALTH_URL"; then
    log_ok "检测到服务已在 $ACCESS_URL 就绪运行（探针 /api/health/ready 或 /api/health 响应正常），无需重复启动！"
    print_access_summary "$ACCESS_URL" "$APP_HOST" "$APP_PORT"
    if [[ "$NO_BROWSER" -eq 0 ]]; then
        open_browser_if_possible "$ACCESS_URL"
    fi
    exit 0
fi

print_access_summary "$ACCESS_URL" "$APP_HOST" "$APP_PORT"
log_info "按 Ctrl+C 可优雅停止服务。"
printf "\n"

if [[ "$NO_BROWSER" -eq 0 ]]; then
    (
        for _ in $(seq 1 35); do
            if probe_service_ready "$PYTHON_BIN" "$READY_URL" "$HEALTH_URL"; then
                open_browser_if_possible "$ACCESS_URL"
                exit 0
            fi
            sleep 0.6
        done
    ) &
fi

exec "$PYTHON_BIN" -m uvicorn backend.main:app --host "$APP_HOST" --port "$APP_PORT"
