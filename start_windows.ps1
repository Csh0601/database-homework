<#
.SYNOPSIS
    深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台 (v12.0.0) - Windows 一键启动脚本

.DESCRIPTION
    跨机零硬编码一键启动流程（v12.0.0 企业级生产运维标准）：
      1. 自动检查 Python 3，复用或按需创建 .venv 并安装 requirements.txt（支持 -NoVenv / -UseVenv）
      2. 自动检测 .env 配置（无 .env 时从 .env.example 生成或兼容零配置默认参数）
      3. 探测 MySQL 8.0 连通性；未建库时自动调用 scripts/init_database.py 纯 Python 导入，已建库则跳过不破坏数据
      4. 已有 frontend/dist/index.html 时无需 Node.js 直接运行；缺失或传 -RebuildFrontend 时自动 npm 构建
      5. 启动 uvicorn backend.main:app，优先探活 /api/health/ready（回退 /api/health），输出访问地址与 4 类演示账号速查表

.EXAMPLE
    .\start_windows.ps1
    .\start_windows.ps1 -NoVenv -NoBrowser
    .\start_windows.ps1 -InitDb -RebuildFrontend
#>

[CmdletBinding()]
param(
    [switch]$NoVenv,
    [switch]$UseVenv,
    [switch]$InitDb,
    [switch]$SkipDbInit,
    [switch]$RebuildFrontend,
    [switch]$NoBrowser,
    [string]$BindHost = "",
    [int]$Port = 0
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

try {
    [Console]::InputEncoding = New-Object System.Text.UTF8Encoding($false)
    [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
    $OutputEncoding = New-Object System.Text.UTF8Encoding($false)
} catch {
    # Ignore console encoding error in non-interactive hosts
}

$ProjectRoot = $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $ProjectRoot = (Get-Location).Path
}
Set-Location -LiteralPath $ProjectRoot

function Write-Banner {
    Write-Host "============================================================================" -ForegroundColor Cyan
    Write-Host "  深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台" -ForegroundColor White
    Write-Host "  SZU School of AI x BDSC · IEEE Honors Class Affairs Platform (v12.0.0)" -ForegroundColor Gray
    Write-Host "  MySQL 8.0 InnoDB · 26 表 / 23,689 行 / 27 复合 + 5 全文索引 / 848 CDC 链" -ForegroundColor DarkCyan
    Write-Host "============================================================================" -ForegroundColor Cyan
    Write-Host ""
}

function Write-Step([string]$StepNo, [string]$Title) {
    Write-Host "[$StepNo] $Title" -ForegroundColor Cyan
}

function Write-Ok([string]$Msg) {
    Write-Host "      [OK]   $Msg" -ForegroundColor Green
}

function Write-Info([string]$Msg) {
    Write-Host "      [INFO] $Msg" -ForegroundColor Gray
}

function Write-WarnMsg([string]$Msg) {
    Write-Host "      [WARN] $Msg" -ForegroundColor Yellow
}

function Write-ErrMsg([string]$Msg) {
    Write-Host "      [FAIL] $Msg" -ForegroundColor Red
}

function Find-BasePython {
    $candidates = @(
        @{ Exe = "py";      Prefix = @("-3") },
        @{ Exe = "python";  Prefix = @() },
        @{ Exe = "python3"; Prefix = @() }
    )
    foreach ($cand in $candidates) {
        $cmd = Get-Command $cand.Exe -ErrorAction SilentlyContinue
        if (-not $cmd) { continue }
        try {
            $argsList = @($cand.Prefix + @("-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}|{sys.executable}')"))
            $raw = (& $cmd.Source @argsList 2>$null) | Select-Object -First 1
            if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($raw)) { continue }
            $parts = $raw.Trim().Split("|", 2)
            if ($parts.Count -lt 2) { continue }
            $verParts = $parts[0].Split(".")
            $major = [int]$verParts[0]
            $minor = [int]$verParts[1]
            if ($major -eq 3 -and $minor -ge 9) {
                return @{
                    Exe     = $parts[1]
                    Version = $parts[0]
                }
            }
        } catch {
            continue
        }
    }
    return $null
}

