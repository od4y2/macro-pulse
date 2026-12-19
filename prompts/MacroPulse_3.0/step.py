"""Show one MacroPulse task from Git receipts. Read-only. No dependencies."""

import argparse
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
BRANCH = "codex/macropulse-v3"
IDS = tuple(f"P{n}" for n in range(7))
DONE = "DONE"


def require(value, reason):
    if not value:
        raise ValueError(reason)


def cards():
    start, run, plan = [
        (HERE / name).read_text(encoding="utf-8")
        for name in ("00_START.md", "RUN.md", "PLAN.md")
    ]
    parts = re.split(r"(?m)^## (P\d+) ", plan)[1:]
    require(tuple(parts[::2]) == IDS, "PLAN.md 卡号缺失、重复或乱序")
    require(tuple(re.findall(r"(?m)^\| (P\d+) \|", start)) == IDS, "启动表与卡片不符")
    require(start.count("~~~text") == 1, "应只有一条用户启动指令")
    for content in (start, run, plan):
        for name in re.findall(r"\]\(([^)]+)\)", content):
            if "://" not in name:
                require((HERE / name.split("#")[0]).is_file(), f"链接缺失 {name}")
    for field in (BRANCH, "MP3-Base:", "MP3-Next:", "git ls-remote", "git push"):
        require(field in run, f"缺少执行约定 {field}")
    result = {}
    for idx, (key, body) in enumerate(zip(parts[::2], parts[1::2])):
        for label in ("分工", "验收", "回退", "展示"):
            require(body.count(f"**{label}**") == 1, f"{key} 缺失或重复 {label}")
        following = (*IDS, DONE)[idx + 1]
        require(body.strip().endswith(f"下一步 {following}"), f"{key} 后继不符")
        result[key] = f"## {key} {body.strip()}"
    return result


def git(*args):
    return subprocess.check_output(
        ["git", *args], cwd=HERE, text=True, encoding="utf-8"
    ).strip()


def current():
    require(
        git("branch", "--show-current") == BRANCH,
        "请先按 RUN.md 定位集成树。脚本不会切换分支",
    )
    head = git("rev-parse", "HEAD")
    message = git("log", "-1", "--format=%B")
    trailers = subprocess.check_output(
        ["git", "interpret-trailers", "--parse"],
        cwd=HERE,
        input=message + "\n",
        text=True,
        encoding="utf-8",
    ).splitlines()
    nexts = [
        v.removeprefix("MP3-Next: ") for v in trailers if v.startswith("MP3-Next: ")
    ]
    bases = [
        v.removeprefix("MP3-Base: ") for v in trailers if v.startswith("MP3-Base: ")
    ]
    print(f"本地 {BRANCH} · {head[:12]}。先核对差异和远端，脚本不判定已推送。")
    if "MP3-" not in message:
        refs = git(
            "for-each-ref",
            "--points-at",
            head,
            "--format=%(refname)",
            "refs/remotes/origin/innovationlab-upgrade",
            "refs/remotes/origin/codex/macropulse-v3-prompts",
        ).splitlines()
        require(refs, "HEAD 缺少回执且非已知起点。核对历史，避免重做或跳步")
        return IDS[0]
    require(len(nexts) == 1 and nexts[0] in (*IDS, DONE), "下一卡回执缺失或不唯一")
    require(bases == [git("rev-parse", "HEAD^1")], "回执与第一父提交不一致")
    return nexts[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="仅离线检查提示包结构")
    mode.add_argument("--show", choices=IDS, help="仅预读一张卡，不更新进度")
    args = parser.parse_args()
    steps = cards()
    if args.check:
        print("OK · 1 条启动指令 · 7 张有序任务卡 · 回退、验收、展示与链接完整")
        return
    key = args.show or current()
    print(steps[key] if key != DONE else "DONE · 核实远端、未测项和体验入口后交付。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"未自动选卡，按 RUN.md 核对。{error}") from None
