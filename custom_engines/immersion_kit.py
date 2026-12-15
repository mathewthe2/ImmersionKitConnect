"""Immersion Kit search engine for the reviewer popup."""
import html
import json
from urllib.parse import urlencode, quote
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
MEDIA_BASE = "https://immersionkit.s3.bhs.io.cloud.ovh.net"


def _media_url(value):
    """Only accept an absolute media URL returned by the Immersion Kit API."""
    if isinstance(value, str):
        candidate = value.strip()
        if candidate.startswith(("https://", "http://")):
            return candidate
    if isinstance(value, dict):
        for key in ("url", "src", "href"):
            candidate = _media_url(value.get(key))
            if candidate:
                return candidate
    return ""


def _media_fields(item):
    """Read the API's documented image/sound fields, including URL wrappers."""
    image = _media_url(item.get("image"))
    sound = _media_url(item.get("sound"))
    # Accept explicit aliases for compatible API responses, but never
    # manufacture an object-storage URL from an index ID or guessed title.
    image = image or _media_url(item.get("image_url")) or _media_url(item.get("thumbnail_url"))
    sound = sound or _media_url(item.get("sound_url")) or _media_url(item.get("audio_url"))
    return image, sound



def _build_media_url(filename, category, deck_title, bucket=MEDIA_BASE):
    """Build the exact object key used by ik-turbo: media/category/title/media/file."""
    filename = str(filename or "").strip()
    category = str(category or "").strip()
    deck_title = str(deck_title or "").strip()
    if not filename or not category or not deck_title:
        return ""
    parts = ("media", category, deck_title, "media", filename)
    return bucket.rstrip("/") + "/" + "/".join(quote(part, safe="") for part in parts)


def _media_fields(item, metadata=None):
    """Resolve absolute API URLs or filename fields using ik-turbo index metadata."""
    image = _media_url(item.get("image"))
    sound = _media_url(item.get("sound"))
    image = image or _media_url(item.get("image_url")) or _media_url(item.get("thumbnail_url"))
    sound = sound or _media_url(item.get("sound_url")) or _media_url(item.get("audio_url"))

    meta = (metadata or {}).get(str(item.get("title") or ""), {})
    category = item.get("category") or meta.get("category")
    deck_title = meta.get("title") or item.get("deck_title") or item.get("deck")
    if not image:
        image = _build_media_url(item.get("image"), category, deck_title)
    if not sound:
        sound = _build_media_url(item.get("sound"), category, deck_title)
    return image, sound


def _fetch_index_metadata(api_key=""):
    request = Request(
        API_BASE + "/index_meta",
        headers={"Accept": "application/json", "User-Agent": "ImmersionKitConnect"},
    )
    if api_key:
        request.add_header("X-API-Key", api_key)
    try:
        with urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
        data = payload.get("data", {}) if isinstance(payload, dict) else {}
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}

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
        # Older FastAPI deployments expose the camelCase parameter.
        "showUrlInMedia": "true",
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

    # Older FastAPI deployments ignore show_url_in_media and return media filenames.
    # Fetch index metadata only when at least one result needs filename resolution.
    needs_metadata = any(
        isinstance(item, dict)
        and any(item.get(field) and not _media_url(item.get(field))
                for field in ("image", "sound"))
        for item in examples[:limit]
    )
    metadata = _fetch_index_metadata(api_key) if needs_metadata else {}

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
        image_url, sound_url = _media_fields(item, metadata)

        media_html = ""
        if image_url:
            media_html += (
                '<p class="ik-media-image-wrap">'
                '<img class="ik-media-image" loading="lazy" src="{}" alt="" '
                'style="max-width:100%;height:auto;display:block">'
                '</p>'
            ).format(html.escape(image_url, quote=True))
        if sound_url:
            media_html += (
                '<p><button type="button" class="ik-play-audio" '
                'data-audio-url="{}">▶ Play audio</button>'
                '<span class="ik-audio-status" aria-live="polite"></span></p>'
            ).format(html.escape(sound_url, quote=True))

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
      var activeAudio = null;
      var activeButton = null;

      document.addEventListener('click', function(event) {
        var button = event.target.closest
          ? event.target.closest('.ik-play-audio') : null;
        if (!button) return;

        event.preventDefault();
        var url = button.getAttribute('data-audio-url') || '';
        var status = button.parentElement.querySelector('.ik-audio-status');
        if (!url) return;

        if (activeAudio && activeButton === button) {
          activeAudio.pause();
          activeAudio.currentTime = 0;
          activeAudio = null;
          activeButton = null;
          button.textContent = '▶ Play audio';
          return;
        }

        if (activeAudio) {
          activeAudio.pause();
          activeAudio.currentTime = 0;
          if (activeButton) activeButton.textContent = '▶ Play audio';
        }

        var audio = new Audio(url);
        activeAudio = audio;
        activeButton = button;
        if (status) status.textContent = '';

        audio.onended = function() {
          if (activeAudio === audio) {
            activeAudio = null;
            activeButton = null;
            button.textContent = '▶ Play audio';
          }
        };
        audio.onerror = function() {
          if (activeAudio === audio) {
            activeAudio = null;
            activeButton = null;
            button.textContent = '▶ Play audio';
            if (status) status.textContent = ' Audio could not be loaded';
          }
        };

        var playback = audio.play();
        if (playback && playback.then) {
          playback.then(function() {
            button.textContent = '❚❚ Pause audio';
          }).catch(function() {
            if (activeAudio === audio) {
              activeAudio = null;
              activeButton = null;
            }
            button.textContent = '▶ Play audio';
            if (status) status.textContent = ' Playback failed';
          });
        } else {
          button.textContent = '❚❚ Pause audio';
        }
      }, true);

      document.addEventListener('error', function(event) {
        var image = event.target;
        if (image && image.classList && image.classList.contains('ik-media-image')) {
          var wrap = image.closest('.ik-media-image-wrap');
          if (wrap) wrap.remove();
        }
      }, true);
    })();
    </script>
    """
    return header + "".join(cards) + script
