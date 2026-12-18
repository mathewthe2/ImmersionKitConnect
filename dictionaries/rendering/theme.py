from aqt.theme import theme_manager


def is_dictionary_dark_theme(theme="system"):
    """Resolve the selected appearance to a concrete light/dark palette."""
    selected = str(theme or "system").strip().lower()
    if selected not in {"system", "light", "dark"}:
        selected = "system"
    return selected == "dark" or (
        selected == "system" and bool(theme_manager.night_mode)
    )


def get_dictionary_theme_css(theme="system"):
    """Return dictionary colors for system, light, or dark appearance."""
    selected = str(theme or "system").strip().lower()
    if selected not in {"system", "light", "dark"}:
        selected = "system"

    dark = is_dictionary_dark_theme(selected)
    if dark:
        background = "#2b2b2b"
        foreground = "#eeeeee"
        muted = "#b8b8b8"
        border = "#555555"
        tag_border = "#777777"
        link = "#8ab4f8"
        color_scheme = "dark"
        media_css = (
            # Dictionary SVGs (kanji glyphs and stroke-order diagrams) are
            # commonly black paths on transparent backgrounds. Invert them
            # in dark mode so their strokes remain visible without changing
            # the source assets stored in the dictionary ZIP.
            ".ik-dictionary img.ik-dictionary-media{"
            "filter:invert(1) hue-rotate(180deg);}"
        )
    else:
        background = "#ffffff"
        foreground = "#222222"
        muted = "#666666"
        border = "#dddddd"
        tag_border = "#bbbbbb"
        link = "#145dbf"
        color_scheme = "light"
        media_css = ""

    return (
        f":root{{color-scheme:{color_scheme};"
        f"--ik-background:{background};"
        f"--ik-text:{foreground};"
        f"--ik-muted:{muted};"
        f"--ik-border:{border};"
        f"--ik-tag-border:{tag_border};"
        f"--ik-link:{link};}}"
        "html,body{color:var(--ik-text);background:var(--ik-background);}"
        ".ik-dictionary,.ik-dictionary *{color:var(--ik-text) !important;}"
        ".ik-dictionary .ik-reading,.ik-dictionary .ik-source,"
        ".ik-dictionary .ik-kanji-label,.ik-dictionary .ik-kanji-tag-notes,"
        ".ik-dictionary .ik-pitch-source,.ik-dictionary .ik-pitch-meta{"
        "color:var(--ik-muted) !important;}"
        ".ik-dictionary a{color:var(--ik-link) !important;}"
        ".ik-entry,.ik-kanji-entry{border-color:var(--ik-border) !important;}"
        ".ik-kanji-tag,.ik-pitch-tag{border-color:var(--ik-tag-border) !important;}"
        + media_css
    )
