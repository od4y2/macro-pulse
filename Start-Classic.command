#!/bin/zsh
# Optional local fallback. This never changes the environment of the UI on 8160.
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
python="${MACROPULSE_PYTHON:-$HOME/venvs/mp-dev/bin/python}"
base=http://127.0.0.1:8161/
auto_open=true
if [[ "${1:-}" == "--no-open" ]]; then auto_open=false; fi
if lsof -nP -t -iTCP:8161 -sTCP:LISTEN >/dev/null 2>&1; then
  for pid in $(lsof -nP -t -iTCP:8161 -sTCP:LISTEN 2>/dev/null); do
    if lsof -a -p "$pid" -d cwd -Fn | grep -Fxq "n$PWD" &&
       curl --noproxy '*' -fsS --max-time 3 "${base}_stcore/health" | grep -q '^ok'; then
      echo "兼容工作台已在运行。 $base"
      if $auto_open; then open "$base"; fi
      exit 0
    fi
  done
  echo "端口被其他服务占用。未停止任何进程。"
  exit 1
fi
export PYTHONPATH="$PWD/src"
export PYTHONDONTWRITEBYTECODE=1
export MACROPULSE_API_URL=http://127.0.0.1:8001
export MACROPULSE_ALLOW_LEGACY_API=1
echo "兼容工作台 $base"
echo "合并版 API 默认使用免费模板。连接旧服务时请只浏览数据，旧版简报可能收费。"
if $auto_open; then
  (for attempt in {1..50}; do
    if curl --noproxy '*' -fs --max-time 2 "${base}_stcore/health" | grep -q '^ok'; then open "$base"; exit 0; fi
    sleep 0.2
  done) &
fi
exec "$python" -m streamlit run app/dashboard.py --server.address 127.0.0.1 --server.port 8161 --server.headless true --browser.gatherUsageStats false --server.fileWatcherType none
