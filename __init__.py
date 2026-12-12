try:
    from aqt import mw
except ModuleNotFoundError as exc:
    if exc.name != "aqt":
        raise
else:
    from .ui.menu import init_menu
    from .ui.reviewer.controller import init_reviewer_lookup
    from .ui.settings.plugins import refresh_manifest_on_start

    init_menu()
    init_reviewer_lookup()

    # Refresh the remote registry without blocking Anki's startup UI.
    refresh_manifest_on_start()
