try:
    from aqt import mw
except ModuleNotFoundError as exc:
    if exc.name != "aqt":
        raise
else:
    from .ui.menu import init_menu

    init_menu()