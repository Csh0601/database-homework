#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IEEE202401 班级事务与活动管理平台 (IEEE Governance Nexus)
工业级双向可回退基础设施工具 (Git Tag + MySQL 8.0 Full Logical Snapshot)

支持子命令：
  1. 创建一致性快照 (数据库全量备份 + Git Commit + Git Tag):
     python scripts/snapshot_and_rollback.py snapshot --tag v1.0.0-baseline --note "初始满分基线封板"

  2. 列出所有历史可回退版本标签与对应的数据库快照文件:
     python scripts/snapshot_and_rollback.py list

  3. 一键原子回退 (恢复 Git 工作区至指定 Tag + 导入对应 SQL 快照 + 运行完整性核验):
     python scripts/snapshot_and_rollback.py rollback --tag v1.0.0-baseline
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

# 强制 Windows 控制台 UTF-8 输出，防止中文日志乱码
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_DIR = PROJECT_ROOT / "database" / "snapshots"
MANIFEST_FILE = SNAPSHOT_DIR / "manifest.json"
VERIFY_SCRIPT = PROJECT_ROOT / "database" / "verify_db_integrity.py"


def _load_dotenv_defaults() -> Dict[str, str]:
    """轻量读取项目根目录 .env 及可选 backend/.env 作为兜底默认值（显式环境变量始终优先）。"""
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


def _get_env_value(
    keys: Sequence[str],
    default: str = "",
    *,
    allow_empty: bool = False,
    dotenv: Optional[Dict[str, str]] = None,
) -> str:
    env_defaults = dotenv if dotenv is not None else _load_dotenv_defaults()
    for k in keys:
        if k in os.environ and (allow_empty or os.environ[k] != ""):
            return os.environ[k]
    for k in keys:
        if k in env_defaults and (allow_empty or env_defaults[k] != ""):
            return env_defaults[k]
    return default


_DOTENV_DEFAULTS = _load_dotenv_defaults()
DB_HOST = _get_env_value(("DB_HOST", "MYSQL_HOST"), "127.0.0.1", dotenv=_DOTENV_DEFAULTS)
DB_PORT = int(_get_env_value(("DB_PORT", "MYSQL_PORT"), "3306", dotenv=_DOTENV_DEFAULTS))
DB_USER = _get_env_value(("DB_USER", "MYSQL_USER"), "root", dotenv=_DOTENV_DEFAULTS)
DB_PASSWORD = _get_env_value(
    ("DB_PASSWORD", "MYSQL_PASSWORD", "DB_PASS"),
    "",
    allow_empty=True,
    dotenv=_DOTENV_DEFAULTS,
)
DB_NAME = _get_env_value(
    ("DB_NAME", "MYSQL_DATABASE", "DB_DATABASE"),
    "class_affairs_db",
    dotenv=_DOTENV_DEFAULTS,
)

TAG_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


def banner(title: str) -> None:
    line = "=" * 78
    print(f"\n{line}\n  {title}\n{line}")


def validate_tag(tag: str) -> str:
    cleaned = tag.strip()
    if not TAG_PATTERN.match(cleaned):
        raise ValueError(
            f"非法标签名 '{tag}'：仅允许字母、数字、点(.)、下划线(_)与连字符(-)，例如 v1.0.0-baseline"
        )
    return cleaned


