from PyQt6.QtWidgets import QWidget, QVBoxLayout, QPushButton
from PyQt6.QtCore import Qt, pyqtSignal


class ControlPanel(QWidget):
    """Floating control panel with pause and end buttons."""

    session_paused = pyqtSignal(bool)  # True = paused, False = resumed
    session_ended = pyqtSignal()  # Emitted when End button is clicked

    def __init__(self) -> None:
        super().__init__()
        self._is_paused = False
        self._setup_ui()

    def _setup_ui(self) -> None:
        self.setWindowTitle("MemeFocus Control")
        self.setGeometry(100, 100, 200, 150)

        layout = QVBoxLayout(self)

        self.pause_btn = QPushButton("Pause")
        self.pause_btn.clicked.connect(self._on_pause)
        layout.addWidget(self.pause_btn)

        self.end_btn = QPushButton("End")
        self.end_btn.clicked.connect(self._on_end)
        layout.addWidget(self.end_btn)

        self.setLayout(layout)

    def _on_pause(self) -> None:
        """Toggle pause on/off."""
        self._is_paused = not self._is_paused
        if self._is_paused:
            self.pause_btn.setText("Resume")
        else:
            self.pause_btn.setText("Pause")
        self.session_paused.emit(self._is_paused)

    def _on_end(self) -> None:
        """End the session."""
        self.session_ended.emit()

    def is_paused(self) -> bool:
        """Check if the session is currently paused."""
        return self._is_paused
