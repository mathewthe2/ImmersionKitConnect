from aqt import mw

from .profiles import get_setting, set_setting


SHOW_DICTIONARY_NAMES_KEY = "show_dictionary_names"
DICTIONARY_PREFERENCES_KEY = "dictionary_preferences"


def get_show_dictionary_names():
    return bool(get_setting(SHOW_DICTIONARY_NAMES_KEY, False))


def set_show_dictionary_names(enabled):
    set_setting(SHOW_DICTIONARY_NAMES_KEY, bool(enabled))
    _clear_lookup_cache()


def sync_dictionary_preferences(service):
    """Project the active add-on profile's dictionary choices into SQLite."""
    installed = service.repository.db.execute(
        "SELECT id, title, path, enabled, priority FROM source ORDER BY id"
    ).fetchall()
    stored = get_setting(DICTIONARY_PREFERENCES_KEY)
    if not isinstance(stored, dict):
        stored = {}

    preferences = {}
    for source_id, title, path, enabled, priority in installed:
        key = str(path)
        value = stored.get(key)
        if not isinstance(value, dict):
            value = {"enabled": bool(enabled), "order": len(preferences)}
        try:
            order = int(value.get("order", priority))
        except (TypeError, ValueError):
            order = int(priority)
        preferences[key] = {
            "enabled": bool(value.get("enabled", True)),
            "order": order,
        }

    if preferences != stored:
        set_setting(DICTIONARY_PREFERENCES_KEY, preferences)

    ordered = sorted(
        installed,
        key=lambda row: (
            preferences[str(row[2])]["order"],
            str(row[1]).casefold(),
            int(row[0]),
        ),
    )
    for priority, row in enumerate(ordered):
        source_id, _title, path, _enabled, _old_priority = row
        service.repository.db.execute(
            "UPDATE source SET enabled = ?, priority = ? WHERE id = ?",
            (int(preferences[str(path)]["enabled"]), priority, source_id),
        )
    service.repository.db.commit()
    return preferences


def set_dictionary_enabled(service, path, enabled):
    preferences = sync_dictionary_preferences(service)
    preferences[str(path)]["enabled"] = bool(enabled)
    set_setting(DICTIONARY_PREFERENCES_KEY, preferences)
    sync_dictionary_preferences(service)
    _clear_lookup_cache()


def move_dictionary(service, path, offset):
    preferences = sync_dictionary_preferences(service)
    rows = service.repository.db.execute(
        "SELECT path FROM source ORDER BY priority, id"
    ).fetchall()
    ordered = [str(row[0]) for row in rows]
    path = str(path)
    if path not in ordered:
        return
    current = ordered.index(path)
    target = max(0, min(len(ordered) - 1, current + int(offset)))
    if current == target:
        return
    ordered[current], ordered[target] = ordered[target], ordered[current]
    for index, item_path in enumerate(ordered):
        preferences[item_path]["order"] = index
    set_setting(DICTIONARY_PREFERENCES_KEY, preferences)
    sync_dictionary_preferences(service)
    _clear_lookup_cache()


def _clear_lookup_cache():
    popup = getattr(mw, "_immersionkitconnect_reviewer_popup", None)
    if popup is not None:
        popup._content_cache.clear()