def resolve_mysql_tool(tool_name: str, env_key: str) -> str:
    """
    跨平台自动探测 MySQL 客户端工具（零本机路径硬编码）：
    1. 指定环境变量（MYSQL_BIN / MYSQLDUMP_BIN，支持 os.environ 与 .env）
    2. MYSQL_BIN_DIR（及可选 MYSQL_HOME/bin）环境变量
    3. 系统 PATH（shutil.which）
    4. 跨平台常见本地安装目录（Windows / macOS / Linux）
    """
    base_name = tool_name[:-4] if tool_name.lower().endswith(".exe") else tool_name
    candidate_names = [f"{base_name}.exe", base_name] if sys.platform == "win32" else [base_name]
    dotenv = _load_dotenv_defaults()

    def _find_in_dir(dir_path: Path) -> Optional[str]:
        if not dir_path.is_dir():
            return None
        for name in candidate_names:
            cand = dir_path / name
            if cand.is_file():
                return str(cand)
        return None

    # 1. 显式指定的单工具路径（支持文件路径或目录路径）
    explicit_val = _get_env_value((env_key,), "", dotenv=dotenv).strip()
    if explicit_val:
        explicit_path = Path(explicit_val).expanduser()
        if explicit_path.is_file():
            return str(explicit_path)
        found = _find_in_dir(explicit_path)
        if found:
            return found

    # 2. MYSQL_BIN_DIR（以及 MYSQL_HOME/bin）环境变量
    bin_dir_val = _get_env_value(("MYSQL_BIN_DIR",), "", dotenv=dotenv).strip()
    if bin_dir_val:
        bin_dir_path = Path(bin_dir_val).expanduser()
        found = _find_in_dir(bin_dir_path)
        if found:
            return found
        found_nested = _find_in_dir(bin_dir_path / "bin")
        if found_nested:
            return found_nested

    mysql_home_val = _get_env_value(("MYSQL_HOME",), "", dotenv=dotenv).strip()
    if mysql_home_val:
        found = _find_in_dir(Path(mysql_home_val).expanduser() / "bin")
        if found:
            return found

    # 3. 系统 PATH 自动探测
    for name in candidate_names:
        which_candidate = shutil.which(name)
        if which_candidate:
            return which_candidate

    # 4. 跨平台常见安装目录扫描
    candidate_dirs: List[Path] = []
    if sys.platform == "win32":
        win_patterns = [
            str(Path.home() / "mysql*" / "*" / "bin"),
            str(Path.home() / "mysql*" / "bin"),
            r"C:\Program Files\MySQL\*\bin",
            r"C:\Program Files (x86)\MySQL\*\bin",
            r"C:\mysql*\*\bin",
            r"C:\mysql*\bin",
            r"C:\xampp\mysql\bin",
            r"C:\laragon\bin\mysql\*\bin",
        ]
        for pattern in win_patterns:
            for matched in sorted(glob.glob(pattern), reverse=True):
                candidate_dirs.append(Path(matched))
    else:
        unix_dirs = [
            "/opt/homebrew/bin",
            "/opt/homebrew/opt/mysql/bin",
            "/opt/homebrew/opt/mysql-client/bin",
            "/usr/local/mysql/bin",
            "/usr/local/bin",
            "/usr/bin",
            "/opt/mysql/bin",
        ]
        candidate_dirs.extend(Path(p) for p in unix_dirs)

    for directory in candidate_dirs:
        found = _find_in_dir(directory)
        if found:
            return found

    raise FileNotFoundError(
        f"未找到 {base_name} 可执行文件！已按顺序检查环境变量 {env_key} / MYSQL_BIN_DIR、"
        f"系统 PATH 及常见安装目录；请将 MySQL bin 目录加入 PATH 或设置 MYSQL_BIN_DIR / {env_key}。"
    )


def run_cmd(
    args: List[str],
    *,
    cwd: Path = PROJECT_ROOT,
    check: bool = True,
    capture: bool = True,
    env: Optional[Dict[str, str]] = None,
) -> subprocess.CompletedProcess:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        args,
        cwd=str(cwd),
        check=check,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=capture,
        env=merged_env,
    )


def ensure_git_initialized() -> None:
    git_dir = PROJECT_ROOT / ".git"
    if not git_dir.exists():
        print("  [Git] 检测到尚未初始化 Git 仓库，正在执行 git init ...")
        run_cmd(["git", "init"])

    # 确保存在本地 Git 身份兜底，防止无全局配置时 git commit 失败
    name_res = run_cmd(["git", "config", "user.name"], check=False)
    if name_res.returncode != 0 or not name_res.stdout.strip():
        run_cmd(["git", "config", "user.name", "IEEE202401 Governance Bot"])
    email_res = run_cmd(["git", "config", "user.email"], check=False)
    if email_res.returncode != 0 or not email_res.stdout.strip():
        run_cmd(["git", "config", "user.email", "ieee202401@campus.edu.cn"])


def sha256_short(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


def load_manifest() -> Dict[str, Any]:
    if MANIFEST_FILE.exists():
        try:
            return json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"database": DB_NAME, "snapshots": {}}


