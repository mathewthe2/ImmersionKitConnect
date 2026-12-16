"""Nadeshiko Japanese example-sentence search engine."""
import html
import json
from urllib.parse import quote
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ENGINE = {
    "id": "nadeshiko",
    "name": "Nadeshiko",
    "description": "Search Japanese dialogue from anime, dramas, YouTube and audiobooks.",
    "enabled_by_default": True,
    "settings": [
        {
            "key": "api_key",
            "label": "API key",
            "type": "password",
            "default": "",
            "description": "Required by Nadeshiko's public API. Create a key on the Nadeshiko developer page.",
        },
        {
            "key": "limit",
            "label": "Results per search",
            "type": "number",
            "default": 10,
            "description": "Number of example sentences to request (1–50).",
        },
    ],
}

API_URL = "https://api.nadeshiko.co/v1/search"
TIMEOUT_SECONDS = 15
MAX_RESPONSE_BYTES = 2 * 1024 * 1024


def _escape(value):
    return html.escape(str(value or ""), quote=True)


def _safe_media_url(value):
    """Allow only absolute HTTP(S) media URLs from the API response."""
    from urllib.parse import urlparse

    value = str(value or "").strip()
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ""
    return value


def _render_segment(segment):
    if not isinstance(segment, dict):
        return ""

    japanese = segment.get("textJa") or {}
    english = segment.get("textEn") or {}
    urls = segment.get("urls") or {}
    ja = _escape(japanese.get("content"))
    en = _escape(english.get("content"))
    image_url = _safe_media_url(urls.get("imageUrl"))
    audio_url = _safe_media_url(urls.get("audioUrl"))
    video_url = _safe_media_url(urls.get("videoUrl"))
    media = (payload_media := None)

    media_name = _escape(segment.get("mediaPublicId") or "Nadeshiko")
    episode = segment.get("episode")
    episode_title = _escape(segment.get("episodeTitle"))
    try:
        episode_label = "Episode {}".format(int(episode)) if episode is not None else ""
    except (TypeError, ValueError):
        episode_label = ""
    if episode_title:
        episode_label = "{} · {}".format(episode_label, episode_title) if episode_label else episode_title

    try:
        start_ms = max(0, int(segment.get("startTimeMs", 0)))
    except (TypeError, ValueError):
        start_ms = 0
    seconds = start_ms // 1000
    timestamp = "{}:{:02d}".format(seconds // 60, seconds % 60)

    image = ""
    if image_url:
        image = (
            '<a href="{0}" target="_blank" rel="noopener noreferrer">'
            '<img src="{0}" alt="Scene from {1}" loading="lazy" '
            'style="display:block;width:100%;max-height:220px;object-fit:cover;'
            'border-radius:6px;margin:0 0 8px"></a>'
        ).format(_escape(image_url), media_name)

    audio = ""
    if audio_url:
        audio = (
            '<audio controls preload="none" style="width:100%;margin-top:8px">'
            '<source src="{}"></audio>'
        ).format(_escape(audio_url))

    video_link = ""
    if video_url:
        video_link = (
            ' · <a href="{}" target="_blank" rel="noopener noreferrer">Video</a>'
        ).format(_escape(video_url))

    metadata = " · ".join(
        part for part in (media_name, _escape(episode_label), timestamp) if part
    )

    return (
        "<article style='padding:12px 0;border-bottom:1px solid var(--border, #8885)'>"
        "{image}"
        "<div style='font-size:1.12em;line-height:1.8;margin:5px 0'>{ja}</div>"
        "{english}"
        "<div style='font-size:.82em;opacity:.72;margin-top:7px'>"
        "{metadata}{video}</div>"
        "{audio}</article>"
    ).format(
        image=image,
        ja=ja or "<em>No Japanese text available.</em>",
        english=("<div style='opacity:.82;margin-top:3px'>{}</div>".format(en) if en else ""),
        metadata=metadata,
        video=video_link,
        audio=audio,
    )


def _fetch(query, api_key, take):
    body = {
        "query": {"search": query},
        "take": max(1, min(50, int(take))),
        "include": ["media"],
    }
    request = Request(
        API_URL,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": "Bearer {}".format(api_key),
            "User-Agent": "ImmersionKitConnect/1.0",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("Nadeshiko response exceeded the 2 MiB safety limit.")
        payload = json.loads(raw.decode("utf-8"))
    except HTTPError as error:
        try:
            raw = error.read(64 * 1024)
            detail = json.loads(raw.decode("utf-8"))
        except Exception:
            detail = {}
        message = detail.get("detail") or detail.get("title") or str(error)
        code = detail.get("code")
        if error.code == 401:
            message = "Nadeshiko rejected the API key. Check it in Search Engines → Nadeshiko Settings."
        elif error.code == 403:
            message = "The API key does not have permission to search media (READ_MEDIA)."
        elif error.code == 429:
            if code == "QUOTA_EXCEEDED":
                message = "Nadeshiko monthly API quota has been exhausted."
            else:
                message = "Nadeshiko rate limit reached. Wait a moment before searching again."
        elif error.code == 503:
            message = "Nadeshiko search is temporarily busy. Please try again shortly."
        raise RuntimeError(message)
    except URLError as error:
        raise RuntimeError("Could not connect to Nadeshiko: {}".format(error.reason))

    if not isinstance(payload, dict) or not isinstance(payload.get("segments"), list):
        raise ValueError("Nadeshiko returned an unexpected search response.")
    return payload


def render(query, settings):
    """Search Nadeshiko and return popup-ready HTML."""
    query = str(query or "").strip()
    if not query:
        return "<p>Enter a Japanese word or phrase to search Nadeshiko.</p>"

    values = dict(settings or {})
    api_key = str(values.get("api_key") or "").strip()
    if not api_key:
        return (
            "<p>Nadeshiko requires an API key to search.</p>"
            "<p>Open <strong>Tools → Add-ons → ImmersionKitConnect → "
            "Config</strong> is not needed; use <strong>Settings → Search Engines "
            "→ Nadeshiko → Settings</strong> to add your key.</p>"
            "<p><a href='https://nadeshiko.co/docs/api/index.html' "
            "target='_blank' rel='noopener noreferrer'>Nadeshiko API documentation</a></p>"
        )

    try:
        take = max(1, min(50, int(values.get("limit", 10))))
    except (TypeError, ValueError):
        take = 10

    try:
        payload = _fetch(query, api_key, take)
    except Exception as error:
        return "<p>Nadeshiko search failed: {}</p>".format(_escape(error))

    segments = payload["segments"]
    pagination = payload.get("pagination") or {}
    try:
        total = int(pagination.get("estimatedTotalHits", len(segments)))
    except (TypeError, ValueError):
        total = len(segments)
    relation = pagination.get("estimatedTotalHitsRelation")
    count_label = "{:,} matching segments".format(total)
    if relation == "AT_LEAST":
        count_label = "At least " + count_label

    header = (
        "<p><strong>{}</strong> · "
        "<a href='https://nadeshiko.co/en/search?q={}' "
        "target='_blank' rel='noopener noreferrer'>Nadeshiko</a></p>"
    ).format(_escape(count_label), quote(query, safe=""))

    cards = "".join(_render_segment(item) for item in segments)
    if not cards:
        return header + "<p>No example sentences found for <strong>{}</strong>.</p>".format(_escape(query))

    more = ""
    if pagination.get("hasMore"):
        more = (
            "<p style='font-size:.85em;opacity:.7'>More results are available on "
            "<a href='https://nadeshiko.co/en/search' target='_blank' "
            "rel='noopener noreferrer'>Nadeshiko</a>.</p>"
        )
    return header + cards + more
