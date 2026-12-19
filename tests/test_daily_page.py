import json
from html.parser import HTMLParser

from macropulse.daily.page import render


class PageParser(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self.details = set()
        self.text = []
        self.data = ""
        self.in_data = False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a":
            self.links.append(attrs["href"])
        if tag == "details" and "id" in attrs:
            self.details.add("#" + attrs["id"])
        if tag == "script" and attrs.get("id") == "issue-data":
            self.in_data = True

    def handle_data(self, data):
        if self.in_data:
            self.data = data
        else:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_data = False


def _entry(ident, title, **kwargs):
    return {
        "id": ident,
        "source": "nbs",
        "org": "国家统计局",
        "region": "中国",
        "topic": "产业价格",
        "published": "2026-12-14T09:30:00+08:00",
        "day": "2026-12-14",
        "title": title,
        "fact": "上涨品种从 7 种增至 19 种。",
        "why": "上涨面扩大。",
        "caveat": "更多品种仍然降价。",
        "next": "等待下一旬公告。",
        "urls": ["https://example.org/release"],
        "kind": "signal",
        "metric": "breadth",
        "values": {"share": 38, "previous": 14, "delta": 24},
        "trend": [],
        "badge": "首期",
        "first": "2026-12-19 08:00",
        "stale": False,
    } | kwargs


def _issue(*entries):
    return {
        "stamp": "2026-12-19 08:00",
        "made": "2026-12-19 08:01",
        "status": "部分来源未完成",
        "baseline": True,
        "lead": "上涨范围扩大，继续关注下一旬数据。",
        "major": [],
        "signals": [],
        "entries": list(entries),
        "links": [],
        "sources": [
            {
                "name": "国家统计局",
                "key": "nbs",
                "status": "正常",
                "detail": "",
                "count": 1,
            },
            {
                "name": "欧洲央行",
                "key": "ecb",
                "status": "失败",
                "detail": "连接失败",
                "count": 0,
            },
        ],
        "new_count": 0,
        "revised_count": 0,
        "tracking": [],
    }


def test_links_connect_to_collapsible_evidence_and_show_both_tests():
    bread = _entry("nbs:breadth", "涨价品种增加")
    ppi = _entry(
        "nbs:ppi",
        "出厂价变化",
        metric="ppi",
        values={"mom": -0.3, "buying": 0.4, "gap": 0.7, "unmapped_metric": 11},
    )
    issue = _issue(bread, ppi)
    issue["signals"] = [bread["id"]]
    issue["links"] = [
        {
            "id": "china",
            "title": "涨价会扩散吗？",
            "relation": "跨频率对照",
            "evidence": [bread["id"], ppi["id"]],
            "hypothesis": "部分行业先于总量转向。",
            "alternative": "短期供应冲击。",
            "support": "涨价扩散到更多类别。",
            "weaken": "上涨品种回落至 7 种。",
            "next": "下一旬和下个月的发布。",
            "state": "待观察",
            "update": "首期提出。",
        }
    ]
    html = render(issue, [])
    parsed = PageParser(html)
    assert len(parsed.details) == 2
    assert parsed.details <= set(parsed.links)
    assert "什么会支持" in html and "什么会削弱" in html
    assert "短期供应冲击。" in html and "上涨品种回落至 7 种。" in html
    assert "上海时间截止" in html and "欧洲央行有缺口" in html
    assert "<figcaption>上涨品种占比</figcaption>" in html
    assert "<td>24 个百分点</td>" in html and "<td>0.4%</td>" in html
    assert "unmapped_metric" not in "".join(parsed.text)
    assert json.loads(parsed.data) == issue


def test_dynamic_content_stays_in_text_and_links_are_restricted():
    payload = '</script><script>alert("untrusted")</script>'
    issue = _issue(
        _entry(
            'id"<>',
            payload,
            urls=[
                "javascript:alert(1)",
                "http://example.org/doc",
                "//example.org/doc",
                "https://example.org\\@somewhere.org/a",
                "https://example.org/real?a=1&b=2",
            ],
        )
    )
    issue["lead"] = payload
    issue["sources"][0]["detail"] = payload
    html = render(
        issue,
        [
            {"file": "2026-12-18-080000-abcdef.html", "label": payload},
            {"file": "../2026-12-17.html", "label": "拒绝跨目录"},
            {"file": '2026-12-17.html" onclick="alert(0)', "label": "拒绝属性注入"},
        ],
    )
    parsed = PageParser(html)
    assert payload not in html
    assert payload in parsed.text
    assert json.loads(parsed.data) == issue
    assert "2026-12-18-080000-abcdef.html" in parsed.links
    assert "../2026-12-17.html" not in parsed.links
    assert [link for link in parsed.links if link.startswith("https://")] == [
        "https://example.org/real?a=1&b=2"
    ]
    assert not any(
        link.startswith(("javascript:", "http:", "//")) for link in parsed.links
    )
