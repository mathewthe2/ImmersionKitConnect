"""CUHK Humanum Lexi-CAN fixed URL iframe smoke-test engine."""

import html

ENGINE = {
    "id": "cuhk_lexican",
    "name": "CUHK Lexi-CAN",
    "description": "Test the CUHK Humanum Lexi-CAN iframe with a known working URL.",
    "enabled_by_default": True,
}

# Keep this exact URL fixed temporarily to isolate iframe/network behavior from
# query encoding and URL construction.
TEST_URL = (
    "https://humanum.arts.cuhk.edu.hk/Lexis/lexi-can/search.php?q=%A5%BB"
)


def render(query, settings):
    escaped_url = html.escape(TEST_URL, quote=True)
    return (
        '<div style="height:100%;min-height:420px">'
        '<iframe src="{}" title="CUHK Lexi-CAN results" '
        'style="width:100%;height:70vh;min-height:420px;border:0" '
        'referrerpolicy="no-referrer"></iframe>'
        '<p><a href="{}" target="_blank" rel="noopener noreferrer">'
        'Open CUHK Lexi-CAN in browser</a></p></div>'
    ).format(escaped_url, escaped_url)
