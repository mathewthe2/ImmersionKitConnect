"""Massif Japanese example-sentence search engine."""
import html
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ENGINE = {
    "id": "massif",
    "name": "Massif",
    "description": "Search Japanese example sentences indexed by Massif.",
    "enabled_by_default": True,
    "settings": [
        {
            "key": "limit",
            "label": "Maximum results",
            "type": "number",
            "default": 10,
            "description": "Maximum number of Massif sentences to display (1–50).",
        },
    ],
}

API_URL = "https://massif.la/ja/search"


def _escape(value):
    return html.escape(str(value or ""), quote=True)


def _render_result(item):
    if not isinstance(item, dict):
        return ""
    sentence = _escape(item.get("text", ""))
    highlighted_html = item.get("highlighted_html")
    if isinstance(highlighted_html, str) and highlighted_html:
        # Massif supplies this field as HTML. Do not trust arbitrary markup from
        # the response; use the plain-text sentence for the popup instead.
        sentence = sentence or _escape(highlighted_html)
    if not sentence:
        return ""

    token_groups = item.get("tokens") or []
    token_count = sum(len(group) for group in token_groups if isinstance(group, list))
    metadata = ""
    if token_count:
        metadata = "<div style='font-size:0.8em;opacity:.65'>{} tokens</div>".format(
            token_count
        )
    return (
        "<article style='padding:10px 0;border-bottom:1px solid palette(mid)'>"
        "<p style='line-height:1.7'>{}</p>{}</article>"
    ).format(sentence, metadata)


def render(query, settings):
    """Fetch Massif's documented JSON search response and render sentence cards."""
    query = str(query or "").strip()
    if not query:
        return "<p>Enter a Japanese word or phrase to search Massif.</p>"

    values = dict(settings or {})
    try:
        limit = max(1, min(50, int(values.get("limit", 10))))
    except (TypeError, ValueError):
        limit = 10

    params = urlencode({"q": query, "fmt": "json", "toks": "1"})
    request = Request(
        API_URL + "?" + params,
        headers={
            "Accept": "application/json",
            "User-Agent": "ImmersionKitConnect/1.0",
        },
    )
    try:
        with urlopen(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as error:
        return "<p>Massif search failed: {}</p>".format(_escape(error))

    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        return "<p>Massif returned an unexpected search response.</p>"

    results = payload["results"]
    cards = [card for card in (_render_result(item) for item in results[:limit]) if card]
    header = "<p><strong>{:,} results</strong> from <a href='https://massif.la/ja/'>Massif</a></p>".format(
        len(results)
    )
    if not cards:
        return header + "<p>No example sentences found for <strong>{}</strong>.</p>".format(
            _escape(query)
        )
    return header + "".join(cards)
