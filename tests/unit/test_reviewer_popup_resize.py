import unittest
from pathlib import Path


class ReviewerPopupResizeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (
            Path(__file__).resolve().parents[2]
            / "ui"
            / "reviewer"
            / "popup.py"
        ).read_text(encoding="utf-8")

    def test_popup_uses_native_edge_and_corner_resize_handles(self):
        self.assertIn("class _ResizeHandle(QWidget):", self.source)
        self.assertIn("self.windowHandle()", self.source)
        self.assertIn("handle.startSystemResize(edges)", self.source)
        for edge in (
            "Qt.Edge.TopEdge",
            "Qt.Edge.RightEdge",
            "Qt.Edge.BottomEdge",
            "Qt.Edge.LeftEdge",
        ):
            self.assertIn(edge, self.source)

    def test_popup_handles_have_directional_cursors(self):
        for cursor in (
            "Qt.CursorShape.SizeFDiagCursor",
            "Qt.CursorShape.SizeBDiagCursor",
            "Qt.CursorShape.SizeHorCursor",
            "Qt.CursorShape.SizeVerCursor",
        ):
            self.assertIn(cursor, self.source)

    def test_resize_handles_are_positioned_on_all_sides(self):
        for handle in (
            '"top_left"',
            '"top"',
            '"top_right"',
            '"right"',
            '"bottom_right"',
            '"bottom"',
            '"bottom_left"',
            '"left"',
        ):
            self.assertIn(handle, self.source)
        self.assertIn("handle.setGeometry(*geometry)", self.source)
        self.assertIn("handle.raise_()", self.source)

    def test_lookup_does_not_reset_user_selected_popup_size(self):
        lookup = self.source.split("    def lookup(", 1)[1].split(
            "    def _render_lookup_body(", 1
        )[0]
        self.assertNotIn("self.resize(500, 320)", lookup)
        self.assertNotIn("self.adjustSize()", lookup)

    def test_popup_does_not_use_application_wide_popup_grab(self):
        self.assertIn("Qt.WindowType.Tool", self.source)
        self.assertIn("Qt.WindowType.FramelessWindowHint", self.source)
        self.assertIn("Qt.WindowType.WindowDoesNotAcceptFocus", self.source)
        self.assertNotIn(
            "Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint",
            self.source,
        )
        self.assertNotIn("self.grabMouse()", self.source)
        self.assertNotIn("self.releaseMouse()", self.source)

    def test_outside_click_hides_popup_without_consuming_click(self):
        self.assertIn("app.installEventFilter(self)", self.source)
        self.assertIn("def eventFilter(self, watched, event):", self.source)
        self.assertIn("QEvent.Type.MouseButtonPress", self.source)
        self.assertIn("self.frameGeometry().contains(global_position)", self.source)
        self.assertIn("self.hide()", self.source)
        self.assertIn("# Do not consume the event: Anki must receive the same click.", self.source)
        self.assertIn("return False", self.source)

    def test_copy_shortcut_copies_selection_from_reviewer_webview(self):
        self.assertIn("QEvent.Type.KeyPress", self.source)
        self.assertIn("Qt.Key.Key_C", self.source)
        self.assertIn("Qt.KeyboardModifier.ControlModifier", self.source)
        self.assertIn("Qt.KeyboardModifier.MetaModifier", self.source)
        self.assertIn('"_immersionkitconnect_lookup_webviews"', self.source)
        self.assertIn("QApplication.clipboard().setText(selected_text)", self.source)
        self.assertIn("_safe_selected_text(self.webview)", self.source)
        self.assertIn("def _safe_selected_text(webview):", self.source)
        self.assertIn("except RuntimeError:", self.source)

    def test_webview_disables_vertical_overscroll(self):
        self.assertIn("overscroll-behavior-y:none;", self.source)
        self.assertIn("body{overscroll-behavior-y:none;}", self.source)

    def test_initial_popup_size_is_preserved(self):
        self.assertIn("self.resize(500, 320)", self.source)
        self.assertIn("root.setContentsMargins(8, 8, 8, 8)", self.source)


if __name__ == "__main__":
    unittest.main()
