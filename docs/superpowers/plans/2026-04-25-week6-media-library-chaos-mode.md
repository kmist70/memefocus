# Week 6: Media Library & Chaos Mode Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a startup settings window where users upload local media files and optionally enable Chaos Mode (N clips layered simultaneously), then wire both into the distraction handler.

**Architecture:** A new `settings.py` module owns a `MediaLibrary` dataclass (persisted as `media_library.json`) and a `SettingsWindow(QDialog)` launcher. `main.py` shows the dialog at startup and uses the returned `MediaLibrary` to drive `MediaController.play()` (normal) or `MediaController.chaos()` (chaos mode) when distraction is detected.

**Tech Stack:** Python 3.11+, PyQt6 6.5+, python-vlc, pytest, black, ruff

---

## File Map

| Action | File | Responsibility |
|--------|------|---------------|
| Create | `settings.py` | `MediaLibrary` dataclass + JSON persistence + `SettingsWindow(QDialog)` |
| Create | `test_settings.py` | Unit/GUI tests for `MediaLibrary` and `SettingsWindow` |
| Modify | `main.py` | Show `SettingsWindow` on startup; use `library` for play/chaos dispatch |
| Verify | `media/controller.py` | `chaos()` already implemented — no changes needed |

---

## Task 1: `MediaLibrary` Dataclass + JSON Persistence

**Files:**
- Create: `settings.py`
- Create: `test_settings.py`

### Step 1.1: Write failing tests for `MediaLibrary`

Create `test_settings.py`:

```python
import json
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from settings import MediaLibrary


def test_default_values():
    lib = MediaLibrary(files=[])
    assert lib.chaos_mode is False
    assert lib.chaos_count == 3


def test_to_dict_roundtrip():
    lib = MediaLibrary(files=["/a/b.mp4"], chaos_mode=True, chaos_count=5)
    d = lib.to_dict()
    assert d == {"files": ["/a/b.mp4"], "chaos_mode": True, "chaos_count": 5}
    restored = MediaLibrary.from_dict(d)
    assert restored == lib


def test_save_and_load(tmp_path):
    path = str(tmp_path / "lib.json")
    lib = MediaLibrary(files=["/foo/bar.mp4"], chaos_mode=True, chaos_count=2)
    lib.save(path)
    loaded = MediaLibrary.load(path)
    assert loaded == lib


def test_load_missing_file(tmp_path):
    path = str(tmp_path / "nonexistent.json")
    lib = MediaLibrary.load(path)
    assert lib.files == []
    assert lib.chaos_mode is False


def test_load_prunes_missing_files(tmp_path):
    path = str(tmp_path / "lib.json")
    real = str(tmp_path / "real.mp4")
    open(real, "w").close()
    lib = MediaLibrary(files=[real, "/definitely/does/not/exist.mp4"])
    lib.save(path)
    loaded = MediaLibrary.load(path)
    assert loaded.files == [real]
```

- [ ] **Run to verify failure:**
```
.venv/bin/pytest test_settings.py::test_default_values -v
```
Expected: `ModuleNotFoundError: No module named 'settings'`

### Step 1.2: Implement `MediaLibrary` in `settings.py`

Create `settings.py` (dataclass section only — UI comes in Task 2):

```python
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field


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
```

- [ ] **Run tests:**
```
.venv/bin/pytest test_settings.py -v
```
Expected: 5 passed

- [ ] **Commit:**
```bash
git add settings.py test_settings.py
git commit -m "feat: add MediaLibrary dataclass with JSON persistence"
```

---

## Task 2: `SettingsWindow` PyQt6 Dialog

**Files:**
- Modify: `settings.py` (append UI class)
- Modify: `test_settings.py` (append GUI tests)

### Step 2.1: Write failing GUI tests for `SettingsWindow`

Append to `test_settings.py`:

