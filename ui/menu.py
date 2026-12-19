from aqt import mw
from aqt.qt import QAction, QKeySequence, QMenu, Qt

from .debugging import open_debugging
from .lookup import open_lookup
from .settings import open_settings
from .settings.preferences import get_debugging_enabled, get_lookup_shortcut


def remove_menu():
    menu = getattr(mw, "_immersionkitconnect_menu", None)

    if menu is not None:
        mw.form.menubar.removeAction(menu.menuAction())
        menu.deleteLater()
        mw._immersionkitconnect_menu = None
        mw._immersionkitconnect_lookup_action = None
        mw._immersionkitconnect_debugging_action = None


def init_menu():
    remove_menu()

    menu = QMenu("Immersion Kit", mw)

    lookup_action = QAction("Look up word", menu)
    lookup_action.triggered.connect(open_lookup)
    lookup_action.setShortcut(QKeySequence(get_lookup_shortcut()))
    lookup_action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
    mw._immersionkitconnect_lookup_action = lookup_action
    menu.addAction(lookup_action)

    settings_action = QAction("Settings", menu)
    settings_action.triggered.connect(open_settings)
    menu.addAction(settings_action)

    mw.form.menubar.addMenu(menu)
    mw._immersionkitconnect_menu = menu
    refresh_debugging_menu()


def refresh_debugging_menu():
    """Show the Debugging menu item only while debugging is enabled."""
    menu = getattr(mw, "_immersionkitconnect_menu", None)
    if menu is None:
        return

    action = getattr(mw, "_immersionkitconnect_debugging_action", None)
    if get_debugging_enabled():
        if action is None:
            action = QAction("Debugging", menu)
            action.triggered.connect(open_debugging)
            menu.addSeparator()
            menu.addAction(action)
            mw._immersionkitconnect_debugging_action = action
    elif action is not None:
        menu.removeAction(action)
        action.deleteLater()
        mw._immersionkitconnect_debugging_action = None
