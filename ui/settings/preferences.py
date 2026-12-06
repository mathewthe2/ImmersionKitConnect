from aqt import mw

from .profiles import get_setting, set_setting


SHOW_DICTIONARY_NAMES_KEY = "show_dictionary_names"


def get_show_dictionary_names():
    return bool(get_setting(SHOW_DICTIONARY_NAMES_KEY, False))


def set_show_dictionary_names(enabled):
    set_setting(SHOW_DICTIONARY_NAMES_KEY, bool(enabled))

    # Cached popup HTML includes the visibility preference; discard it so the
    # next lookup reflects the new setting.
    popup = getattr(mw, "_immersionkitconnect_reviewer_popup", None)
    if popup is not None:
        popup._content_cache.clear()