function Test-PythonDepsReady([string]$PythonExe) {
    $probe = "import fastapi, uvicorn, pymysql, jwt, pydantic, cryptography, dotenv; print('DEPS_OK')"
    try {
        $out = (& $PythonExe -c $probe 2>$null) | Select-Object -First 1
        return ($LASTEXITCODE -eq 0 -and $out -and $out.Trim() -eq "DEPS_OK")
    } catch {
        return $false
    }
}

function Get-RequirementsFile {
    $rootReq = Join-Path $ProjectRoot "requirements.txt"
    $backendReq = Join-Path $ProjectRoot "backend\requirements.txt"
    if (Test-Path -LiteralPath $rootReq) { return $rootReq }
    if (Test-Path -LiteralPath $backendReq) { return $backendReq }
    return $null
}

function Get-DepsSignature([string]$ReqFile) {
    $backendReq = Join-Path $ProjectRoot "backend\requirements.txt"
    $chunks = New-Object System.Collections.Generic.List[string]
    foreach ($f in @($ReqFile, $backendReq)) {
        if ($f -and (Test-Path -LiteralPath $f)) {
            $hash = (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash
            $chunks.Add("$f=$hash")
        }
    }
    return ($chunks -join ";")
}

function Load-DotEnvDefaults {
    # 与 backend/db.py 保持一致：先读 backend/.env，再读根目录 .env，绝不覆盖已有进程环境变量
    $candidates = @(
        (Join-Path $ProjectRoot "backend\.env"),
        (Join-Path $ProjectRoot ".env")
    )
    foreach ($envPath in $candidates) {
        if (-not (Test-Path -LiteralPath $envPath)) { continue }
        $lines = Get-Content -LiteralPath $envPath -Encoding UTF8
        foreach ($rawLine in $lines) {
            $line = $rawLine.Trim()
            if ([string]::IsNullOrWhiteSpace($line) -or $line.StartsWith("#")) { continue }
            if ($line.StartsWith("export ")) { $line = $line.Substring(7).Trim() }
            $eqIdx = $line.IndexOf("=")
            if ($eqIdx -lt 1) { continue }
            $key = $line.Substring(0, $eqIdx).Trim()
            $val = $line.Substring($eqIdx + 1).Trim()
            if ([string]::IsNullOrWhiteSpace($key)) { continue }
            if ($val.Length -ge 2 -and (
                ($val.StartsWith('"') -and $val.EndsWith('"')) -or
                ($val.StartsWith("'") -and $val.EndsWith("'"))
            )) {
                $val = $val.Substring(1, $val.Length - 2)
            } else {
                $commentIdx = $val.IndexOf(" #")
                if ($commentIdx -ge 0) {
                    $val = $val.Substring(0, $commentIdx).TrimEnd()
                }
            }
            $existing = [System.Environment]::GetEnvironmentVariable($key, "Process")
            if ($null -eq $existing) {
                [System.Environment]::SetEnvironmentVariable($key, $val, "Process")
            }
        }
    }
}

function Show-AccessSummary([string]$AccessUrl, [string]$ListenHost, [int]$ListenPort) {
    Write-Host ""
    Write-Host "============================================================================" -ForegroundColor Green
    Write-Host "  v12.0.0 服务访问入口与 4 类演示账号速查（统一初始测试密码：123456）" -ForegroundColor White
    Write-Host "  数据底座：26 表 / 23,689 行 / 27 复合 + 5 全文索引 / 848 CDC 链" -ForegroundColor DarkGreen
    Write-Host "----------------------------------------------------------------------------" -ForegroundColor DarkGreen
    Write-Host "  平台首页       : $AccessUrl" -ForegroundColor Cyan
    Write-Host "  Swagger 文档   : $AccessUrl/docs" -ForegroundColor Cyan
    Write-Host "  就绪探针接口   : $AccessUrl/api/health/ready" -ForegroundColor Cyan
    Write-Host "  存活自检接口   : $AccessUrl/api/health" -ForegroundColor Cyan
    if ($ListenHost -eq "0.0.0.0" -or $ListenHost -eq "::") {
        Write-Host "  监听地址       : ${ListenHost}:${ListenPort}（已对局域网开放）" -ForegroundColor Gray
    }
    Write-Host "----------------------------------------------------------------------------" -ForegroundColor DarkGreen
    Write-Host "  [1] 普通学生         : 2024150065  (许明川 · 2024级学生)             / 123456" -ForegroundColor White
    Write-Host "  [2] 班委干部         : 2024401016  (顾景行 · 2024级班长)             / 123456" -ForegroundColor White
    Write-Host "                         2025681126  (林书瑶 · 2025级班长)             / 123456" -ForegroundColor White
    Write-Host "  [3] 专职辅导员       : T2024001    (陆承安 · 跨三届统筹)             / 123456" -ForegroundColor White
    Write-Host "  [4] 学业导师         : T2024007    (程砚秋 · 跨三届指导学生视图)     / 123456" -ForegroundColor White
    Write-Host "============================================================================" -ForegroundColor Green
    Write-Host ""
}

function Test-ServerAlreadyRunning([string]$ReadyUrl, [string]$HealthUrl) {
    # 优先检测 K8s/工业级就绪探针 /api/health/ready，不可用时安全回退 /api/health
    try {
        $resp = Invoke-WebRequest -Uri $ReadyUrl -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
        if ($resp.StatusCode -eq 200 -and $resp.Content -match '"status"\s*:\s*"ready"') {
            return $true
        }
    } catch {
        # Fallback to /api/health
    }
    try {
        $resp = Invoke-WebRequest -Uri $HealthUrl -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
        if ($resp.StatusCode -eq 200 -and $resp.Content -match "mysql_online") {
            return $true
        }
    } catch {
        return $false
    }
    return $false
}

# ==============================================================================
# 主流程开始
# ==============================================================================
Write-Banner

# ------------------------------------------------------------------------------
# Step 1: 检查 Python 3 并准备虚拟环境与依赖
# ------------------------------------------------------------------------------
Write-Step "1/5" "检查 Python 3 与依赖环境..."
$basePy = Find-BasePython
if (-not $basePy) {
    Write-ErrMsg "未检测到 Python 3.9+（推荐 Python 3.10+）。"
    Write-Info   "请前往 https://www.python.org/downloads/ 安装 Python 3 并勾选 Add Python to PATH。"
    exit 1
}
Write-Ok "检测到系统 Python $($basePy.Version) ($($basePy.Exe))"

$reqFile = Get-RequirementsFile
$venvDir = Join-Path $ProjectRoot ".venv"
$venvPy = Join-Path $venvDir "Scripts\python.exe"
$depsStamp = Join-Path $venvDir ".deps_sha256"
$pythonExe = $basePy.Exe

if ($NoVenv) {
    Write-Info "已启用 -NoVenv，将直接使用当前 Python 环境。"
    if (-not (Test-PythonDepsReady $pythonExe)) {
        if (-not $reqFile) {
            Write-ErrMsg "缺少运行依赖且未找到 requirements.txt。"
            exit 1
        }
        Write-Info "检测到缺失依赖，正在安装 $(Split-Path -Leaf $reqFile) ..."
        & $pythonExe -m pip install -r $reqFile
        if ($LASTEXITCODE -ne 0) {
            Write-ErrMsg "pip 安装依赖失败，请检查网络连接或 PyPI 镜像源配置。"
            exit 1
        }
    }
    Write-Ok "当前 Python 依赖就绪。"
} elseif (Test-Path -LiteralPath $venvPy) {
    $pythonExe = $venvPy
    Write-Ok "复用项目虚拟环境 .venv ($pythonExe)"
    if ($reqFile) {
        $sig = Get-DepsSignature $reqFile
        $oldSig = if (Test-Path -LiteralPath $depsStamp) { (Get-Content -LiteralPath $depsStamp -Raw -ErrorAction SilentlyContinue).Trim() } else { "" }
        if ($sig -ne $oldSig -or -not (Test-PythonDepsReady $pythonExe)) {
            Write-Info "正在同步 .venv 依赖 ($reqFile)..."
            & $pythonExe -m pip install -r $reqFile
            if ($LASTEXITCODE -ne 0) {
                Write-ErrMsg ".venv 依赖安装失败。"
                exit 1
            }
            Set-Content -LiteralPath $depsStamp -Value $sig -Encoding UTF8 -NoNewline
        }
    }
    Write-Ok ".venv 依赖就绪。"
} elseif (-not $UseVenv -and (Test-PythonDepsReady $pythonExe)) {
    Write-Ok "当前 Python 环境已安装全部必需依赖，直接兼容复用（如需独立虚拟环境可加 -UseVenv）。"
} else {
    Write-Info "正在创建独立虚拟环境 .venv ..."
    & $basePy.Exe -m venv $venvDir
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $venvPy)) {
        Write-ErrMsg "创建 .venv 失败。可重试或使用 -NoVenv 开关。"
        exit 1
    }
    $pythonExe = $venvPy
    if ($reqFile) {
        Write-Info "正在安装 Python 依赖 ($reqFile)..."
        & $pythonExe -m pip install --upgrade pip | Out-Null
        & $pythonExe -m pip install -r $reqFile
        if ($LASTEXITCODE -ne 0) {
            Write-ErrMsg ".venv 依赖安装失败，请检查网络或配置 pip 镜像。"
            exit 1
        }
        Set-Content -LiteralPath $depsStamp -Value (Get-DepsSignature $reqFile) -Encoding UTF8 -NoNewline
    }
    Write-Ok "已创建并初始化虚拟环境 .venv。"
}
Write-Host ""

