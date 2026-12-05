from aqt import mw
from aqt.qt import QAction, QMenu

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

    action = QAction("IK Connect Settings", mw)
    action.triggered.connect(open_settings)

    menu.addAction(action)

    mw.form.menubar.addMenu(menu)

    mw._immersionkitconnect_menu = menu