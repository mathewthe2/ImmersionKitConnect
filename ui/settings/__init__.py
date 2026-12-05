from aqt import mw

from ...dictionaries.runtime import get_dictionary_service
from .dialog import ImmersionKitSettings


def open_settings():
    dialog = ImmersionKitSettings(
        parent=mw,
        dictionary_service=get_dictionary_service(),
    )
    dialog.exec()
