"""Immersion Kit search engine for the reviewer popup."""
import html
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ENGINE = {
    "id": "immersion-kit",
    "name": "Immersion Kit",
    "description": "Search Immersion Kit example sentences and media.",
    "enabled_by_default": True,
    "settings": [
        {"key": "api_key", "label": "API key (optional)", "type": "password",
         "default": "", "description": "Optional Immersion Kit API key."},
        {"key": "limit", "label": "Maximum results", "type": "number",
         "default": 10, "description": "Number of example sentences to request (1–50)."},
        {"key": "category", "label": "Category (optional)", "type": "text",
         "default": "", "description": "Optional category filter, such as anime, drama, or games."},
        {"key": "locale", "label": "Locale", "type": "text",
         "default": "detect", "description": "Use detect, jpn, or eng."},
    ],
}

API_BASE = "https://apiv2.immersionkit.com"


def render(query, settings):
    """Fetch and render search results as safe HTML for the embedded WebView."""
    query = str(query or "").strip()
    if not query:
        return "<p>Enter a word to search Immersion Kit.</p>"
    values = dict(settings or {})
    try:
        limit = max(1, min(50, int(values.get("limit", 10))))
    except (TypeError, ValueError):
        limit = 10
    params = {
        "q": query,
        "limit": limit,
        "show_url_in_media": "true",
        "is_get_count": "true",
        "locale": str(values.get("locale") or "detect"),
    }
    if str(values.get("category") or "").strip():
        params["category"] = str(values["category"]).strip()
    request = Request(
        API_BASE + "/search?" + urlencode(params),
        headers={"Accept": "application/json", "User-Agent": "ImmersionKitConnect"},
    )
    api_key = str(values.get("api_key") or "").strip()
    if api_key:
        request.add_header("X-API-Key", api_key)
    try:
        with urlopen(request, timeout=12) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as error:
        return "<p>Immersion Kit request failed: {}</p>".format(html.escape(str(error)))

    examples = payload.get("examples", []) if isinstance(payload, dict) else []
    counts = payload.get("category_count", {}) if isinstance(payload, dict) else {}
    total = (
        sum(value for value in counts.values() if isinstance(value, (int, float)))
        if isinstance(counts, dict) else 0
    )
    header = "<p><strong>{:,} sentences found</strong></p>".format(total)

    if not examples:
        return header + "<p>No Immersion Kit examples found for <strong>{}</strong>.</p>".format(
            html.escape(query)
        )

    cards = []
    for item in examples[:limit]:
        if not isinstance(item, dict):
            continue
        sentence = html.escape(str(
            item.get("sentence") or item.get("text") or item.get("content") or ""
        ))
        title = html.escape(str(
            item.get("title") or item.get("deck") or item.get("index") or "Immersion Kit"
        ))
        translation = html.escape(str(item.get("translation") or item.get("meaning") or ""))
        image_url = item.get("image") or ""
        sound_url = item.get("sound") or ""

        media_html = ""
        if image_url:
            media_html += (
                '<p class="ik-media-image-wrap">'
                '<img class="ik-media-image" loading="lazy" src="{}" alt="" '
                'style="max-width:100%;height:auto;display:block">'
                '</p>'
            ).format(html.escape(str(image_url), quote=True))
        if sound_url:
            media_html += (
                '<p><audio class="ik-media-audio" controls preload="none" '
                'src="{}" style="width:100%"></audio></p>'
            ).format(html.escape(str(sound_url), quote=True))
        cards.append(
            "<article style='padding:10px 0;border-bottom:1px solid #888'>"
            "<div style='font-size:0.85em;opacity:.7'>{}</div>"
            "<p>{}</p><p>{}</p>{}</article>".format(
                title, sentence, translation, media_html
            )
        )

    if not cards:
        return header + "<p>No renderable results.</p>"

    return header + "".join(cards)
