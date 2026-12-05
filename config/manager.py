from aqt import mw


def load_config():
    return mw.addonManager.getConfig(__name__.split(".")[0])


def save_config(config):
    mw.addonManager.writeConfig(
        __name__.split(".")[0],
        config,
    )