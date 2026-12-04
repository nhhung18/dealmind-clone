#!/usr/bin/env bash
# Chạy môi trường dev: PostgreSQL + MinIO trong Docker (chạy nền), backend bằng
# .venv + uvicorn, frontend bằng npm run dev. Ctrl+C dừng backend và frontend.
# Tự thiết lập: mở Docker Desktop nếu chưa chạy, tạo .env/.venv, cài thư viện, chạy migration.
# Mọi thông báo in ra là tiếng Anh, chia theo bước để biết script đang ở đâu.
#
# Windows: chạy trong Git Bash (`./dev.sh`). Từ PowerShell:
#   & "C:\Program Files\Git\bin\bash.exe" ./dev.sh
set -euo pipefail
export PYTHONUTF8=1

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRONTEND="$ROOT/src/frontend"
COMPOSE=(docker compose -f "$ROOT/docker-compose.yml")
DOCKER_SERVICES=(db minio)
BACKEND_PORT=8000
FRONTEND_PORT=3000
TOTAL_STEPS=8
STEP=0
STEP_START=$SECONDS

case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*)
    WINDOWS=1
    PY="$ROOT/.venv/Scripts/python.exe"
    # Gọi bằng đường dẫn đầy đủ: Git Bash không phải lúc nào cũng có System32 trong PATH.
    SYS32="$(cygpath -u "${SYSTEMROOT:-C:\\Windows}")/System32"
    ;;
  *) WINDOWS=0; PY="$ROOT/.venv/bin/python" ;;
esac

# Màu chỉ khi in ra terminal; ghi ra file log thì để chữ trơn.
if [[ -t 1 ]]; then
  BOLD=$'\e[1m'; DIM=$'\e[2m'; GREEN=$'\e[32m'; YELLOW=$'\e[33m'; RED=$'\e[31m'; CYAN=$'\e[36m'; RESET=$'\e[0m'
else
  BOLD=""; DIM=""; GREEN=""; YELLOW=""; RED=""; CYAN=""; RESET=""
fi

