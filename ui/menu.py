from aqt import mw
from aqt.qt import QAction, QKeySequence, QMenu, Qt

from .lookup import open_lookup
from .settings import open_settings
from .settings.preferences import (
    get_front_headword_shortcut,
    get_lookup_shortcut,
)


def _lookup_front_headword():
    # Import only when the action is triggered to avoid an eager reviewer
    # module import while the add-on menu is being initialized.
    from .reviewer.controller import lookup_front_headword
    lookup_front_headword()


def remove_menu():
    menu = getattr(mw, "_immersionkitconnect_menu", None)

    if menu is not None:
        mw.form.menubar.removeAction(menu.menuAction())
        menu.deleteLater()
        mw._immersionkitconnect_menu = None
        mw._immersionkitconnect_lookup_action = None
        mw._immersionkitconnect_front_headword_action = None


def init_menu():
    remove_menu()

    menu = QMenu("Immersion Kit", mw)

    lookup_action = QAction("Look up word", menu)
    lookup_action.triggered.connect(open_lookup)
    lookup_action.setShortcut(QKeySequence(get_lookup_shortcut()))
    lookup_action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
    mw._immersionkitconnect_lookup_action = lookup_action
    menu.addAction(lookup_action)

    front_headword_action = QAction("Look up front headword", menu)
    front_headword_action.triggered.connect(_lookup_front_headword)
    front_headword_action.setShortcut(
        QKeySequence(get_front_headword_shortcut())
    )
    front_headword_action.setShortcutContext(
        Qt.ShortcutContext.ApplicationShortcut
    )
    mw._immersionkitconnect_front_headword_action = front_headword_action
    menu.addAction(front_headword_action)

    settings_action = QAction("Settings", menu)
    settings_action.triggered.connect(open_settings)
    menu.addAction(settings_action)

    mw.form.menubar.addMenu(menu)
    mw._immersionkitconnect_menu = menu
