set -eu
testfile="$PWD/publish/tests/hosted_cases.py"
build="$1"
shift
if [ "${1:-}" = --edition ]; then
    shift
    exec "$HOME/venvs/mp-dev/bin/python" -B publish/tests/edition_browser.py "$build/bundle" "$@"
elif [ "${1:-}" = --schedule ]; then
    shift
    testfile="$PWD/publish/tests/test_schedule.py"
    cd "$build/work"
elif [ "${1:-}" = --bundle ]; then
    cd "$build/bundle"
    shift
    testfile="$testfile::test_snapshot_without_ai"
else
    cd "$build/work"
fi
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD:$PWD/src"
"$HOME/venvs/mp-dev/bin/python" -m pytest -q -c /dev/null --rootdir=. --import-mode=importlib -p no:cacheprovider "$testfile" "$@"
