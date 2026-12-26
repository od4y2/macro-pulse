#!/bin/zsh
# Open the verified UI preview. Other MacroPulse ports and builds stay independent.
set -eu
setopt EXTENDED_GLOB
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export PYTHONPATH="$PWD/src:$PWD" PYTHONDONTWRITEBYTECODE=1
python="${MACROPULSE_PYTHON:-$HOME/venvs/mp-dev/bin/python}"
url="http://127.0.0.1:5176/"
function visual_is_running() {
  local pid
  for pid in $(lsof -nP -t -iTCP:5176 -sTCP:LISTEN 2>/dev/null); do
    if lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | grep -Fxq "n$PWD" &&
       ps -p "$pid" -o args= | grep -Fq 'macropulse-ui-v-5176' &&
       curl --noproxy '*' --max-time 2 -fsS "${url}api/health" | grep -Fq '"app":"macropulse-workspace"'; then
      return 0
    fi
  done
  return 1
}
if lsof -nP -t -iTCP:5176 -sTCP:LISTEN >/dev/null 2>&1; then
  if visual_is_running; then
    echo "MacroPulse 界面预览已在运行。 $url"
    if [[ "${1:-}" != "--no-open" ]]; then open "$url"; fi
    exit 0
  fi
  echo "5176 已被其他程序占用。现有服务仍在运行。"
  exit 1
fi
if [[ ! -x "$python" ]]; then
  echo "请检查 MacroPulse 本地 Python 环境。"
  exit 1
fi
pointer=web/.cache/visual-current.txt
name=''
if [[ -f "$pointer" ]]; then name=$(<"$pointer"); fi
if [[ "$name" != visual-[[:alnum:]-]## || ! -s "web/.cache/$name/site/index.html" ]]; then
  mkdir -p web/.cache
  run=$(mktemp -d "$PWD/web/.cache/visual-XXXXXXXX")
  (cd web && npm run build -- --outDir "$run/site")
  name=${run:t}
  print -r -- "$name" > "$pointer"
fi
export UI_RUN="$PWD/web/.cache/$name"
echo "MacroPulse 界面预览 $url"
echo "请保留此窗口。按 Control+C 可停止本次预览。"
if [[ "${1:-}" != "--no-open" ]]; then
  (for attempt in {1..60}; do
    if visual_is_running; then open "$url"; exit 0; fi
    sleep 0.25
  done) &
fi
exec "$python" -c '
from os import environ
from pathlib import Path
from web import server
run = Path(environ["UI_RUN"]).resolve()
assert run.parent == server.ROOT / ".cache" and run.name.startswith("visual-")
server.SITE = run / "site"
with server.ThreadingHTTPServer(("127.0.0.1", 5176), server.Handler) as http:
    http.store = server.Store(run / "batch.json")
    try:
        http.serve_forever()
    except KeyboardInterrupt:
        pass
' macropulse-ui-v-5176