```python
try:
    from PyQt6.QtWidgets import QApplication, QDialogButtonBox
    from PyQt6.QtCore import Qt
    from settings import SettingsWindow
except Exception as exc:
    pytest.skip(f"PyQt6 unavailable: {exc}", allow_module_level=True)

pytestmark = pytest.mark.gui


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication(sys.argv)


@pytest.fixture
def win(app, tmp_path):
    lib_path = str(tmp_path / "lib.json")
    w = SettingsWindow(library_path=lib_path)
    yield w
    w.close()


def test_window_starts_with_empty_list(win):
    assert win.file_list.count() == 0


def test_chaos_spinbox_disabled_by_default(win):
    assert not win.chaos_count_spin.isEnabled()


def test_chaos_spinbox_enabled_when_checkbox_checked(win):
    win.chaos_checkbox.setChecked(True)
    assert win.chaos_count_spin.isEnabled()


def test_get_library_returns_media_library(win):
    win.chaos_checkbox.setChecked(True)
    win.chaos_count_spin.setValue(4)
    lib = win.get_library()
    assert isinstance(lib, MediaLibrary)
    assert lib.chaos_mode is True
    assert lib.chaos_count == 4


def test_remove_selected_removes_item(win, tmp_path):
    fake = str(tmp_path / "clip.mp4")
    open(fake, "w").close()
    win._add_file(fake)
    assert win.file_list.count() == 1
    win.file_list.setCurrentRow(0)
    win._remove_selected()
    assert win.file_list.count() == 0
```

- [ ] **Run to verify failure:**
```
.venv/bin/pytest test_settings.py -k "test_window" -v
```
Expected: `ImportError` or `AttributeError` (SettingsWindow not yet defined)

### Step 2.2: Implement `SettingsWindow` in `settings.py`

Append after the `MediaLibrary` class:

```python
import sys
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QListWidget,
    QPushButton,
    QCheckBox,
    QSpinBox,
    QLabel,
    QFileDialog,
    QDialogButtonBox,
    QMessageBox,
)
from PyQt6.QtCore import Qt

_MEDIA_FILTER = "Media Files (*.mp4 *.mov *.webm *.mp3 *.wav)"
_DEFAULT_LIBRARY_PATH = os.path.join(os.path.dirname(__file__), "media_library.json")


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
        paths, _ = QFileDialog.getOpenFileNames(self, "Add Media Files", "", _MEDIA_FILTER)
        for path in paths:
            self._add_file(path)

    def _add_file(self, path: str) -> None:
        existing = [self.file_list.item(i).text() for i in range(self.file_list.count())]
        if path not in existing:
            self.file_list.addItem(path)

    def _remove_selected(self) -> None:
        row = self.file_list.currentRow()
        if row >= 0:
            self.file_list.takeItem(row)

    def _on_chaos_toggled(self, checked: bool) -> None:
        self.chaos_count_spin.setEnabled(checked)

    def _on_accept(self) -> None:
        files = [self.file_list.item(i).text() for i in range(self.file_list.count())]
        if not files:
            QMessageBox.warning(self, "No Media", "Add at least one media file before starting.")
            return
        self._library = MediaLibrary(
            files=files,
            chaos_mode=self.chaos_checkbox.isChecked(),
            chaos_count=self.chaos_count_spin.value(),
        )
        self._library.save(self._library_path)
        self.accept()

    def get_library(self) -> MediaLibrary:
        return self._library
```

- [ ] **Run GUI tests:**
```
.venv/bin/pytest test_settings.py -v
```
Expected: all pass (non-GUI tests always; GUI tests if Qt available, else skipped)

- [ ] **Commit:**
```bash
git add settings.py test_settings.py
git commit -m "feat: add SettingsWindow launcher dialog"
```

---

## Task 3: Wire `SettingsWindow` into `main.py`

**Files:**
- Modify: `main.py`

### Step 3.1: Replace `_find_first_media` with library-based dispatch

Open `main.py`. Make these changes:

