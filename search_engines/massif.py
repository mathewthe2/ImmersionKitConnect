"""Massif Japanese example-sentence search engine."""
import html
from html.parser import HTMLParser
import json
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen


ENGINE = {
    "id": "massif",
    "name": "Massif",
    "description": "Search Japanese example sentences indexed by Massif.",
    "enabled_by_default": True,
    "settings": [
        {
            "key": "limit",
            "label": "Results per batch",
            "type": "number",
            "default": 10,
            "description": "Number of additional results to load at a time (1–100).",
        },
    ],
}

API_URL = "https://massif.la/ja/search"
MAX_RESULTS = 10000


class _HighlightParser(HTMLParser):
    """Preserve Massif's emphasis tags while escaping all response text."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "em":
            self.parts.append(
                "<mark style='background:#ffe58a;color:#222;border-radius:2px;padding:0 1px'>"
            )
        elif tag.lower() == "strong":
            self.parts.append("<strong>")

    def handle_endtag(self, tag):
        if tag.lower() == "em":
            self.parts.append("</mark>")
        elif tag.lower() == "strong":
            self.parts.append("</strong>")

    def handle_data(self, data):
        self.parts.append(html.escape(data, quote=True))


def _highlighted_text(value, fallback):
    if not isinstance(value, str) or not value:
        return html.escape(str(fallback or ""), quote=True)
    parser = _HighlightParser()
    try:
        parser.feed(value)
        parser.close()
        return "".join(parser.parts)
    except Exception:
        return html.escape(str(fallback or ""), quote=True)


def _source_html(source):
    if not isinstance(source, dict):
        return ""
    title = str(source.get("title") or "").strip()
    url = str(source.get("url") or "").strip()
    published = str(source.get("publish_date") or "").strip()
    if not title and not published:
        return ""

    label = html.escape(title or "Source", quote=True)
    parsed = urlparse(url)
    if url and parsed.scheme in ("http", "https") and parsed.netloc:
        label = '<a href="{}">{}</a>'.format(html.escape(url, quote=True), label)
    details = [label]
    if published:
        details.append(html.escape(published, quote=True))
    return (
        "<div class='massif-source' style='font-size:0.85em;opacity:.75;"
        "margin-top:5px'>Source: {}</div>"
    ).format(" · ".join(details))


def _render_result(item, index):
    if not isinstance(item, dict):
        return ""
    sentence = _highlighted_text(
        item.get("highlighted_html"),
        item.get("text", ""),
    )
    if not sentence:
        return ""

    source = _source_html(item.get("sample_source"))
    source_count = item.get("source_count")
    token_groups = item.get("tokens") or []
    token_count = sum(
        len(group) for group in token_groups if isinstance(group, list)
    )
    metadata = ""
    if token_count:
        metadata += "<div style='font-size:0.8em;opacity:.65'>{} tokens</div>".format(
            token_count
        )
    if isinstance(source_count, int) and source_count > 1:
        metadata += "<div style='font-size:0.8em;opacity:.65'>{:,} occurrences</div>".format(
            source_count
        )
    return (
        "<article style='padding:10px 0;border-bottom:1px solid palette(mid)'>"
        "<p style='line-height:1.7'>{}</p>{}{}</article>"
    ).format(sentence, source, metadata)


def _fetch(query, max_results):
    params = urlencode({
        "q": query,
        "fmt": "json",
        "toks": "1",
        "maxres": max(1, min(MAX_RESULTS, int(max_results))),
    })
    request = Request(
        API_URL + "?" + params,
        headers={
            "Accept": "application/json",
            "User-Agent": "ImmersionKitConnect/1.0",
        },
    )
    with urlopen(request, timeout=15) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("results"), list)
    ):
        raise ValueError("Massif returned an unexpected search response.")
    return payload


def render(query, settings, max_results=None):
    """Fetch Massif JSON results and render the requested cumulative result count."""
    query = str(query or "").strip()
    if not query:
        return "<p>Enter a Japanese word or phrase to search Massif.</p>"

    values = dict(settings or {})
    try:
        batch_size = max(1, min(100, int(values.get("limit", 10))))
    except (TypeError, ValueError):
        batch_size = 10
    try:
        result_limit = max(
            1,
            min(MAX_RESULTS, int(max_results if max_results is not None else batch_size)),
        )
    except (TypeError, ValueError):
        result_limit = batch_size

    try:
        payload = _fetch(query, result_limit)
    except Exception as error:
        return "<p>Massif search failed: {}</p>".format(
            html.escape(str(error), quote=True)
        )

    results = payload["results"]
    try:
        total_hits = int(payload.get("hits", len(results)))
    except (TypeError, ValueError):
        total_hits = len(results)
    hits_limited = bool(payload.get("hits_limited"))
    cards = [
        card for card in (
            _render_result(item, index)
            for index, item in enumerate(results)
        ) if card
    ]
    header = (
        "<p><strong>{:,}</strong> matching sentences"
        " · <a href='https://massif.la/ja/'>Massif</a></p>"
    ).format(total_hits)
    if not cards:
        return header + "<p>No example sentences found for <strong>{}</strong>.</p>".format(
            html.escape(query, quote=True)
        )

    body = header + "".join(cards)
    has_more = len(results) >= result_limit and (
        hits_limited or total_hits > len(results)
    ) and result_limit < MAX_RESULTS
    if has_more:
        body += (
            "<div style='text-align:center;padding:12px'>"
            "<button type='button' data-massif-more='{}'>Show more</button>"
            "</div>"
        ).format(result_limit)
    return body