# ------------------------------------------------------------------------------
# Step 2: 检查并加载 .env（兼容零配置默认参数）
# ------------------------------------------------------------------------------
Write-Step "2/5" "检查环境配置 (.env)..."
$rootEnv = Join-Path $ProjectRoot ".env"
$backendEnv = Join-Path $ProjectRoot "backend\.env"
$envExample = Join-Path $ProjectRoot ".env.example"

if (-not (Test-Path -LiteralPath $rootEnv) -and -not (Test-Path -LiteralPath $backendEnv)) {
    if (Test-Path -LiteralPath $envExample) {
        Copy-Item -LiteralPath $envExample -Destination $rootEnv
        Write-WarnMsg "未找到 .env，已自动从 .env.example 生成默认配置文件：.env"
        Write-WarnMsg "若本机 MySQL 8.0 设置了非空密码，请编辑 .env 中的 DB_PASSWORD 后重新运行。"
    } else {
        Write-Info "未找到 .env（也无 .env.example），将使用零配置默认参数（127.0.0.1:3306 / root / 空密码 / class_affairs_db）。"
    }
} else {
    $foundList = @()
    if (Test-Path -LiteralPath $rootEnv) { $foundList += ".env" }
    if (Test-Path -LiteralPath $backendEnv) { $foundList += "backend\.env" }
    Write-Ok "已检测到环境配置文件：$($foundList -join ', ')"
}