def save_manifest(data: Dict[str, Any]) -> None:
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def dump_database_snapshot(tag: str, note: str) -> Path:
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    mysqldump_bin = resolve_mysql_tool("mysqldump", "MYSQLDUMP_BIN")
    target_sql = SNAPSHOT_DIR / f"{tag}.sql"
    raw_tmp_sql = SNAPSHOT_DIR / f".{tag}.raw.sql"

    cmd = [
        mysqldump_bin,
        f"--host={DB_HOST}",
        f"--port={DB_PORT}",
        f"--user={DB_USER}",
        "--default-character-set=utf8mb4",
        "--routines",
        "--triggers",
        "--events",
        "--single-transaction",
        "--hex-blob",
        "--add-drop-database",
        "--databases",
        DB_NAME,
        f"--result-file={raw_tmp_sql}",
    ]
    mysql_env = {"MYSQL_PWD": DB_PASSWORD} if DB_PASSWORD else None

    print(f"  [DB] 正在调用 mysqldump 导出全量逻辑快照 (含表/数据/视图/触发器/存储过程/事件)...")
    res = run_cmd(cmd, check=False, env=mysql_env)
    if res.returncode != 0 or not raw_tmp_sql.exists():
        if raw_tmp_sql.exists():
            raw_tmp_sql.unlink(missing_ok=True)
        raise RuntimeError(
            f"mysqldump 导出失败 (exit={res.returncode}):\n{res.stderr.strip()}"
        )

    raw_content = raw_tmp_sql.read_text(encoding="utf-8", errors="replace")
    raw_tmp_sql.unlink(missing_ok=True)

    header = (
        "-- ============================================================================\n"
        f"-- IEEE202401 Governance Platform - Industrial Database Snapshot\n"
        f"-- Snapshot Tag : {tag}\n"
        f"-- Database     : {DB_NAME} (MySQL 8.0 InnoDB)\n"
        f"-- Created At   : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"-- Note         : {note}\n"
        "-- ============================================================================\n\n"
    )
    target_sql.write_text(header + raw_content, encoding="utf-8")
    return target_sql


def cmd_snapshot(args: argparse.Namespace) -> int:
    tag = validate_tag(args.tag)
    note = (args.note or f"Snapshot {tag}").strip()

    banner(f"CREATING FULL-STACK SNAPSHOT :: {tag}")
    ensure_git_initialized()

    # Step 1: 导出 MySQL 8.0 全量快照至 database/snapshots/<tag>.sql
    sql_path = dump_database_snapshot(tag, note)
    size_kb = sql_path.stat().st_size / 1024.0
    digest = sha256_short(sql_path)
    print(f"  [OK] 数据库快照已生成: {sql_path.relative_to(PROJECT_ROOT)} ({size_kb:.1f} KB, sha256={digest})")

    # Step 2: 更新快照元数据清单 manifest.json（纳入本次 Git 提交）
    manifest = load_manifest()
    manifest.setdefault("snapshots", {})[tag] = {
        "tag": tag,
        "note": note,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "sql_file": f"database/snapshots/{tag}.sql",
        "size_bytes": sql_path.stat().st_size,
        "sha256_12": digest,
    }
    save_manifest(manifest)

    # Step 3: 执行 git add -A && git commit && git tag -f <tag>
    print("  [Git] 正在暂存全工作区文件 (git add -A) 并创建版本锚点...")
    run_cmd(["git", "add", "-A"])

    commit_msg = f"[Snapshot {tag}] {note}"
    commit_res = run_cmd(
        ["git", "commit", "--allow-empty", "-m", commit_msg],
        check=False,
    )
    if commit_res.returncode != 0:
        raise RuntimeError(f"git commit 失败:\n{commit_res.stderr.strip()}")

    tag_res = run_cmd(["git", "tag", "-a", tag, "-m", note, "-f"], check=False)
    if tag_res.returncode != 0:
        raise RuntimeError(f"git tag 失败:\n{tag_res.stderr.strip()}")

    rev = run_cmd(["git", "rev-parse", "--short", "HEAD"]).stdout.strip()
    print(f"  [OK] Git Commit & Tag 已锁定: tag='{tag}' -> commit={rev}")
    print(f"\n  >>> 快照 [{tag}] 创建完成！随时可执行以下命令一键无损回退：")
    print(f"      python scripts/snapshot_and_rollback.py rollback --tag {tag}\n")
    return 0