step() {
  STEP=$((STEP + 1))
  STEP_START=$SECONDS
  printf '\n%s[%d/%d] %s%s\n' "$BOLD$CYAN" "$STEP" "$TOTAL_STEPS" "$*" "$RESET"
}
info() { printf '  %s•%s %s\n' "$DIM" "$RESET" "$*"; }
ok() { printf '  %s✓%s %s %s(%ss)%s\n' "$GREEN" "$RESET" "${1:-Done}" "$DIM" "$((SECONDS - STEP_START))" "$RESET"; }
warn() { printf '  %s!%s %s\n' "$YELLOW" "$RESET" "$*"; }
die() { printf '\n%sError:%s %s\n' "$RED$BOLD" "$RESET" "$*" >&2; exit 1; }
port_busy() { (: >"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }

# Docker Desktop chưa mở thì tự mở và chờ engine sẵn sàng (Windows/macOS). Linux: trả 1 để báo cách bật.
start_docker() {
  local exe waited=0
  if ((WINDOWS)); then
    exe="$(cygpath -u "${ProgramFiles:-C:\\Program Files}")/Docker/Docker/Docker Desktop.exe"
    [[ -f "$exe" ]] || return 1
    info "Docker engine is not running, starting Docker Desktop..."
    # Mở qua `cmd start` để Docker Desktop chạy tách khỏi script: Ctrl+C hay đóng terminal không tắt Docker.
    "$SYS32/cmd.exe" //c start "" "$(cygpath -w "$exe")" >/dev/null 2>&1 || return 1
  elif [[ "$(uname -s)" == Darwin ]]; then
    info "Docker engine is not running, starting Docker Desktop..."
    open -a Docker || return 1
  else
    return 1
  fi
  until docker info >/dev/null 2>&1; do
    ((waited < 180)) || return 1
    ((waited > 0 && waited % 10 == 0)) && info "Waiting for Docker engine... ${waited}s"
    sleep 2
    waited=$((waited + 2))
  done
}

# Gắn tiền tố cho từng dòng log của backend/frontend để biết dòng nào của ai.
prefix() { sed -u "s/^/$1 /"; }

listener_pids() {
  if ((WINDOWS)); then
    "$SYS32/netstat.exe" -ano | awk -v p="$1" '$1 == "TCP" && $4 == "LISTENING" { n = split($2, a, ":"); if (a[n] == p) print $5 }' | sort -u
  else
    lsof -ti "tcp:$1" -sTCP:LISTEN 2>/dev/null || true
  fi
}

# Dừng tiến trình và cây con theo PID hệ điều hành (PID netstat/lsof trả về).
kill_os_pid() {
  if ((WINDOWS)); then
    "$SYS32/taskkill.exe" //F //T //PID "$1" >/dev/null 2>&1 || true
  else
    pkill -TERM -P "$1" 2>/dev/null || true
    kill "$1" 2>/dev/null || true
  fi
}

# Dừng job nền của script; trên Git Bash $! là PID MSYS nên phải đổi sang PID Windows.
kill_job() {
  local pid=$1
  if ((WINDOWS)); then
    [[ -r "/proc/$pid/winpid" ]] || return 0
    pid="$(<"/proc/$pid/winpid")"
  fi
  kill_os_pid "$pid"
}

# Giải phóng cổng: dừng container khác đang publish cổng (giữ db/ollama của dự án),
# rồi dừng tiến trình không phải Docker đang lắng nghe (server cũ chạy ngầm).
# Trả 0 khi cổng dùng được (trống, hoặc do chính service Docker của dự án giữ), 1 khi vẫn bị chiếm.
free_port() {
  local port=$1 id pid name freed=0
  for id in $(docker ps --no-trunc -q --filter "publish=$port"); do
    if [[ " $KEEP_CONTAINERS " == *" $id "* ]]; then
      info "Port $port: used by this project's Docker service (kept)"
      return 0
    fi
    info "Port $port: stopping container $(docker inspect -f '{{.Name}}' "$id" | tr -d /)"
    docker stop "$id" >/dev/null
    freed=1
  done
  for pid in $(listener_pids "$port"); do
    if ((WINDOWS)); then
      name="$("$SYS32/tasklist.exe" //FI "PID eq $pid" //FO CSV //NH 2>/dev/null | head -1 | cut -d, -f1 | tr -d '"')"
    else
      name="$(ps -p "$pid" -o comm= 2>/dev/null || true)"
    fi
    case "$name" in com.docker.*|docker*|wslrelay*|vpnkit*) continue ;; esac
    info "Port $port: stopping ${name:-unknown process} (PID $pid)"
    kill_os_pid "$pid"
    freed=1
  done
  for _ in {1..10}; do
    if ! port_busy "$port"; then
      ((freed)) || info "Port $port: free"
      return 0
    fi
    sleep 0.5
  done
  return 1
}

# Cổng trống đầu tiên sau cổng mặc định (dùng khi không dừng được tiến trình đang giữ cổng).
next_free_port() {
  local port
  for ((port = $1 + 1; port <= $1 + 50; port++)); do
    port_busy "$port" || { echo "$port"; return 0; }
  done
  die "No free port found between $(($1 + 1)) and $(($1 + 50))."
}

# Cổng của app (biến $1, ví dụ BACKEND_PORT): dừng tiến trình đang giữ; không dừng được thì
# chạy ở cổng trống kế tiếp. Gán thẳng vào biến để `die` bên trong vẫn dừng script.
claim_app_port() {
  local var=$1 name=$2 port=${!1} fallback
  free_port "$port" && return 0
  fallback="$(next_free_port "$port")"
  warn "Port $port is still in use after trying to stop its process. $name will run on port $fallback instead."
  printf -v "$var" '%s' "$fallback"
}

# Chờ một điều kiện tối đa N giây, báo tiến độ mỗi 5 giây; dừng sớm nếu tiến trình chết.
wait_until() {
  local what=$1 pid=$2 timeout=$3 check=$4 waited=0
  until eval "$check"; do
    kill -0 "$pid" 2>/dev/null || die "$what exited during startup. See the log above."
    ((waited < timeout)) || die "$what did not become ready within ${timeout}s."
    ((waited > 0 && waited % 5 == 0)) && info "Waiting for $what... ${waited}s"
    sleep 1
    waited=$((waited + 1))
  done
}

for arg in "$@"; do
  case "$arg" in
    --help|-h)
      printf 'Usage: ./dev.sh\n'
      printf 'Starts PostgreSQL + MinIO in Docker (background), the backend (.venv + uvicorn) and the frontend (npm run dev).\n'
      printf 'Opens Docker Desktop if it is not running, creates .env/.venv, installs dependencies and applies migrations.\n'
      printf 'Windows: run in Git Bash. From PowerShell: & "C:\\Program Files\\Git\\bin\\bash.exe" ./dev.sh\n'
      printf 'Ctrl+C stops the backend and frontend. Stop Docker services with: docker compose stop\n'
      exit 0
      ;;
    *) die "Unknown option '$arg'. Usage: ./dev.sh [--help]" ;;
  esac
