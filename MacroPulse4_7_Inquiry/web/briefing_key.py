"""Private local key for the optional Beijing Bailian briefing only."""

import getpass
import os
import re
import stat
import sys
import warnings
from pathlib import Path
from tempfile import NamedTemporaryFile

KEY_FILE = Path(__file__).resolve().parents[1] / ".env.briefing.local"
FIELD = "MACROPULSE_BRIEFING_API_KEY="
MAX_FILE_BYTES = 512


class KeyFormatError(ValueError):
    """Only static, safe-to-display diagnostics. Never include the pasted value."""


def validate(key: str) -> str:
    if key.startswith("sk-sp-"):
        raise KeyFormatError(
            "这是编程套餐密钥。请到百炼北京区的 API Key 管理页创建通用密钥。"
        )
    if "Configure-Briefing.command" in key:
        raise KeyFormatError("粘贴的是启动命令。请重新复制百炼密钥后再粘贴。")
    if any(mark in key for mark in ("*", "…", "...", "•")):
        raise KeyFormatError("密钥已被遮挡。请复制创建时显示的完整密钥。")
    if not key.startswith("sk-"):
        raise KeyFormatError(
            "请只粘贴以 sk- 开头的完整密钥，保留原有标点，不要加引号。"
        )
    # Workspace keys such as sk-ws-… can have dot-separated segments.
    if not 19 <= len(key) <= MAX_FILE_BYTES - len(FIELD) - 1 or not re.fullmatch(
        r"sk-[A-Za-z0-9_~-]+(?:\.[A-Za-z0-9_~-]+)*={0,2}", key
    ):
        raise KeyFormatError(
            "密钥长度或字符异常。请从百炼重新复制完整密钥，不要手动修改。"
        )
    return key


def load_key(path: Path = KEY_FILE) -> str:
    # No shell evaluation, inherited environment or fallback to development keys.
    with open(path, "r", encoding="ascii", opener=_open_private) as stream:
        line = stream.read(MAX_FILE_BYTES + 1).strip()
    if not line.startswith(FIELD):
        raise ValueError("Missing briefing API key")
    return validate(line[len(FIELD) :])


def _open_private(path, flags):
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK)
    info = os.fstat(fd)
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
        or info.st_size > MAX_FILE_BYTES
    ):
        os.close(fd)
        raise ValueError("Expected a private local config file")
    return fd


def save_key(path: Path, key: str) -> None:
    validate(key)
    with NamedTemporaryFile(
        mode="w",
        dir=path.parent,
        prefix=".env.briefing-",
        suffix=".local",
        delete=False,
    ) as temp:
        try:
            temp.write(f"{FIELD}{key}\n")
            temp.flush()
            os.replace(temp.name, path)
        finally:
            Path(temp.name).unlink(missing_ok=True)


def main() -> int:
    if not sys.stdin.isatty():
        print("请在本机终端运行，输入时不会显示密钥。")
        return 1
    print("MacroPulse 宏观简报 · 阿里云百炼 · 北京 · qwen4-max")
    print("请使用你自己账户的按量计费通用 API Key。请勿使用编程套餐密钥。")
    print("https://bailian.console.aliyun.com/cn-beijing/model/settings/api-key")
    print("密钥仅保存在本项目的 .env.briefing.local。配置时不会调用模型。")
    if (
        KEY_FILE.exists()
        and input("替换已有的简报专用密钥？输入 YES 继续 ").strip() != "YES"
    ):
        return 0
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        while True:
            try:
                key = getpass.getpass(
                    "粘贴 API Key 并回车（隐藏输入，直接回车取消） "
                ).strip()
                if not key:
                    print("已取消，配置未更改。")
                    return 0
                save_key(KEY_FILE, key)
                break
            except getpass.GetPassWarning:
                print("当前终端无法隐藏输入，请使用系统终端。")
                return 1
            except KeyFormatError as exc:
                print(f"未保存。{exc}")
            except OSError:
                print("无法写入简报配置，请检查项目目录权限。")
                return 1
    print("已保存。重新预览本地模板即可读取。仅在手动确认调用后可能计费。")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        sys.exit(1)
