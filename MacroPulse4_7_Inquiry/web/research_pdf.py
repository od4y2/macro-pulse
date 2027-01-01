"""Print a server-rendered, verified report using a disposable local browser."""

import subprocess
from pathlib import Path
from threading import BoundedSemaphore

_RENDERER = Path(__file__).resolve().parent / "tools" / "research_pdf.cjs"
_SLOTS = BoundedSemaphore(2)


class RenderError(Exception):
    """The local PDF renderer was unavailable or did not finish."""


def render(html: str) -> bytes:
    if not _SLOTS.acquire(blocking=False):
        raise RenderError
    try:
        result = subprocess.run(
            ["node", str(_RENDERER)],
            input=html.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=35,
            check=True,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RenderError from exc
    finally:
        _SLOTS.release()
    pdf = result.stdout
    if not pdf.startswith(b"%PDF-") or not pdf.rstrip().endswith(b"%%EOF"):
        raise RenderError
    return pdf
