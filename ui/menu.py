from aqt import mw
from aqt.qt import QAction, QKeySequence, QMenu, Qt

from .lookup import open_lookup
from .settings import open_settings
from .settings.preferences import get_lookup_shortcut


def remove_menu():
    menu = getattr(mw, "_immersionkitconnect_menu", None)

    if menu is not None:
        mw.form.menubar.removeAction(menu.menuAction())
        menu.deleteLater()
        mw._immersionkitconnect_menu = None
        mw._immersionkitconnect_lookup_action = None


def init_menu():
    remove_menu()

    menu = QMenu("Immersion Kit", mw)

    lookup_action = QAction("Look up word", menu)
    lookup_action.triggered.connect(open_lookup)
    lookup_action.setShortcut(QKeySequence(get_lookup_shortcut()))
    lookup_action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
    mw._immersionkitconnect_lookup_action = lookup_action
    menu.addAction(lookup_action)

    settings_action = QAction("IK Connect Settings", menu)
    settings_action.triggered.connect(open_settings)
    menu.addAction(settings_action)

    mw.form.menubar.addMenu(menu)
    mw._immersionkitconnect_menu = menu