Load-DotEnvDefaults

$appHost = if (-not [string]::IsNullOrWhiteSpace($BindHost)) {
    $BindHost.Trim()
} elseif (-not [string]::IsNullOrWhiteSpace($env:APP_HOST)) {
    $env:APP_HOST.Trim()
} else {
    "127.0.0.1"
}

$appPort = if ($Port -gt 0) {
    $Port
} elseif (-not [string]::IsNullOrWhiteSpace($env:APP_PORT)) {
    [int]$env:APP_PORT
} else {
    8000
}

$displayHost = if ($appHost -eq "0.0.0.0" -or $appHost -eq "::") { "127.0.0.1" } else { $appHost }
$accessUrl = "http://${displayHost}:${appPort}"
$readyUrl = "${accessUrl}/api/health/ready"
$healthUrl = "${accessUrl}/api/health"
Write-Host ""

# ------------------------------------------------------------------------------
# Step 3: 探测 MySQL 8.0 连通性并按需自动初始化数据库
# ------------------------------------------------------------------------------
Write-Step "3/5" "探测 MySQL 8.0 连通性与数据库状态..."

$dbProbeCode = @'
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
'@

$probeRaw = (& $pythonExe -c $dbProbeCode 2>&1) | Out-String
$probeLine = ($probeRaw -split "`r?`n" | Where-Object { $_ -match "^(OK_READY|NEED_INIT|CONN_ERR)\|" } | Select-Object -Last 1)

