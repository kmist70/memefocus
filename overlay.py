import sys

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import QApplication, QWidget


class OverlayWindow(QWidget):
    overlay_hidden = pyqtSignal()
    """Transparent, always-on-top, click-through punishment overlay.

    Week 3 deliverable: window shell with correct OS-level flags.
    Media playback will be wired in during Week 5 integration.
    """

    def __init__(self) -> None:
        super().__init__()
        self._configure_window()
        # Current overlay message (shown centered). When None, use default placeholder.
        self._message: str | None = None
        self._message_color = QColor(255, 50, 50, 255)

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
        self._message = None
        self.hide()

    def hideEvent(self, event) -> None:  # noqa: N802
        """Emit a signal when the overlay is hidden by any means."""
        try:
            super().hideEvent(event)
        except Exception:
            pass
        try:
            self.overlay_hidden.emit()
        except Exception:
            pass

    def set_message(self, text: str, color: QColor | None = None) -> None:
        """Set a centered overlay message and update paint state.

        Use `clear_message()` to remove the custom message.
        """
        self._message = text
        if color is not None:
            self._message_color = color
        self.update()

    def clear_message(self) -> None:
        """Clear any active overlay message and refresh."""
        self._message = None
        self.update()

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Semi-transparent dark fill
        painter.fillRect(self.rect(), QColor(0, 0, 0, 180))

        # Draw either the active message or the default placeholder
        font = QFont("Arial", 48, QFont.Weight.Bold)
        painter.setFont(font)

        if self._message:
            painter.setPen(self._message_color)
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._message)
            return

        # Placeholder warning text (replaced by media in Week 5)
        painter.setPen(QColor(255, 50, 50, 255))
        painter.drawText(
            self.rect(), Qt.AlignmentFlag.AlignCenter, "\u26a0 FOCUS BROKEN"
        )


def main() -> None:
    """Run the overlay standalone for manual visual testing."""
    app = QApplication(sys.argv)
    overlay = OverlayWindow()
    overlay.show_overlay()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
