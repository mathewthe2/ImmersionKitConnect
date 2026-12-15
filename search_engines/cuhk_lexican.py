"""CUHK Humanum Lexi-CAN Cantonese dictionary webpage search."""
import html
from urllib.parse import quote_from_bytes

ENGINE = {
    "id": "cuhk_lexican",
    "name": "CUHK Lexi-CAN",
    "description": "Search the CUHK Humanum Lexi-CAN Cantonese dictionary.",
    "enabled_by_default": True,
}


def render(query, settings):
    url = (
        "https://humanum.arts.cuhk.edu.hk/Lexis/lexi-can/search.php?q="
        + quote_from_bytes(str(query or "").strip().encode("big5"), safe="")
    )
    escaped_url = html.escape(url, quote=True)
    return (
        '<div style="height:100%;min-height:420px">'
        '<iframe src="{}" title="CUHK Lexi-CAN results" '
        'style="width:100%;height:70vh;min-height:420px;border:0" '
        'referrerpolicy="no-referrer"></iframe>'
        '<p><a href="{}" target="_blank" rel="noopener noreferrer">'
        'Open CUHK Lexi-CAN in browser</a></p></div>'
    ).format(escaped_url, escaped_url)
