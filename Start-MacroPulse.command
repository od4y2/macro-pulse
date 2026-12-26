#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
root="$PWD"
python="${MACROPULSE_PYTHON:-$HOME/venvs/mp-dev/bin/python}"
auto_open=true
if [[ "${1:-}" == "--no-open" ]]; then auto_open=false; fi
function workspace_is_running() {
  local pid
  for pid in $(lsof -nP -t -iTCP:$port -sTCP:LISTEN 2>/dev/null); do
    if lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | grep -Fxq "n$root" &&
       curl --noproxy '*' --max-time 2 -fsS "${base}api/health" | grep -Fq '"app":"macropulse-workspace","schema":2'; then
      return 0
    fi
  done
  return 1
}
# Reuse this checkout even if the other preview has since stopped.
available=""
for port in 5190 5191; do
  base="http://127.0.0.1:$port/"
  if ! lsof -nP -iTCP:$port -sTCP:LISTEN -t >/dev/null 2>&1; then
    if [[ -z "$available" ]]; then available=$port; fi
  elif workspace_is_running; then
    echo "MacroPulse 已在运行。 $base"
    if $auto_open; then open "$base"; fi
    exit 0
  fi
done
if [[ -z "$available" ]]; then
  echo "5190 和 5191 正在使用。未停止任何进程。"
  exit 1
fi
port=$available
base="http://127.0.0.1:$port/"
if [[ "$port" == 5191 ]]; then
  echo "5190 正在使用，改用 5191。不同端口的收藏和判断记录分开保存。"
fi
if [[ ! -x "$python" ]] || ! command -v npm >/dev/null || ! command -v node >/dev/null; then
  echo "请检查 MACROPULSE_PYTHON、Node.js 和 npm。本机使用 Python 3.13 与 Node.js 24。"
  exit 1
fi
export PYTHONPATH="$root/src:$root"
export PYTHONDONTWRITEBYTECODE=1
(
  cd web
  if [[ ! -x node_modules/.bin/vite || ! -x node_modules/.bin/tsc ]]; then
    npm ci --prefer-offline --no-audit --no-fund
  fi
  npm run build
)
echo "MacroPulse 工作台 $base"
echo "保持此窗口开启。按 Control+C 停止本窗口的服务。"
if $auto_open; then
  (for attempt in {1..50}; do
    if workspace_is_running; then open "$base"; exit 0; fi
    sleep 0.2
  done) &
fi
export MACROPULSE_API_URL="http://127.0.0.1:8001" MACROPULSE_ALLOW_LEGACY_API="${MACROPULSE_ALLOW_LEGACY_API:-1}"
exec "$python" -m web.combined --port "$port"
