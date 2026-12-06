from aqt.theme import theme_manager


def get_dictionary_theme_css():
    """Return explicit light/dark colors for dictionary result WebViews."""
    if theme_manager.night_mode:
        background = "#2b2b2b"
        surface = "#333333"
        foreground = "#eeeeee"
        muted = "#b8b8b8"
        border = "#555555"
        tag_border = "#777777"
        link = "#8ab4f8"
        color_scheme = "dark"
    else:
        background = "#ffffff"
        surface = "#ffffff"
        foreground = "#222222"
        muted = "#666666"
        border = "#dddddd"
        tag_border = "#bbbbbb"
        link = "#145dbf"
        color_scheme = "light"

    return (
        f":root{{color-scheme:{color_scheme};"
        f"--ik-background:{background};"
        f"--ik-surface:{surface};"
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
    )
