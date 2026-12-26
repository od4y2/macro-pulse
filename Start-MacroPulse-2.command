#!/bin/zsh
# Local candidate. No changes to the primary workspace, jobs or old browser data.
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export PYTHONPATH="$PWD/src:$PWD" PYTHONDONTWRITEBYTECODE=1
python="${MACROPULSE_PYTHON:-$HOME/venvs/mp-dev/bin/python}"
port=5175
url="http://127.0.0.1:$port/"
function candidate_is_running() {
  local pid
  for pid in $(lsof -nP -t -iTCP:$port -sTCP:LISTEN 2>/dev/null); do
    if lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | grep -Fxq "n$PWD" &&
      ps -p "$pid" -o args= | grep -Fq -- "-m web.server --candidate --port $port" &&
      curl --noproxy '*' --max-time 2 -fsS "${url}api/health" | grep -Fq '"app":"macropulse-workspace"'; then
      return 0
    fi
  done
  return 1
}
if lsof -nP -t -iTCP:$port -sTCP:LISTEN >/dev/null 2>&1; then
  if candidate_is_running; then
    echo "MacroPulse 2.0 已在运行。 $url"
    if [[ "${1:-}" != "--no-open" ]]; then open "$url"; fi
    exit 0
  fi
  echo "5175 已有其他服务。保留现有进程。"
  exit 1
fi
if [[ ! -x "$python" || ! -x web/node_modules/.bin/vite || ! -x web/node_modules/.bin/tsc ]]; then
  echo "请检查 Python 环境和 web 目录中的本机依赖。"
  exit 1
fi
(cd web && npm run build -- --outDir .cache/candidate)
echo "MacroPulse 2.0 本机候选 $url"
echo "请保留此窗口，按 Control+C 可停止候选服务。"
if [[ "${1:-}" != "--no-open" ]]; then
  (for attempt in {1..50}; do
    if candidate_is_running; then open "$url"; exit 0; fi
    sleep 0.2
  done) &
fi
exec "$python" -m web.server --candidate --port "$port"
