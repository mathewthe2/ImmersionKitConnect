"""CUHK Humanum Lexi-CAN Cantonese dictionary webpage search."""
from ..engines.registry import render_webpage_template

ENGINE = {
    "id": "cuhk_lexican",
    "name": "CUHK Lexi-CAN",
    "description": "Search the CUHK Humanum Lexi-CAN Cantonese dictionary.",
    "enabled_by_default": True,
}


def render(query, settings):
    return render_webpage_template(
        query,
        "https://humanum.arts.cuhk.edu.hk/Lexis/lexi-can/search.php?q={q}",
    )
