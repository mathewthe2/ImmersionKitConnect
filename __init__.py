try:
    from aqt import mw
except ModuleNotFoundError as exc:
    if exc.name != "aqt":
        raise
else:
    from .ui.menu import init_menu
    from .ui.reviewer.controller import init_reviewer_lookup

    init_menu()
    init_reviewer_lookup()