1. **Add imports** at top (after existing imports):
```python
import random
from settings import MediaLibrary, SettingsWindow
from PyQt6.QtWidgets import QDialog
```

2. **Replace** the `_find_first_media` helper and `media_file = _find_first_media()` lines with:
```python
    settings_win = SettingsWindow()
    if settings_win.exec() != QDialog.DialogCode.Accepted:
        sys.exit(0)
    library = settings_win.get_library()
```

3. **Replace** the distraction block (the `if media_file:` section) with:
```python
                        if library.files:
                            if library.chaos_mode:
                                media_controller.chaos(
                                    library.files, count=library.chaos_count
                                )
                            else:
                                media_controller.play(random.choice(library.files))
```

4. **Remove** the now-unused `import glob` if it's only used by `_find_first_media`.

### Step 3.2: Update integration test to mock `SettingsWindow`

**IMPORTANT:** Both `test_main_integration` and `test_main_camera_failure` call `main_module.main()`, which now shows `SettingsWindow` before anything else. Both tests will hang without a monkeypatch for `SettingsWindow`. Patch it **before** calling `main_module.main()` in both tests.

In `test_integration.py`, add at the top:
```python
from settings import MediaLibrary
```

Add this helper at module level:
```python
def _mock_settings_window(monkeypatch, files=None, chaos_mode=False, chaos_count=3):
    """Patch SettingsWindow so main() doesn't block on the dialog."""
    mock_library = MediaLibrary(
        files=files or ["/fake/clip.mp4"],
        chaos_mode=chaos_mode,
        chaos_count=chaos_count,
    )
    mock_win = MagicMock()
    mock_win.exec.return_value = 1  # QDialog.DialogCode.Accepted == 1
    mock_win.get_library.return_value = mock_library
    monkeypatch.setattr(main_module, "SettingsWindow", lambda: mock_win)
    return mock_library
```

In `test_main_integration`, call `_mock_settings_window(monkeypatch)` **before** `main_module.main()`.

In `test_main_camera_failure`, also call `_mock_settings_window(monkeypatch)` **before** `main_module.main()` — the camera failure happens after `SettingsWindow` returns, so the patch is still required.

- [ ] **Run full test suite:**
```
.venv/bin/pytest test_camera.py test_settings.py test_overlay.py test_integration.py -v
```
Expected: all non-GUI pass; GUI marked as skipped or pass depending on environment

- [ ] **Commit:**
```bash
git add main.py test_integration.py
git commit -m "feat: show SettingsWindow on startup; dispatch play/chaos from MediaLibrary"
```

---

## Task 4: Linting & Formatting

**Files:** All modified files

### Step 4.1: Run black

```bash
.venv/bin/black settings.py main.py test_settings.py test_integration.py
```

### Step 4.2: Run ruff

```bash
.venv/bin/ruff check settings.py main.py test_settings.py test_integration.py --fix
```

Fix any remaining ruff issues manually if `--fix` leaves any.

### Step 4.3: Run full test suite again to confirm nothing broke

```bash
.venv/bin/pytest test_camera.py test_settings.py test_overlay.py test_integration.py -v
```

- [ ] **Commit formatting fixes:**
```bash
git add settings.py main.py test_settings.py test_integration.py
git commit -m "style: apply black and ruff to week 6 files"
```

---

## Task 5: Pre-merge Verification

- [ ] Run `pytest` with coverage and confirm no regressions:
```bash
.venv/bin/pytest test_camera.py test_settings.py -v --cov=settings --cov=camera --cov-report=term-missing
```

- [ ] Confirm `black --check` passes:
```bash
.venv/bin/black --check settings.py main.py test_settings.py test_integration.py
```

- [ ] Confirm `ruff check` passes with zero errors:
```bash
.venv/bin/ruff check settings.py main.py test_settings.py test_integration.py
```

- [ ] Final commit if anything was missed, otherwise the branch is ready for PR.
