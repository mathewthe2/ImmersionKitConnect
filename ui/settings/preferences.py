from aqt import mw


ADDON_NAME = "immersionkitconnect"
SHOW_DICTIONARY_NAMES_KEY = "show_dictionary_names"


def get_show_dictionary_names():
    config = mw.addonManager.getConfig(ADDON_NAME) or {}
    return bool(config.get(SHOW_DICTIONARY_NAMES_KEY, False))


def set_show_dictionary_names(enabled):
    config = mw.addonManager.getConfig(ADDON_NAME) or {}
    config[SHOW_DICTIONARY_NAMES_KEY] = bool(enabled)
    mw.addonManager.writeConfig(ADDON_NAME, config)