if (-not $probeLine) {
    Write-ErrMsg "数据库探测异常，原始输出："
    Write-Host $probeRaw -ForegroundColor DarkYellow
    exit 1
}

$p = $probeLine.Split("|", 7)
$dbState = $p[0]
$dbHost = $p[1]
$dbPort = $p[2]
$dbUser = $p[3]
$dbName = $p[4]

if ($dbState -eq "CONN_ERR") {
    $errDetail = if ($p.Count -ge 6) { $p[5] } else { "未知连接错误" }
    Write-ErrMsg "无法连接到 MySQL (${dbUser}@${dbHost}:${dbPort})：$errDetail"
    $mysqlSvcs = Get-Service -Name "MySQL*" -ErrorAction SilentlyContinue
    if ($mysqlSvcs) {
        foreach ($svc in $mysqlSvcs) {
            if ($svc.Status -ne "Running") {
                Write-WarnMsg "检测到本机 Windows 服务 '$($svc.Name)' 当前状态为 $($svc.Status)，请以管理员运行：Start-Service $($svc.Name)"
            }
        }
    }
    Write-Info "排查建议："
    Write-Info "  1) 确认本机或远程 MySQL 8.0 服务已启动并监听 ${dbHost}:${dbPort}；"
    Write-Info "  2) 核对项目根目录 .env 中的 DB_HOST / DB_PORT / DB_USER / DB_PASSWORD；"
    Write-Info "  3) 如安装了 Docker，亦可直接执行：docker compose up -d --build"
    exit 1
}

$initScript = Join-Path $ProjectRoot "scripts\init_database.py"

if ($InitDb) {
    Write-WarnMsg "已指定 -InitDb，将调用 scripts/init_database.py 重新初始化数据库 '$dbName'..."
    if (-not (Test-Path -LiteralPath $initScript)) {
        Write-ErrMsg "未找到初始化脚本：$initScript"
        exit 1
    }
    $helpOut = (& $pythonExe $initScript --help 2>&1) | Out-String
    if ($helpOut -match "--force") {
        & $pythonExe $initScript --force
    } else {
        & $pythonExe $initScript
    }
    if ($LASTEXITCODE -ne 0) {
        Write-ErrMsg "数据库初始化失败，请查看上方日志。"
        exit 1
    }
    Write-Ok "数据库 '$dbName' 强制初始化完成。"
} elseif ($dbState -eq "NEED_INIT") {
    if ($SkipDbInit) {
        Write-WarnMsg "数据库 '$dbName' 尚未完整初始化（当前表数：$($p[5])，v12.0.0 标准 26 表），因指定 -SkipDbInit 已跳过自动建库。"
    } else {
        Write-Info "检测到数据库 '$dbName' 尚未建库或未升级至 26 表（当前表数：$($p[5])），自动执行纯 Python 建库导入..."
        if (-not (Test-Path -LiteralPath $initScript)) {
            Write-ErrMsg "未找到初始化脚本：$initScript，请手动导入 database/01~03 SQL 文件。"
            exit 1
        }
        & $pythonExe $initScript
        if ($LASTEXITCODE -ne 0) {
            Write-ErrMsg "自动初始化数据库失败，请查看上方错误详情。"
            exit 1
        }
        Write-Ok "数据库 '$dbName' 自动初始化完成。"
    }
} else {
    Write-Ok "MySQL 连通正常（${dbUser}@${dbHost}:${dbPort}/${dbName}，已就绪 $($p[5]) 张表 / $($p[6]) 名在籍学生），自动跳过建库以保护现有数据。"
}
Write-Host ""

