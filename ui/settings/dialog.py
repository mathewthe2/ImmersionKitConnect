from aqt import mw
from aqt.qt import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QPushButton,
    QWidget,
    QLabel,
    QCheckBox,
    QComboBox,
    QInputDialog,
    QMessageBox,
    QKeySequence,
    QKeySequenceEdit,
)

from .dictionaries import DictionariesTab
from .engines import EnginesTab
from .plugins import PluginsTab
from .preferences import (
    apply_front_headword_shortcut,
    apply_lookup_shortcut,
    get_debugging_enabled,
    get_front_headword_shortcut,
    get_lookup_shortcut,
    get_show_dictionary_names,
    get_popup_dictionary_theme,
    set_debugging_enabled,
    set_front_headword_shortcut,
    set_lookup_shortcut,
    set_show_dictionary_names,
    set_popup_dictionary_theme,
)
from .profiles import (
    create_profile,
    get_active_profile,
    get_profile_names,
    remove_profile,
    rename_profile,
    set_active_profile,
)


class ImmersionKitSettings(QDialog):

    def __init__(self, parent=None, dictionary_service=None):
        super().__init__(parent or mw)

        self.setWindowTitle("ImmersionKit Connect Settings")
        self.setMinimumSize(700, 500)

        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()

        general_tab = QWidget()
        general_layout = QVBoxLayout(general_tab)
        general_layout.addWidget(QLabel("Settings profile"))

        profile_row = QHBoxLayout()
        self.profile_select = QComboBox(general_tab)
        self.profile_select.setMinimumWidth(220)
        profile_row.addWidget(self.profile_select, 1)

        self.create_profile_button = QPushButton("Create", general_tab)
        self.rename_profile_button = QPushButton("Rename", general_tab)
        self.remove_profile_button = QPushButton("Remove", general_tab)
        profile_row.addWidget(self.create_profile_button)
        profile_row.addWidget(self.rename_profile_button)
        profile_row.addWidget(self.remove_profile_button)
        general_layout.addLayout(profile_row)
        general_layout.addWidget(QLabel(
            "Each settings profile has its own enabled dictionaries and "
            "dictionary order. Dictionary files are stored per Anki profile."
        ))

        self.lookup_shortcut_edit = self._add_shortcut_editor(
            general_layout,
            "Look up word shortcut",
            "Set a keyboard shortcut to open the Look up word window.",
            "lookup",
        )
        self.front_headword_shortcut_edit = self._add_shortcut_editor(
            general_layout,
            "Look up front headword shortcut",
            "Select the first run of non-whitespace characters on the "
            "review card and open the popup dictionary.",
            "front_headword",
        )

        self.debugging_enabled = QCheckBox("Enable debugging", general_tab)
        self.debugging_enabled.setToolTip(
            "Write reviewer shortcut diagnostic logs and show the Debugging menu item."
        )
        self.debugging_enabled.toggled.connect(set_debugging_enabled)
        general_layout.addWidget(self.debugging_enabled)

        general_layout.addStretch()
        self.tabs.addTab(general_tab, "General")

        appearance_tab = QWidget()
        appearance_layout = QVBoxLayout(appearance_tab)
        appearance_layout.addWidget(QLabel("Display preferences"))
        appearance_layout.addWidget(QLabel("Popup dictionary theme"), 0)
        self.popup_dictionary_theme = QComboBox(appearance_tab)
        self.popup_dictionary_theme.addItem("System", "system")
        self.popup_dictionary_theme.addItem("Light", "light")
        self.popup_dictionary_theme.addItem("Dark", "dark")
        self.popup_dictionary_theme.currentIndexChanged.connect(
            self._save_popup_dictionary_theme
        )
        appearance_layout.addWidget(self.popup_dictionary_theme)
        self.show_dictionary_names = QCheckBox(
            "Show dictionary names in lookup results", appearance_tab
        )
        self.show_dictionary_names.setToolTip(
            "When enabled, show the source dictionary name above entries "
            "and pitch accent graphs."
        )
        self.show_dictionary_names.toggled.connect(set_show_dictionary_names)
        appearance_layout.addWidget(self.show_dictionary_names)
        appearance_layout.addStretch()
        self.tabs.addTab(appearance_tab, "Appearances")

        self.dictionaries_tab = DictionariesTab(dictionary_service, self)
        self.tabs.addTab(self.dictionaries_tab, "Dictionaries")
        self.plugins_tab = PluginsTab(self)
        self.tabs.addTab(self.plugins_tab, "Plugins")
        self.engines_tab = EnginesTab(self)
        self.tabs.addTab(self.engines_tab, "Search Engines")

        layout.addWidget(self.tabs)
        buttons = QHBoxLayout()
        buttons.addStretch()
        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

        self.profile_select.currentTextChanged.connect(self._switch_profile)
        self.create_profile_button.clicked.connect(self._create_profile)
        self.rename_profile_button.clicked.connect(self._rename_profile)
        self.remove_profile_button.clicked.connect(self._remove_profile)

        self._refresh_profiles()
        self._refresh_appearance_controls()
        self.dictionaries_tab.refresh()

    def _add_shortcut_editor(self, layout, label, tooltip, setting_name):
        layout.addWidget(QLabel(label))
        editor = QKeySequenceEdit(self)
        editor.setToolTip(
            tooltip + " Click the field and press the shortcut. Clear to disable."
        )
        row = QHBoxLayout()
        row.addWidget(editor, 1)
        clear_button = QPushButton("Clear", self)
        clear_button.setToolTip("Remove the keyboard shortcut.")
        if setting_name == "lookup":
            self.clear_lookup_shortcut_button = clear_button
            self.clear_lookup_shortcut_button.clicked.connect(
                lambda: editor.setKeySequence(QKeySequence())
            )
        else:
            self.clear_front_headword_shortcut_button = clear_button
            self.clear_front_headword_shortcut_button.clicked.connect(
                lambda: editor.setKeySequence(QKeySequence())
            )
        row.addWidget(clear_button)
        layout.addLayout(row)
        if setting_name == "lookup":
            editor.keySequenceChanged.connect(self._save_lookup_shortcut)
        else:
            editor.keySequenceChanged.connect(
                self._save_front_headword_shortcut
            )
        return editor

    def _refresh_profiles(self, selected=None):
        active = selected or get_active_profile()
        self.profile_select.blockSignals(True)
        self.profile_select.clear()
        self.profile_select.addItems(get_profile_names())
        index = self.profile_select.findText(active)
        if index >= 0:
            self.profile_select.setCurrentIndex(index)
        self.profile_select.blockSignals(False)
        self._refresh_profile_controls()

    def _refresh_profile_controls(self):
        count = self.profile_select.count()
        self.rename_profile_button.setEnabled(count > 0)
        self.remove_profile_button.setEnabled(count > 1)

    def _refresh_appearance_controls(self):
        self.popup_dictionary_theme.blockSignals(True)
        theme_index = self.popup_dictionary_theme.findData(get_popup_dictionary_theme())
        self.popup_dictionary_theme.setCurrentIndex(max(0, theme_index))
        self.popup_dictionary_theme.blockSignals(False)
        self.debugging_enabled.blockSignals(True)
        self.debugging_enabled.setChecked(get_debugging_enabled())
        self.debugging_enabled.blockSignals(False)
        self.show_dictionary_names.blockSignals(True)
        self.show_dictionary_names.setChecked(get_show_dictionary_names())
        self.show_dictionary_names.blockSignals(False)
        self.lookup_shortcut_edit.blockSignals(True)
        self.lookup_shortcut_edit.setKeySequence(
            QKeySequence(get_lookup_shortcut())
        )
        self.lookup_shortcut_edit.blockSignals(False)
        self.front_headword_shortcut_edit.blockSignals(True)
        self.front_headword_shortcut_edit.setKeySequence(
            QKeySequence(get_front_headword_shortcut())
        )
        self.front_headword_shortcut_edit.blockSignals(False)

    def _save_popup_dictionary_theme(self, index):
        theme = self.popup_dictionary_theme.itemData(index)
        if theme:
            set_popup_dictionary_theme(theme)

    def _save_lookup_shortcut(self, sequence):
        set_lookup_shortcut(
            sequence.toString(QKeySequence.SequenceFormat.PortableText)
        )

    def _save_front_headword_shortcut(self, sequence):
        set_front_headword_shortcut(
            sequence.toString(QKeySequence.SequenceFormat.PortableText)
        )

    def _switch_profile(self, name):
        if not name or name == get_active_profile():
            return
        set_active_profile(name)
        from ..menu import refresh_debugging_menu
        refresh_debugging_menu()
        apply_lookup_shortcut()
        apply_front_headword_shortcut()
        self._refresh_appearance_controls()
        self.dictionaries_tab.refresh()
        self.engines_tab.refresh()
        popup = getattr(mw, "_immersionkitconnect_reviewer_popup", None)
        if popup is not None:
            popup._content_cache.clear()
            popup.refresh_theme()

    def _create_profile(self):
        name, accepted = QInputDialog.getText(
            self, "Create Profile", "Profile name:"
        )
        if not accepted:
            return
        try:
            created = create_profile(name)
        except ValueError as error:
            QMessageBox.warning(self, "Create Profile", str(error))
            return
        self._refresh_profiles(created)
        from ..menu import refresh_debugging_menu
        refresh_debugging_menu()
        apply_lookup_shortcut()
        apply_front_headword_shortcut()
        self._refresh_appearance_controls()
        self.dictionaries_tab.refresh()
        self.engines_tab.refresh()

    def _rename_profile(self):
        old_name = self.profile_select.currentText()
        if not old_name:
            return
        new_name, accepted = QInputDialog.getText(
            self, "Rename Profile", "New profile name:", text=old_name
        )
        if not accepted:
            return
        try:
            renamed = rename_profile(old_name, new_name)
        except ValueError as error:
            QMessageBox.warning(self, "Rename Profile", str(error))
            return
        self._refresh_profiles(renamed)

    def _remove_profile(self):
        name = self.profile_select.currentText()
        if not name:
            return
        answer = QMessageBox.question(
            self, "Remove Profile",
            "Remove the '{}' settings profile? This does not remove any "
            "dictionaries.".format(name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            active = remove_profile(name)
        except ValueError as error:
            QMessageBox.warning(self, "Remove Profile", str(error))
            return
        self._refresh_profiles(active)
        from ..menu import refresh_debugging_menu
        refresh_debugging_menu()
        apply_lookup_shortcut()
        apply_front_headword_shortcut()
        self._refresh_appearance_controls()
        self.dictionaries_tab.refresh()
        self.engines_tab.refresh()
        popup = getattr(mw, "_immersionkitconnect_reviewer_popup", None)
        if popup is not None:
            popup._content_cache.clear()
