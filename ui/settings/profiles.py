"""Persistent named settings profiles shared by all Anki collection profiles.

Dictionary data deliberately remains in the existing per-Anki-profile database.
Only add-on preferences live here, keyed by the selected ImmersionKit profile.
"""
from copy import deepcopy

from aqt import mw


ADDON_NAME = "immersionkitconnect"
DEFAULT_PROFILE = "Default"
PROFILES_KEY = "profiles"
ACTIVE_PROFILE_KEY = "active_profile"
_RESERVED_KEYS = {PROFILES_KEY, ACTIVE_PROFILE_KEY}


def _read_config():
    config = mw.addonManager.getConfig(ADDON_NAME) or {}
    if not isinstance(config, dict):
        config = {}
    return config


def _normalized_config(config):
    """Return a migrated config without losing legacy top-level preferences."""
    config = deepcopy(config)
    profiles = config.get(PROFILES_KEY)

    if not isinstance(profiles, dict) or not profiles:
        legacy_settings = {
            key: value for key, value in config.items()
            if key not in _RESERVED_KEYS
        }
        profiles = {DEFAULT_PROFILE: legacy_settings}
    else:
        profiles = {
            str(name): deepcopy(settings)
            for name, settings in profiles.items()
            if isinstance(name, str) and name.strip()
            and isinstance(settings, dict)
        }
        if not profiles:
            profiles = {DEFAULT_PROFILE: {}}
        elif DEFAULT_PROFILE not in profiles:
            profiles = {DEFAULT_PROFILE: {}, **profiles}

    active = config.get(ACTIVE_PROFILE_KEY, DEFAULT_PROFILE)
    if active not in profiles:
        active = DEFAULT_PROFILE if DEFAULT_PROFILE in profiles else next(iter(profiles))

    config[PROFILES_KEY] = profiles
    config[ACTIVE_PROFILE_KEY] = active
    # Remove legacy top-level preferences after migrating them into Default,
    # while preserving the structural profile keys required by all readers.
    default_settings = profiles.get(DEFAULT_PROFILE, {})
    for key in list(config):
        if key not in _RESERVED_KEYS and key in default_settings:
            config.pop(key, None)
    return config


def _get_config():
    original = _read_config()
    normalized = _normalized_config(original)
    if normalized != original:
        mw.addonManager.writeConfig(ADDON_NAME, normalized)
    return normalized


def _write_config(config):
    mw.addonManager.writeConfig(ADDON_NAME, config)


def get_profile_names():
    return list(_get_config()[PROFILES_KEY].keys())


def get_active_profile():
    return _get_config()[ACTIVE_PROFILE_KEY]


def set_active_profile(name):
    config = _get_config()
    if name not in config[PROFILES_KEY]:
        raise ValueError("Unknown settings profile: {}".format(name))
    config[ACTIVE_PROFILE_KEY] = name
    _write_config(config)


def create_profile(name):
    name = _validate_name(name)
    config = _get_config()
    profiles = config[PROFILES_KEY]
    if _find_name(profiles, name) is not None:
        raise ValueError("A profile with that name already exists.")
    profiles[name] = deepcopy(profiles[config[ACTIVE_PROFILE_KEY]])
    config[ACTIVE_PROFILE_KEY] = name
    _write_config(config)
    return name


def rename_profile(old_name, new_name):
    new_name = _validate_name(new_name)
    config = _get_config()
    profiles = config[PROFILES_KEY]
    if old_name not in profiles:
        raise ValueError("Unknown settings profile: {}".format(old_name))
    existing = _find_name(profiles, new_name)
    if existing is not None and existing != old_name:
        raise ValueError("A profile with that name already exists.")

    renamed = {}
    for name, settings in profiles.items():
        renamed[new_name if name == old_name else name] = settings
    config[PROFILES_KEY] = renamed
    if config[ACTIVE_PROFILE_KEY] == old_name:
        config[ACTIVE_PROFILE_KEY] = new_name
    _write_config(config)
    return new_name


def remove_profile(name):
    config = _get_config()
    profiles = config[PROFILES_KEY]
    if name not in profiles:
        raise ValueError("Unknown settings profile: {}".format(name))
    if len(profiles) <= 1:
        raise ValueError("At least one settings profile must remain.")

    del profiles[name]
    if config[ACTIVE_PROFILE_KEY] == name:
        config[ACTIVE_PROFILE_KEY] = (
            DEFAULT_PROFILE if DEFAULT_PROFILE in profiles else next(iter(profiles))
        )
    _write_config(config)
    return config[ACTIVE_PROFILE_KEY]


def get_setting(key, default=None):
    config = _get_config()
    settings = config[PROFILES_KEY][config[ACTIVE_PROFILE_KEY]]
    return settings.get(key, default)


def set_setting(key, value):
    if key in _RESERVED_KEYS:
        raise ValueError("Reserved profile configuration key.")
    config = _get_config()
    settings = config[PROFILES_KEY][config[ACTIVE_PROFILE_KEY]]
    settings[key] = value
    _write_config(config)


def _validate_name(name):
    name = str(name or "").strip()
    if not name:
        raise ValueError("Profile name cannot be empty.")
    if len(name) > 40:
        raise ValueError("Profile names must be 40 characters or fewer.")
    return name


def _find_name(profiles, name):
    folded = name.casefold()
    return next(
        (existing for existing in profiles if existing.casefold() == folded),
        None,
    )
