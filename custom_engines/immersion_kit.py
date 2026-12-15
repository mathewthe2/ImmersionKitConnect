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


def _media_url(value):
    """Accept both URL strings and the object-shaped media values returned by API variants."""
    if isinstance(value, str):
        candidate = value.strip()
        return candidate if candidate.startswith(("https://", "http://")) else ""
    if isinstance(value, dict):
        for key in ("url", "src", "image_url", "sound_url", "original_url",
                    "proxy_url", "download_url", "path"):
            candidate = _media_url(value.get(key))
            if candidate:
                return candidate
    return ""


def _first_media_url(item, media, keys):
    for key in keys:
        candidate = _media_url(item.get(key))
        if candidate:
            return candidate
        candidate = _media_url(media.get(key))
        if candidate:
            return candidate
    return ""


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
        media = item.get("media") if isinstance(item.get("media"), dict) else {}

        image = _first_media_url(
            item, media, ("image_url", "image", "thumbnail_url", "thumbnail")
        )
        sound = _first_media_url(
            item, media, ("sound_url", "audio_url", "sound", "audio")
        )
        media_html = ""
        if image:
            media_html += (
                '<p><img loading="lazy" src="{}" alt="" '
                'style="max-width:100%;height:auto;display:block"></p>'
            ).format(html.escape(image, quote=True))
        if sound:
            audio_id = "ik-audio-{}".format(len(cards))
            media_html += (
                '<audio preload="none" id="{}" src="{}"></audio>'
                '<button type="button" class="ik-play-audio" data-audio-id="{}">'
                '▶ Play audio</button>'
            ).format(audio_id, html.escape(sound, quote=True), audio_id)

        cards.append(
            "<article style='padding:10px 0;border-bottom:1px solid #888'>"
            "<div style='font-size:0.85em;opacity:.7'>{}</div>"
            "<p>{}</p><p>{}</p>{}</article>".format(
                title, sentence, translation, media_html
            )
        )

    if not cards:
        return header + "<p>No renderable results.</p>"

    script = """
    <script>
    (function () {
      if (window.__ikMediaControlsInstalled) return;
      window.__ikMediaControlsInstalled = true;
      document.addEventListener('click', function(event) {
        const button = event.target.closest
          ? event.target.closest('.ik-play-audio') : null;
        if (!button) return;
        const audio = document.getElementById(button.getAttribute('data-audio-id'));
        if (!audio) return;
        if (!audio.paused) {
          audio.pause();
          button.textContent = '▶ Play audio';
          return;
        }
        document.querySelectorAll('audio').forEach(function(other) {
          if (other !== audio) {
            other.pause();
            const otherButton = document.querySelector(
              '.ik-play-audio[data-audio-id="' + other.id + '"]'
            );
            if (otherButton) otherButton.textContent = '▶ Play audio';
          }
        });
        audio.play().then(function() {
          button.textContent = '❚❚ Pause audio';
        }).catch(function() {
          button.textContent = '▶ Play audio';
        });
        audio.onended = function() { button.textContent = '▶ Play audio'; };
        audio.onerror = function() { button.textContent = '▶ Play audio'; };
      });
    })();
    </script>
    """
    return header + "".join(cards) + script
