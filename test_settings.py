"""GUI tests for SettingsWindow (skipped in headless CI, runs in full GUI job)."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

try:
    from PyQt6.QtWidgets import QApplication
    from settings import MediaLibrary, SettingsWindow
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


def test_chaos_spinbox_disabled_when_unchecked(win):
    win.chaos_checkbox.setChecked(True)
    win.chaos_checkbox.setChecked(False)
    assert not win.chaos_count_spin.isEnabled()


def test_get_library_returns_defaults(win):
    lib = win.get_library()
    assert isinstance(lib, MediaLibrary)
    assert lib.chaos_mode is False
    assert lib.chaos_count == 3


def test_get_library_reflects_chaos_settings(win):
    win.chaos_checkbox.setChecked(True)
    win.chaos_count_spin.setValue(7)
    lib = win.get_library()
    assert lib.chaos_mode is True
    assert lib.chaos_count == 7


def test_add_file_appears_in_list(win, tmp_path):
    fake = str(tmp_path / "clip.mp4")
    open(fake, "w").close()
    win._add_file(fake)
    assert win.file_list.count() == 1
    assert win.file_list.item(0).text() == fake


def test_add_duplicate_file_ignored(win, tmp_path):
    fake = str(tmp_path / "dup.mp4")
    open(fake, "w").close()
    win._add_file(fake)
    win._add_file(fake)
    assert win.file_list.count() == 1


def test_remove_selected_removes_item(win, tmp_path):
    fake = str(tmp_path / "remove_me.mp4")
    open(fake, "w").close()
    win._add_file(fake)
    count_before = win.file_list.count()
    win.file_list.setCurrentRow(0)
    win._remove_selected()
    assert win.file_list.count() == count_before - 1


def test_remove_with_no_selection_is_noop(win):
    win.file_list.clearSelection()
    win.file_list.setCurrentRow(-1)
    before = win.file_list.count()
    win._remove_selected()
    assert win.file_list.count() == before
