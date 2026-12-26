"""Render only verified, server-generated research HTML. No external resources."""
import os
import subprocess
import sys

def render_pdf(html):
    from web.research_pdf import RenderError
    try:
        result = subprocess.run(
            [sys.executable, "-I", __file__], input=html.encode(),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=40, check=True,
            env={"PATH": os.defpath, "LANG": "C.UTF-8", "HOME": "/tmp"},
        )
    except (OSError, subprocess.SubprocessError):
        raise RenderError from None
    pdf = result.stdout
    if not pdf.startswith(b"%PDF-") or not pdf.rstrip().endswith(b"%%EOF"):
        raise RenderError
    return pdf


if __name__ == "__main__":
    import re
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (28, 30))
    resource.setrlimit(resource.RLIMIT_AS, (650 * 1024**2, 650 * 1024**2))
    from weasyprint import HTML

    def deny(*args, **kwargs):
        raise ValueError("Network and local resource loading are disabled")

    html = sys.stdin.buffer.read().decode()
    # The HTML report intentionally hides disclosures when printed. Render their
    # entire contents as appendices, including every row of the raw sample.
    blocks = []
    def move(match):
        title = match[2] if match[1] != "records" else "全部配对值"
        blocks.append(f'<section class="{match[1]}"><h2>{title}</h2>{match[3]}</section>')
        return ""
    html = re.sub(r'<details class="(zoom|records)"><summary>(.*?)</summary>(.*?)</details>',
                  move, html, flags=re.S)
    style = """<style>
    @page {size:A4; margin:14mm 16mm 16mm;
      @bottom-left {content:"MacroPulse   /   研究札记"; color:#496765; font-size:9pt}
      @bottom-right {content:counter(page) "  /  " counter(pages); color:#496765; font-size:9pt}}
    body,main {font:10pt/1.55 "Noto Sans CJK SC",sans-serif}
    h1 {font-size:20pt} h2 {font-size:13pt} h1,h2,h3 {break-after:avoid}
    section.records {break-inside:auto} .records td,.records th {padding:2px 4px;font-size:8pt}
    table {width:100%;font-size:9pt} tr {break-inside:avoid} thead {display:table-header-group}
    svg {width:100%;height:86mm} code {font-size:8pt;overflow-wrap:anywhere} 
    </style>"""
    html = html.replace("</head>", style + "</head>").replace("</main>", "".join(blocks) + "</main>")
    sys.stdout.buffer.write(HTML(string=html, url_fetcher=deny).write_pdf())
