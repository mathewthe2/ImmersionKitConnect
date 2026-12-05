from aqt import mw

from .dialog import DictionaryLookupDialog


def open_lookup():
    dialog = getattr(mw, "_immersionkitconnect_lookup_dialog", None)

    if dialog is None:
        dialog = DictionaryLookupDialog(mw)
        mw._immersionkitconnect_lookup_dialog = dialog

    dialog.show()
    dialog.raise_()
    dialog.activateWindow()
