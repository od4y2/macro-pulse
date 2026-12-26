"""Offline text scan. Exit 0 clean, 1 findings, 2 incomplete. Never print matches."""

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

# Match entire documents so a quoted value may begin on the following line.
RULES = {
    "userinfo": re.compile(r"(?i)\b[a-z][a-z0-9+.-]*://[^/\s:@]+:([^/\s@]+)@"),
    "bare-userinfo": re.compile(r"(?<![\w/.:])\b[\w.-]+:([^/\s:@]+)@[\w.-]+"),
    "bearer": re.compile(r"(?i)\bbearer[ \t]+([a-z0-9._~+/-]{8,}=*)"),
    "keyblock": re.compile(r"(-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----)"),
    "provider": re.compile(
        r"\b(sk-[\w-]{18,}|gh[pousr]_\w{24,}|github_pat_[\w-]{30,}|"
        r"AKIA[A-Z0-9]{16}|xox[baprs]-[\w-]{12,}|npg_\w{12,}|AIza[\w-]{35})"
    ),
    "assignment": re.compile(
        r"""(?ix)(?<![\w-])(?:[\w-]+[_-])?(?:password|passwd|pgpassword|pwd|"""
        r"""api[_-]?key|secret|token|authorization|private[_-]?key|access[_-]?key)"""
        r"""["']?[ \t]*[:=](?!=)\s*["']?([^\s"'\x60,;#&)]+)"""
    ),
}
PLACEHOLDER = re.compile(
    r"(?i)(?:\*{3,}|redacted|\[redacted\]|<redacted>|<placeholder>|\$\{[a-z_]\w*\}|\$[a-z_]\w*)"
)


def findings(data):
    text = data.decode("utf-8-sig")
    for kind, regex in RULES.items():
        offset, line = 0, 1
        for match in regex.finditer(text):
            value = match[1]
            if PLACEHOLDER.fullmatch(value):
                continue
            line += text.count("\n", offset, match.start(1))
            offset = match.start(1)
            yield kind, value, line


def git(*args):
    return subprocess.run(
        ["git", *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ).stdout


def entries(raw):
    for record in raw.split(b"\0"):
        if record:
            meta, path = record.split(b"\t", 1)
            mode, kind, oid = meta.split()
            if kind != b"blob" or mode == b"120000":
                raise ValueError
            yield path, oid


def tree(ref):
    rev = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip()
    return rev.decode(), entries(git("ls-tree", "-rz", rev))


def staged():
    # Use the actual index (including a temporary GIT_INDEX_FILE from git commit).
    if git("ls-files", "-u"):
        raise ValueError
    changes = git(
        "diff",
        "--cached",
        "--no-ext-diff",
        "--no-renames",
        "--raw",
        "--no-abbrev",
        "-z",
        "--diff-filter=ACMT",
    ).split(b"\0")
    records = iter(changes[:-1])
    for meta, path in zip(records, records, strict=True):
        _, mode, old, new, _ = meta.split()
        if not mode.startswith(b"100"):
            raise ValueError
        yield path, new, old if old.strip(b"0") else None


def history():
    seen = set()
    for commit in git("rev-list", "--all").splitlines():
        for path, oid in entries(git("ls-tree", "-rz", commit)):
            if (path, oid) not in seen:
                seen.add((path, oid))
                yield path, oid, commit[:12].decode()


def inspect(path, data, old=b"", revision=""):
    if b"\0" in data:
        raise ValueError
    baseline = Counter((k, v) for k, v, _ in findings(old))
    counts = Counter(files=1)
    for kind, value, line in findings(data):
        if baseline[kind, value]:
            baseline[kind, value] -= 1
            counts["existing"] += 1
            continue
        counts["findings"] += 1
        print(
            json.dumps(
                {"path": path, "line": line, "category": kind, "commit": revision}
            )
        )
    return counts


def scan_blobs(items, index):
    counts = Counter()
    # One local Git process for large histories. Only candidate metadata is emitted.
    with subprocess.Popen(
        ["git", "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as proc:

        def read(oid):
            proc.stdin.write(oid + b"\n")
            proc.stdin.flush()
            actual, kind, size = proc.stdout.readline().split()
            if actual != oid or kind != b"blob":
                raise ValueError
            data = proc.stdout.read(int(size))
            if proc.stdout.read(1) != b"\n":
                raise ValueError
            return data

        for path, oid, other in items:
            data = read(oid)
            if not index and b"\0" in data:
                counts["binary_skipped"] += 1
                continue
            old = read(other) if index and other else b""
            counts.update(
                inspect(
                    path.decode(),
                    data,
                    old if b"\0" not in old else b"",
                    "" if index else other,
                )
            )
        proc.stdin.close()
        if proc.wait():
            raise ValueError
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--staged", action="store_true")
    modes.add_argument("--history", action="store_true")
    modes.add_argument("--tree")
    modes.add_argument("--file", type=Path)
    args = parser.parse_args()
    try:
        if args.file:
            counts = inspect(str(args.file), args.file.read_bytes())
        elif args.staged:
            counts = scan_blobs(staged(), True)
        elif args.history:
            counts = scan_blobs(history(), False)
        else:
            sha, files = tree(args.tree)
            counts = scan_blobs(((p, oid, sha) for p, oid in files), False)
    except (OSError, ValueError, subprocess.SubprocessError):
        print(
            "Scan incomplete: check input, Git index and text encoding.",
            file=sys.stderr,
        )
        return 2
    print(
        " ".join(
            f"{key}={counts[key]}"
            for key in ("files", "existing", "findings", "binary_skipped")
        )
    )
    return 1 if counts["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