def cmd_list(_args: argparse.Namespace) -> int:
    banner("AVAILABLE ROLLBACK SNAPSHOTS (GIT TAGS + MYSQL DUMPS)")
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest().get("snapshots", {})

    git_tags: Dict[str, Dict[str, str]] = {}
    if (PROJECT_ROOT / ".git").exists():
        res = run_cmd(
            [
                "git",
                "for-each-ref",
                "--sort=-creatordate",
                "--format=%(refname:short)\t%(objectname:short)\t%(creatordate:iso8601)\t%(contents:subject)",
                "refs/tags",
            ],
            check=False,
        )
        if res.returncode == 0:
            for raw_line in res.stdout.splitlines():
                if not raw_line.strip():
                    continue
                parts = raw_line.split("\t", 3)
                while len(parts) < 4:
                    parts.append("")
                t_name, obj_hash, c_date, subj = parts
                git_tags[t_name] = {
                    "commit": obj_hash,
                    "date": c_date[:19],
                    "subject": subj,
                }

    sql_files = {p.stem: p for p in sorted(SNAPSHOT_DIR.glob("*.sql"))}
    all_keys: List[str] = []
    for k in list(git_tags.keys()) + list(sql_files.keys()) + list(manifest.keys()):
        if k not in all_keys and not k.startswith("."):
            all_keys.append(k)

    if not all_keys:
        print("  当前尚无已归档的历史快照标签。")
        print("  提示：运行以下命令创建首个基线快照：")
        print('    python scripts/snapshot_and_rollback.py snapshot --tag v1.0.0-baseline --note "初始满分基线"')
        print()
        return 0

    header = f"  {'TAG NAME':<24} | {'GIT REF':<9} | {'DB DUMP FILE':<32} | {'SIZE':>9} | {'NOTE / CREATED AT'}"
    print(header)
    print("  " + "-" * (len(header) - 2))

    for key in all_keys:
        g_info = git_tags.get(key, {})
        m_info = manifest.get(key, {})
        sql_p = sql_files.get(key)

        git_ref = g_info.get("commit", "UNCOMMIT")
        if sql_p and sql_p.exists():
            rel_sql = f"database/snapshots/{sql_p.name}"
            size_str = f"{sql_p.stat().st_size / 1024.0:6.1f} KB"
        else:
            rel_sql = "(missing .sql dump)"
            size_str = "      N/A"

        note_str = (
            m_info.get("note")
            or g_info.get("subject")
            or m_info.get("created_at")
            or g_info.get("date")
            or "-"
        )
        print(f"  {key:<24} | {git_ref:<9} | {rel_sql:<32} | {size_str:>9} | {note_str}")

    print()
    return 0


def restore_database_snapshot(sql_path: Path) -> None:
    mysql_bin = resolve_mysql_tool("mysql", "MYSQL_BIN")
    cmd = [
        mysql_bin,
        f"--host={DB_HOST}",
        f"--port={DB_PORT}",
        f"--user={DB_USER}",
        "--default-character-set=utf8mb4",
    ]
    mysql_env = os.environ.copy()
    if DB_PASSWORD:
        mysql_env["MYSQL_PWD"] = DB_PASSWORD

    print(f"  [DB] 正在将快照 {sql_path.relative_to(PROJECT_ROOT)} 恢复导入 MySQL ({DB_NAME})...")
    with sql_path.open("rb") as sql_stream:
        proc = subprocess.run(
            cmd,
            cwd=str(PROJECT_ROOT),
            stdin=sql_stream,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=mysql_env,
        )
    if proc.returncode != 0:
        err_msg = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"MySQL 快照恢复导入失败 (exit={proc.returncode}):\n{err_msg}")


