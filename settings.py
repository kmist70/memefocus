from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field

_HAVE_QT = True
try:
    from PyQt6.QtWidgets import (
        QApplication,
        QDialog,
        QDialogButtonBox,
        QFileDialog,
        QHBoxLayout,
        QLabel,
        QListWidget,
        QMessageBox,
        QPushButton,
        QSpinBox,
        QVBoxLayout,
        QCheckBox,
    )
except Exception:
    # PyQt6 (and its native deps like libEGL) may be unavailable in headless CI
    # environments. Allow importing `MediaLibrary` without a display by
    # providing a lightweight headless fallback for `SettingsWindow` below.
    _HAVE_QT = False

_MEDIA_FILTER = "Media Files (*.mp4 *.mov *.webm *.mp3 *.wav)"
_DEFAULT_LIBRARY_PATH = os.path.join(os.path.dirname(__file__), "media_library.json")


@dataclass
class MediaLibrary:
    files: list[str] = field(default_factory=list)
    chaos_mode: bool = False
    chaos_count: int = 3

    def to_dict(self) -> dict:
        return {
            "files": self.files,
            "chaos_mode": self.chaos_mode,
            "chaos_count": self.chaos_count,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MediaLibrary":
        return cls(
            files=data.get("files", []),
            chaos_mode=data.get("chaos_mode", False),
            chaos_count=data.get("chaos_count", 3),
        )

    def save(self, path: str) -> None:
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def load(cls, path: str) -> "MediaLibrary":
        if not os.path.exists(path):
            return cls()
        try:
            with open(path) as f:
                data = json.load(f)
        except Exception:
            return cls()
        lib = cls.from_dict(data)
        lib.files = [p for p in lib.files if os.path.exists(p)]
        return lib


if _HAVE_QT:  # pragma: no cover - exercised by GUI-marked tests

    class SettingsWindow(QDialog):
        def __init__(self, library_path: str = _DEFAULT_LIBRARY_PATH) -> None:
            super().__init__()
            self._library_path = library_path
            self._library = MediaLibrary.load(library_path)
            self._build_ui()
            self._populate_from_library()

        def _build_ui(self) -> None:
            self.setWindowTitle("MemeFocus — Configure Session")
            self.setMinimumWidth(480)
            layout = QVBoxLayout(self)

            layout.addWidget(QLabel("Media Library"))
            self.file_list = QListWidget()
            layout.addWidget(self.file_list)

            btn_row = QHBoxLayout()
            add_btn = QPushButton("Add Files…")
            add_btn.clicked.connect(self._browse_files)
            remove_btn = QPushButton("Remove Selected")
            remove_btn.clicked.connect(self._remove_selected)
            btn_row.addWidget(add_btn)
            btn_row.addWidget(remove_btn)
            layout.addLayout(btn_row)

            chaos_row = QHBoxLayout()
            self.chaos_checkbox = QCheckBox("Enable Chaos Mode")
            self.chaos_checkbox.toggled.connect(self._on_chaos_toggled)
            self.chaos_count_spin = QSpinBox()
            self.chaos_count_spin.setRange(1, 10)
            self.chaos_count_spin.setValue(3)
            self.chaos_count_spin.setEnabled(False)
            chaos_row.addWidget(self.chaos_checkbox)
            chaos_row.addWidget(QLabel("Clips to layer:"))
            chaos_row.addWidget(self.chaos_count_spin)
            layout.addLayout(chaos_row)

            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok
                | QDialogButtonBox.StandardButton.Cancel
            )
            buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Start Session")
            buttons.accepted.connect(self._on_accept)
            buttons.rejected.connect(self.reject)
            layout.addWidget(buttons)

        def _populate_from_library(self) -> None:
            for path in self._library.files:
                self.file_list.addItem(path)
            self.chaos_checkbox.setChecked(self._library.chaos_mode)
            self.chaos_count_spin.setValue(self._library.chaos_count)

        def _browse_files(self) -> None:
            paths, _ = QFileDialog.getOpenFileNames(
                self, "Add Media Files", "", _MEDIA_FILTER
            )
            for path in paths:
                self._add_file(path)

        def _add_file(self, path: str) -> None:
            existing = [
                self.file_list.item(i).text() for i in range(self.file_list.count())
            ]
            if path not in existing:
                self.file_list.addItem(path)

        def _remove_selected(self) -> None:
            row = self.file_list.currentRow()
            if row >= 0:
                self.file_list.takeItem(row)

        def _on_chaos_toggled(self, checked: bool) -> None:
            self.chaos_count_spin.setEnabled(checked)

        def _on_accept(self) -> None:
            files = [
                self.file_list.item(i).text() for i in range(self.file_list.count())
            ]
            if not files:
                QMessageBox.warning(
                    self,
                    "No Media",
                    "Add at least one media file before starting.",
                )
                return
            self._library = MediaLibrary(
                files=files,
                chaos_mode=self.chaos_checkbox.isChecked(),
                chaos_count=self.chaos_count_spin.value(),
            )
            self._library.save(self._library_path)
            self.accept()

        def get_library(self) -> MediaLibrary:
            files = [
                self.file_list.item(i).text() for i in range(self.file_list.count())
            ]
            return MediaLibrary(
                files=files,
                chaos_mode=self.chaos_checkbox.isChecked(),
                chaos_count=self.chaos_count_spin.value(),
            )

else:
    # Headless fallback used in CI/test environments where PyQt6 or system
    # OpenGL/EGL libraries are unavailable. This lightweight stand-in provides
    # the minimal API the rest of the codebase expects so tests can import
    # `settings` without requiring a display.
    class SettingsWindow:
        def __init__(self, library_path: str = _DEFAULT_LIBRARY_PATH) -> None:
            self._library_path = library_path
            self._library = MediaLibrary.load(library_path)

        def exec(self) -> int:
            # Pretend the dialog was "accepted" by default; tests that need a
            # different behavior should monkeypatch `SettingsWindow`.
            return 1

        def get_library(self) -> MediaLibrary:
            return self._library


def main() -> None:  # pragma: no cover - manual GUI entrypoint
    if not _HAVE_QT:
        print("PyQt6 unavailable; settings UI cannot start in this environment.")
        sys.exit(1)

    QApplication.instance() or QApplication(sys.argv)
    win = SettingsWindow()
    if win.exec() == QDialog.DialogCode.Accepted:
        lib = win.get_library()
        print(f"Session starting with {len(lib.files)} file(s), chaos={lib.chaos_mode}")
    else:
        print("Cancelled.")
    sys.exit(0)


if __name__ == "__main__":
    main()
