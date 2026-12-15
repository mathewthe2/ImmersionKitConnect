"""CUHK Humanum Lexi-CAN fixed URL navigation test engine."""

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
    return TEST_URL
