import unittest
from pathlib import Path


class ReviewerPopupResizeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (
            Path(__file__).resolve().parents[1]
            / "ui"
            / "reviewer"
            / "popup.py"
        ).read_text(encoding="utf-8")

    def test_popup_has_edge_and_corner_resize_hit_testing(self):
        self.assertIn("def _resize_edges_at(self, position):", self.source)
        self.assertIn("left = x <= margin", self.source)
        self.assertIn("right = x >= self.width() - margin", self.source)
        self.assertIn("top = y <= margin", self.source)
        self.assertIn("bottom = y >= self.height() - margin", self.source)

    def test_popup_uses_directional_resize_cursors(self):
        self.assertIn("Qt.CursorShape.SizeFDiagCursor", self.source)
        self.assertIn("Qt.CursorShape.SizeBDiagCursor", self.source)
        self.assertIn("Qt.CursorShape.SizeHorCursor", self.source)
        self.assertIn("Qt.CursorShape.SizeVerCursor", self.source)

    def test_popup_resizes_while_dragging_and_respects_minimum_size(self):
        self.assertIn("def mousePressEvent(self, event):", self.source)
        self.assertIn("def mouseMoveEvent(self, event):", self.source)
        self.assertIn("def mouseReleaseEvent(self, event):", self.source)
        self.assertNotIn("self.grabMouse()", self.source)
        self.assertNotIn("self.releaseMouse()", self.source)
        self.assertIn("self.minimumWidth()", self.source)
        self.assertIn("self.minimumHeight()", self.source)

    def test_lookup_does_not_reset_user_selected_popup_size(self):
        lookup = self.source.split("    def lookup(", 1)[1].split(
            "    def _render_lookup_body(", 1
        )[0]
        self.assertNotIn("self.resize(500, 320)", lookup)
        self.assertNotIn("self.adjustSize()", lookup)

    def test_popup_does_not_grab_outside_clicks(self):
        self.assertIn("Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint", self.source)
        self.assertNotIn("Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint", self.source)
        self.assertIn("QEvent.Type.HoverMove", self.source)
        self.assertIn("Qt.WidgetAttribute.WA_Hover", self.source)

    def test_initial_popup_size_is_preserved(self):
        self.assertIn("self.resize(500, 320)", self.source)
        self.assertIn("root.setContentsMargins(10, 10, 10, 10)", self.source)


if __name__ == "__main__":
    unittest.main()