done

printf '%sDealMind dev environment%s\n' "$BOLD" "$RESET"
cd "$ROOT"

step "Checking prerequisites"
command -v npm >/dev/null || die "Node.js/npm is not installed. Install Node.js 20+ (nodejs.org), then run ./dev.sh again."
if ((WINDOWS)) && ! command -v docker >/dev/null; then
  # Docker Desktop vừa cài: Git Bash mở trước đó chưa có thư mục lệnh docker trong PATH
  DOCKER_BIN="$(cygpath -u "${ProgramFiles:-C:\\Program Files}")/Docker/Docker/resources/bin"
  [[ -d "$DOCKER_BIN" ]] && PATH="$DOCKER_BIN:$PATH"
fi
command -v docker >/dev/null || die "Docker is not installed. Install Docker Desktop, then run ./dev.sh again."
if ! docker info >/dev/null 2>&1; then
  start_docker || die "Docker engine is not running. Start Docker Desktop, then run ./dev.sh again."
  info "Docker engine is ready"
fi
info "Node $(node --version), Docker $(docker version --format '{{.Server.Version}}' 2>/dev/null || echo '?')"
if [[ ! -f .env ]]; then
  cp .env.example .env
  warn "Created .env from .env.example. Fill in OPENAI_API_KEY before using the LLM."
fi
ok

# Backend: .venv, cài lại dependency khi requirements.txt khác lần cài trước.
step "Backend dependencies (.venv)"
if [[ ! -x "$PY" ]]; then
  info "Creating .venv..."
  # Windows có thể chỉ có «python» giả của Microsoft Store: tạo venv lỗi thì báo cài Python thật
  { if command -v python >/dev/null; then python -m venv .venv; else python3 -m venv .venv; fi; } \
    || die "Could not create .venv. Install Python 3.11+ (python.org, tick 'Add to PATH'), then run ./dev.sh again."
fi
if ! "$PY" -m pip --version >/dev/null 2>&1; then
  "$PY" -m ensurepip >/dev/null 2>&1 || true
fi
if cmp -s requirements.txt .venv/requirements.installed; then
  ok "Up to date"
else
  info "requirements.txt changed, installing (this can take a few minutes the first time)..."
  if command -v uv >/dev/null 2>&1; then
    uv pip install --python "$PY" -q -r requirements.txt
  else
    "$PY" -m pip install -q -r requirements.txt
  fi
  cp requirements.txt .venv/requirements.installed
  ok "Installed"
fi

# Frontend: cài khi chưa có node_modules hoặc package-lock.json mới hơn lần cài trước.
step "Frontend dependencies (node_modules)"
if [[ ! -f "$FRONTEND/node_modules/.package-lock.json" || "$FRONTEND/package-lock.json" -nt "$FRONTEND/node_modules/.package-lock.json" ]]; then
  info "package-lock.json changed, running npm ci..."
  npm ci --prefix "$FRONTEND" --no-fund --no-audit
  ok "Installed"
else
  ok "Up to date"
fi

DOCKER_PORTS=("${POSTGRES_PORT:-5433}" "${MINIO_API_PORT:-9000}" "${MINIO_CONSOLE_PORT:-9001}")

step "Freeing ports $FRONTEND_PORT, $BACKEND_PORT, ${DOCKER_PORTS[*]}"
KEEP_CONTAINERS="$("${COMPOSE[@]}" ps -aq --no-trunc "${DOCKER_SERVICES[@]}" 2>/dev/null | tr '\n' ' ')"
claim_app_port FRONTEND_PORT Frontend
claim_app_port BACKEND_PORT Backend
for port in "${DOCKER_PORTS[@]}"; do
  free_port "$port" || warn "Port $port is still in use; Docker may fail to bind it."
done
ok

step "Starting ${DOCKER_SERVICES[*]} (Docker, background)"
"${COMPOSE[@]}" up -d --wait "${DOCKER_SERVICES[@]}" 2>&1 | prefix "  ${DIM}[docker]${RESET}" \
  || die "Docker services failed to start. Check: docker compose logs ${DOCKER_SERVICES[*]}"
ok "${DOCKER_SERVICES[*]} are healthy"

step "Applying database migrations"
if ! MIGRATE_LOG="$("$PY" -m alembic upgrade head 2>&1)"; then
  printf '%s\n' "$MIGRATE_LOG" | prefix "  ${DIM}[alembic]${RESET}"
  die "Database migration failed."