def cmd_rollback(args: argparse.Namespace) -> int:
    tag = validate_tag(args.tag)
    banner(f"EXECUTING ATOMIC ROLLBACK TO :: {tag}")

    sql_file = SNAPSHOT_DIR / f"{tag}.sql"
    if not sql_file.exists():
        raise FileNotFoundError(
            f"未找到目标快照 SQL 文件: {sql_file}\n请先运行 'python scripts/snapshot_and_rollback.py list' 查看可用快照。"
        )

    has_git = (PROJECT_ROOT / ".git").exists()
    if has_git and not args.db_only:
        tag_check = run_cmd(["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"], check=False)
        if tag_check.returncode != 0:
            raise RuntimeError(
                f"Git 仓库中不存在标签 '{tag}'！若仅需恢复数据库快照，可附加 --db-only 参数。"
            )

        # 读取快照文件内容到内存，防止旧标签本身未追踪该快照文件或切换分支时受影响
        cached_sql_bytes = sql_file.read_bytes()

        # 若当前工作区有未提交修改，自动打入 git stash 保护现场，绝不静默丢弃用户心血
        dirty = run_cmd(["git", "status", "--porcelain"]).stdout.strip()
        if dirty:
            stash_name = f"auto-stash-before-rollback-to-{tag}-{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            print(f"  [Safety] 检测到未提交改动，正在自动保存至 Git Stash ({stash_name})...")
            run_cmd(["git", "stash", "push", "-u", "-m", stash_name], check=False)

        # 记录回退前 HEAD 锚点，以便随时后悔恢复
        head_check = run_cmd(["git", "rev-parse", "--short", "HEAD"], check=False)
        if head_check.returncode == 0 and head_check.stdout.strip():
            prev_head = head_check.stdout.strip()
            safety_ref = f"pre-rollback-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
            run_cmd(["git", "tag", "-f", safety_ref, "HEAD"], check=False)
            print(f"  [Safety] 已为回退前状态 ({prev_head}) 自动建立保护标签: {safety_ref}")

        # 检测当前是否在命名分支上：若在分支上则 reset --hard 到目标 tag 保持分支不游离；否则检出到 tag
        branch_res = run_cmd(["git", "symbolic-ref", "-q", "--short", "HEAD"], check=False)
        curr_branch = branch_res.stdout.strip() if branch_res.returncode == 0 else ""
        if curr_branch:
            print(f"  [Git] 正在将分支 '{curr_branch}' 精准回退至标签 '{tag}'...")
            run_cmd(["git", "reset", "--hard", tag])
        else:
            print(f"  [Git] 正在检出工作区至标签 '{tag}'...")
            run_cmd(["git", "checkout", "-f", tag])

        # 确保对应的 SQL 文件在磁盘可用
        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        if not sql_file.exists():
            sql_file.write_bytes(cached_sql_bytes)

    # Step 2: 导入恢复 MySQL 数据库快照
    restore_database_snapshot(sql_file)
    print(f"  [OK] 数据库 '{DB_NAME}' 已成功恢复至快照 '{tag}.sql'！")

    # Step 3: 调用 verify_db_integrity.py --skip-import 执行全量内核契约与恒等式校验
    if VERIFY_SCRIPT.exists() and not args.skip_verify:
        print("  [Verify] 正在执行数据库完整性与三账恒等核验 (verify_db_integrity.py --skip-import)...")
        v_res = run_cmd([sys.executable, str(VERIFY_SCRIPT), "--skip-import"], check=False, capture=False)
        if v_res.returncode != 0:
            raise RuntimeError(f"回退后数据库完整性校验返回非零状态码: {v_res.returncode}")
    else:
        print("  [Skip] 已按参数跳过自动完整性脚本校验。")

    print(f"\n  >>> [ROLLBACK SUCCESS] 代码仓库与数据库 '{DB_NAME}' 已 100% 恢复至 [{tag}]！\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="snapshot_and_rollback.py",
        description="IEEE202401 班级事务与活动管理平台 — Git + MySQL 8.0 工业级原子快照与一键回退工具",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcommand: snapshot
    p_snap = subparsers.add_parser(
        "snapshot",
        help="导出当前 class_affairs_db 全量快照并创建 Git Commit 与 Tag",
    )
    p_snap.add_argument("--tag", required=True, help="版本快照标签名称（如 v1.0.0-baseline）")
    p_snap.add_argument("--note", default="", help="快照变更说明备注")
    p_snap.set_defaults(func=cmd_snapshot)

    # Subcommand: list
    p_list = subparsers.add_parser(
        "list",
        help="列出所有可用的历史回退标签与数据库快照文件",
    )
    p_list.set_defaults(func=cmd_list)

    # Subcommand: rollback
    p_rb = subparsers.add_parser(
        "rollback",
        help="一键将 Git 工作区与 MySQL 数据库同步回退至指定标签状态",
    )
    p_rb.add_argument("--tag", required=True, help="目标回退标签名称（如 v1.0.0-baseline）")
    p_rb.add_argument("--db-only", action="store_true", help="仅恢复 MySQL 数据库快照，不切换 Git 工作区")
    p_rb.add_argument("--skip-verify", action="store_true", help="跳过回退后的 verify_db_integrity.py 自动校验")
    p_rb.set_defaults(func=cmd_rollback)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return args.func(args)
    except Exception as exc:
        print(f"\n  [ERROR] {exc}\n", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
