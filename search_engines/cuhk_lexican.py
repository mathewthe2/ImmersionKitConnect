"""CUHK Humanum Lexi-CAN fixed URL navigation test engine."""

IS_WEBPAGE = True

ENGINE = {
    "id": "cuhk_lexican",
    "name": "CUHK Lexi-CAN",
    "description": "Open the CUHK Humanum Lexi-CAN URL directly in the popup.",
    "enabled_by_default": True,
}

# Keep this exact URL fixed temporarily to isolate direct navigation behavior from
# query encoding and URL construction.
TEST_URL = (
    "https://humanum.arts.cuhk.edu.hk/Lexis/lexi-can/search.php?q=%A5%BB"
)


def render(query, settings):
    return TEST_URL
