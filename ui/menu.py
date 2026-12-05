from aqt import mw
from aqt.qt import QAction, QMenu

from .lookup import open_lookup
from .settings import open_settings


def remove_menu():
    menu = getattr(mw, "_immersionkitconnect_menu", None)

    if menu is not None:
        mw.form.menubar.removeAction(menu.menuAction())
        menu.deleteLater()
        mw._immersionkitconnect_menu = None


def init_menu():
    remove_menu()

    menu = QMenu("Immersion Kit", mw)

    lookup_action = QAction("Look up word", mw)
    lookup_action.triggered.connect(open_lookup)
    menu.addAction(lookup_action)

    settings_action = QAction("IK Connect Settings", mw)
    settings_action.triggered.connect(open_settings)
    menu.addAction(settings_action)

    mw.form.menubar.addMenu(menu)
    mw._immersionkitconnect_menu = menu
