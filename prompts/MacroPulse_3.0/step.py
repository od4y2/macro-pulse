"""Read one MacroPulse task from the v1.1 Git history. No writes or network."""

import argparse
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
BRANCH = "codex/macropulse-v3"
PACK_REF = f"refs/remotes/origin/{BRANCH}-prompts"
PREVIOUS_PACK = "01381f95d8ba6cf5c77d123ea6bcf196d751211e"
MARKER = "MP3-Pack: 1.1"
IDS = tuple(f"P{n}" for n in range(7))
DONE = "DONE"
STEPS = (*IDS, DONE)
RECEIPT = re.compile(
    r"MP3-Base: (?P<base>[a-f0-9]{40})\n"
    r"MP3-Action: (?P<action>part|advance|rollback (?P<target>[a-f0-9]{40}))\n"
    r"MP3-Checks: PASS [^\s<>][^\n]*\n"
    r"MP3-Next: (?P<next>P[0-6]|DONE)"
)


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
        require("v1.1" in content.partition("\n")[0], "提示包文档版本不一致")
        for name in re.findall(r"\]\(([^)]+)\)", content):
            if "://" not in name:
                require((HERE / name.split("#")[0]).is_file(), f"链接缺失 {name}")
    for field in (
        BRANCH,
        MARKER,
        "MP3-Base:",
        "MP3-Action:",
        "MP3-Checks: PASS",
        "MP3-Next:",
        "git ls-remote",
        "git push",
    ):
        require(field in run, f"缺少执行约定 {field}")
    result = {}
    for idx, (key, body) in enumerate(zip(parts[::2], parts[1::2])):
        for label in ("分工", "验收", "回退", "展示"):
            require(body.count(f"**{label}**") == 1, f"{key} 缺失或重复 {label}")
        following = STEPS[idx + 1]
        require(body.strip().endswith(f"下一步 {following}"), f"{key} 后继不符")
        result[key] = f"## {key} {body.strip()}"
    return result


def git(*args):
    return subprocess.check_output(
        ["git", "--no-optional-locks", "--no-replace-objects", *args],
        cwd=HERE,
        text=True,
        encoding="utf-8",
    ).removesuffix("\n")


def history(head):
    # The remote prompt branch may advance. Pin its first release after v1.0.
    releases = git(
        "rev-list", "--first-parent", "--reverse", f"{PREVIOUS_PACK}..{PACK_REF}"
    ).splitlines()
    require(releases, "请先核对并获取 v1.1 提示包分支")
    anchor = releases[0]
    require(
        git("show", "-s", "--format=%P", anchor) == PREVIOUS_PACK,
        "提示包起点的父提交不符",
    )
    marker = git("show", "-s", "--format=%B", anchor).rstrip("\n")
    body, _, footer = marker.rpartition("\n\n")
    require(
        footer == MARKER and not re.search(r"(?im)^\s*mp3-", body),
        "提示包版本标记不符或重复",
    )
    require(
        git("log", "-1", "--first-parent", "--format=%H", head, "--", ".") == anchor,
        "集成历史未从指定提示包开始，或曾修改提示包",
    )
    require(
        not git("status", "--porcelain", "--untracked-files=all", "--", "."),
        "提示包目录有本地变更，请核对受信版本",
    )
    # NUL separators keep multiline commit bodies separate from Git metadata.
    raw = git(
        "log",
        "--first-parent",
        "--reverse",
        "--no-show-signature",
        "-z",
        "--format=%H%x00%P%x00%T%x00%B",
        f"{PREVIOUS_PACK}..{head}",
    )
    fields = raw.removesuffix("\0").split("\0")
    require(len(fields) % 4 == 0 and fields[0] == anchor, "集成树起点不符")
    return (fields[i : i + 4] for i in range(0, len(fields), 4))


def replay(commits):
    """Track valid restore points. A rollback retires the discarded suffix."""
    first, _, tree, _ = next(commits)
    active = {first: (tree, IDS[0])}
    previous, step = first, IDS[0]
    for sha, parents, tree, message in commits:
        prefix = f"{sha[:12]} · "
        require(parents == previous, prefix + "非连续单父提交")
        body, _, footer = message.rstrip("\n").rpartition("\n\n")
        title = body.partition("\n")[0]
        require(re.fullmatch(rf"\[MP3 {step}\] \S.*", title), prefix + "当前卡标题不符")
        require(not re.search(r"(?im)^\s*mp3-", body), prefix + "正文夹带回执")
        receipt = RECEIPT.fullmatch(footer)
        require(receipt, prefix + "回执缺失、重复、格式错误或未标明检查通过")
        require(receipt["base"] == previous, prefix + "起点与父提交不一致")
        target = receipt["target"]
        if target:
            require(
                target in active and target != previous, prefix + "回退目标不在有效历史"
            )
            saved_tree, restored = active[target]
            require(
                tree == saved_tree and restored != DONE, prefix + "回退内容或目标不符"
            )
            require(STEPS.index(restored) <= STEPS.index(step), prefix + "禁止向前回退")
            while next(reversed(active)) != target:
                active.popitem()
            step = restored
        else:
            require(step != DONE, prefix + "DONE 后只可显式回退")
            if receipt["action"] == "advance":
                step = STEPS[STEPS.index(step) + 1]
        require(receipt["next"] == step, prefix + f"下一卡应为 {step}")
        active[sha] = (tree, step)
        previous = sha
    return step


def current():
    require(
        git("branch", "--show-current") == BRANCH,
        "请先按 RUN.md 定位集成树。脚本不会切换分支",
    )
    head = git("rev-parse", "HEAD")
    step = replay(history(head))
    require(git("rev-parse", "HEAD") == head, "检查期间 HEAD 已变化")
    print(f"本地 {BRANCH} · {head[:12]}。仅核对回执顺序，验收证据和远端另核。")
    return step


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="仅离线检查提示包结构")
    mode.add_argument("--show", choices=IDS, help="仅预读一张卡，不更新进度")
    args = parser.parse_args()
    steps = cards()
    if args.check:
        print("OK · v1.1 · 1 条启动指令 · 7 张有序任务卡 · 回退、验收、展示与链接完整")
        return
    key = args.show or current()
    print(steps[key] if key != DONE else "DONE · 核实远端、未测项和体验入口后交付。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"未自动选卡，按 RUN.md 核对。{error}") from None
