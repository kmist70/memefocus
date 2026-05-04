from __future__ import annotations

import sys

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QApplication, QWidget


class OverlayWindow(QWidget):
    overlay_hidden = pyqtSignal()
    _show_warning_requested = pyqtSignal(float)
    _hide_warning_requested = pyqtSignal()
    """Transparent, always-on-top, click-through punishment overlay.

    Week 3 deliverable: window shell with correct OS-level flags.
    Media playback will be wired in during Week 5 integration.
    """

    def __init__(self) -> None:
        super().__init__()
        self._configure_window()
        self._message: str | None = None
        self._message_color = QColor(255, 50, 50, 255)
        self._warning_mode = False
        self._remaining = 0.0

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(100)
        self._tick_timer.timeout.connect(self._tick)

        self._show_warning_requested.connect(self._on_show_warning)
        self._hide_warning_requested.connect(self._on_hide_warning)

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

    def show_warning(self, duration: float) -> None:
        """Thread-safe: start warning phase with countdown."""
        self._show_warning_requested.emit(duration)

    def hide_warning(self) -> None:
        """Thread-safe: end warning phase."""
        self._hide_warning_requested.emit()

    def _on_show_warning(self, duration: float) -> None:
        self._warning_mode = True
        self._remaining = duration
        screen = QApplication.primaryScreen()
        if screen is not None:
            self.setGeometry(screen.geometry())
        self.show()
        self.raise_()
        self._tick_timer.start()
        self.update()

    def _on_hide_warning(self) -> None:
        self._tick_timer.stop()
        self._warning_mode = False
        self.update()

    def _tick(self) -> None:
        self._remaining = max(0.0, self._remaining - 0.1)
        self.update()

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

        if self._warning_mode:
            pen = QPen(QColor(220, 30, 30))
            pen.setWidth(18)
            painter.setPen(pen)
            painter.drawRect(self.rect().adjusted(9, 9, -9, -9))
            font = QFont("Arial", 42, QFont.Weight.Bold)
            painter.setFont(font)
            painter.setPen(QColor(220, 30, 30))
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                f"Look at your screen!\n{self._remaining:.1f}s",
            )
            return

        # Semi-transparent dark fill
        painter.fillRect(self.rect(), QColor(0, 0, 0, 180))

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
    """Run the overlay standalone for manual visual testing.

    Shows the warning phase for 3 s, then switches to punishment overlay.
    """
    app = QApplication(sys.argv)
    overlay = OverlayWindow()
    overlay.show_warning(3.0)

    # After 3 s switch to punishment overlay
    from PyQt6.QtCore import QTimer

    def _show_punishment():
        overlay.hide_warning()
        overlay.set_message("⚠ FOCUS BROKEN")
        overlay.show_overlay()

    QTimer.singleShot(3000, _show_punishment)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
