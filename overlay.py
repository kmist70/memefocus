import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import QApplication, QWidget


class OverlayWindow(QWidget):
    """Transparent, always-on-top, click-through punishment overlay.

    Week 3 deliverable: window shell with correct OS-level flags.
    Media playback will be wired in during Week 5 integration.
    """

    def __init__(self) -> None:
        super().__init__()
        self._configure_window()

    def _configure_window(self) -> None:
        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.Tool  # keeps overlay out of the taskbar
        )
        # Allows the widget background to be transparent
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # Prevents the overlay from stealing focus when shown
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def show_overlay(self) -> None:
        """Expand to full screen and bring the overlay to the front."""
        screen = QApplication.primaryScreen()
        if screen is not None:
            self.setGeometry(screen.geometry())
        self.show()
        self.raise_()

    def hide_overlay(self) -> None:
        """Hide the overlay without destroying it."""
        self.hide()

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Semi-transparent dark fill
        painter.fillRect(self.rect(), QColor(0, 0, 0, 180))

        # Placeholder warning text (replaced by media in Week 5)
        font = QFont("Arial", 48, QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QColor(255, 50, 50, 255))
        painter.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignCenter,
            "\u26a0 FOCUS BROKEN",
        )


def main() -> None:
    """Run the overlay standalone for manual visual testing."""
    app = QApplication(sys.argv)
    overlay = OverlayWindow()
    overlay.show_overlay()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