# ------------------------------------------------------------------------------
# Step 4: 检查前端静态产物（无 Node.js 亦可直接开箱运行）
# ------------------------------------------------------------------------------
Write-Step "4/5" "检查前端静态构建产物 (frontend/dist)..."
$distIndex = Join-Path $ProjectRoot "frontend\dist\index.html"
$frontendDir = Join-Path $ProjectRoot "frontend"

if ((Test-Path -LiteralPath $distIndex) -and (-not $RebuildFrontend)) {
    Write-Ok "检测到预编译前端产物 frontend/dist/index.html（无需 Node.js，直接开箱运行）。"
} else {
    $reason = if ($RebuildFrontend) { "已指定 -RebuildFrontend" } else { "未找到 frontend/dist/index.html" }
    $npmCmd = Get-Command npm -ErrorAction SilentlyContinue
    if ($npmCmd) {
        Write-Info "$reason，检测到 npm，正在自动构建前端 SPA..."
        Push-Location -LiteralPath $frontendDir
        try {
            if (-not (Test-Path -LiteralPath (Join-Path $frontendDir "node_modules"))) {
                if (Test-Path -LiteralPath (Join-Path $frontendDir "package-lock.json")) {
                    & npm ci
                    if ($LASTEXITCODE -ne 0) { & npm install }
                } else {
                    & npm install
                }
                if ($LASTEXITCODE -ne 0) {
                    throw "前端依赖安装失败"
                }
            }
            & npm run build
            if ($LASTEXITCODE -ne 0) {
                throw "npm run build 失败"
            }
            Write-Ok "前端生产产物构建成功。"
        } finally {
            Pop-Location
        }
    } else {
        if (Test-Path -LiteralPath $distIndex) {
            Write-WarnMsg "未检测到 npm，跳过重新构建并继续使用现有 frontend/dist/index.html。"
        } else {
            Write-WarnMsg "缺少 frontend/dist/index.html 且系统未安装 Node.js / npm；将以纯后端 API 模式启动（可访问 /docs）。"
        }
    }
}
Write-Host ""

# ------------------------------------------------------------------------------
# Step 5: 启动 FastAPI Uvicorn 服务并优先通过 /api/health/ready 探活
# ------------------------------------------------------------------------------
Write-Step "5/5" "启动 FastAPI + Vue 3 SPA 全栈服务 v12.0.0 ($accessUrl)..."

if (Test-ServerAlreadyRunning -ReadyUrl $readyUrl -HealthUrl $healthUrl) {
    Write-Ok "检测到服务已在 $accessUrl 就绪运行（探针 /api/health/ready 或 /api/health 响应正常），无需重复启动！"
    Show-AccessSummary -AccessUrl $accessUrl -ListenHost $appHost -ListenPort $appPort
    if (-not $NoBrowser) {
        Start-Process $accessUrl
    }
    exit 0
}

Show-AccessSummary -AccessUrl $accessUrl -ListenHost $appHost -ListenPort $appPort
Write-Info "按 Ctrl+C 可优雅停止服务。"
Write-Host ""

if (-not $NoBrowser) {
    $openHelper = @"
`$deadline = (Get-Date).AddSeconds(25)
while ((Get-Date) -lt `$deadline) {
    `$isReady = `$false
    try {
        `$r = Invoke-WebRequest -Uri '$readyUrl' -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
        if (`$r.StatusCode -eq 200) { `$isReady = `$true }
    } catch {
        try {
            `$r2 = Invoke-WebRequest -Uri '$healthUrl' -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
            if (`$r2.StatusCode -eq 200) { `$isReady = `$true }
        } catch {}
    }
    if (`$isReady) {
        Start-Process '$accessUrl'
        break
    }
    Start-Sleep -Milliseconds 600
}
"@
    $psBin = if (Get-Command powershell -ErrorAction SilentlyContinue) { "powershell" } else { "pwsh" }
    Start-Process -FilePath $psBin -WindowStyle Hidden -ArgumentList @("-NoProfile", "-Command", $openHelper) | Out-Null
}

& $pythonExe -m uvicorn backend.main:app --host $appHost --port $appPort
exit $LASTEXITCODE