fi
# Chỉ in các migration vừa áp; bỏ hai dòng INFO cố định của Alembic.
printf '%s\n' "$MIGRATE_LOG" | grep "Running upgrade" | prefix "  ${DIM}[alembic]${RESET}" || true
"$PY" -m backend.db.demo_seed >/dev/null 2>&1 || "$PY" -m backend.db.seed >/dev/null 2>&1 || true
ok "Database at revision $("$PY" -m alembic current 2>/dev/null | tail -1 | cut -d' ' -f1)"

BACKEND_PID=""
FRONTEND_PID=""
cleanup() {
  trap - INT TERM EXIT
  printf '\n%sStopping backend and frontend. PostgreSQL and MinIO keep running in the background.%s\n' "$BOLD" "$RESET"
  [[ -n "$FRONTEND_PID" ]] && kill_job "$FRONTEND_PID"
  [[ -n "$BACKEND_PID" ]] && kill_job "$BACKEND_PID"
  printf 'Stopped. To stop Docker services too: docker compose stop\n'
}
trap cleanup INT TERM EXIT

# Theo dõi code Python trong src/, bỏ qua src/frontend (node_modules, .next).
WATCH_DIRS=()
for dir in src/*/; do
  case "$dir" in src/frontend/|src/__pycache__/) ;; *) WATCH_DIRS+=("${dir%/}") ;; esac
done
step "Starting backend on port $BACKEND_PORT"
# Tự reload bằng watchfiles thay vì `uvicorn --reload`: trên Windows uvicorn dừng worker cũ
# bằng CTRL_C_EVENT, tiến trình chạy nền từ Git Bash không nhận được nên reload treo mãi.
# watchfiles dừng hẳn tiến trình server (TerminateProcess) rồi chạy lại.
# Ghi log qua process substitution để $! vẫn là PID của backend (Ctrl+C dừng đúng tiến trình).
PYTHONUNBUFFERED=1 PYTHONPATH=src "$PY" -m watchfiles --filter python --target-type function \
  --args "backend.main:app --host 127.0.0.1 --port $BACKEND_PORT" uvicorn.main.main "${WATCH_DIRS[@]}" \
  > >(prefix "${CYAN}[backend]${RESET}") 2>&1 &
BACKEND_PID=$!
wait_until "backend" "$BACKEND_PID" 120 'curl -fs "http://127.0.0.1:$BACKEND_PORT/health" >/dev/null 2>&1'
ok "Backend is healthy (reloads on Python changes)"

step "Starting frontend on port $FRONTEND_PORT"
# Route server của Next.js gọi backend qua hai biến này; trỏ đúng cổng backend vừa chạy
# (có thể khác 8000 nếu cổng mặc định bị chiếm).
export BACKEND_URL="http://127.0.0.1:$BACKEND_PORT" FACT_CHECK_BACKEND_URL="http://127.0.0.1:$BACKEND_PORT"
# Node >=20.6: dùng khóa tenant DEMO từ .env gốc mà không chép vào file frontend.
if node --help | grep -q -- '--env-file'; then
  DEMO_KEY="$(node --env-file=.env -p "JSON.parse(process.env.FACT_CHECK_API_KEYS || '{}').DEMO || ''")"
  if [[ -n "$DEMO_KEY" ]]; then
    export FACT_CHECK_API_KEY="$DEMO_KEY"
    info "Fact-check key for tenant DEMO passed to Next.js (not written to disk)"
  else
    warn "FACT_CHECK_API_KEYS has no DEMO key in .env; frontend fact-check is disabled."
  fi
  unset DEMO_KEY
fi
npm --prefix "$FRONTEND" run dev -- --port "$FRONTEND_PORT" > >(prefix "${GREEN}[frontend]${RESET}") 2>&1 &
FRONTEND_PID=$!
wait_until "frontend" "$FRONTEND_PID" 180 'curl -fs -o /dev/null "http://127.0.0.1:$FRONTEND_PORT/" 2>/dev/null'
ok "Frontend is ready"

printf '\n%s%sDealMind is running%s\n' "$BOLD" "$GREEN" "$RESET"
printf '  Frontend : http://localhost:%s\n' "$FRONTEND_PORT"
printf '  API docs : http://localhost:%s/docs\n' "$BACKEND_PORT"
printf '  Started in %ss. Press Ctrl+C to stop the backend and frontend.\n\n' "$SECONDS"
wait -n "$BACKEND_PID" "$FRONTEND_PID" || true
