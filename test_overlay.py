import os
import sys

# Must be set before any PyQt6 import so tests run headless (no display needed)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

# If PyQt6 or required native Qt libs are unavailable, skip this module.
try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication
    from overlay import OverlayWindow
except Exception as exc:  # pragma: no cover - environment dependent
    pytest.skip(
        f"PyQt6/Qt runtime unavailable in this environment: {exc}",
        allow_module_level=True,
    )

# mark these tests as GUI/integration so CI can skip them by default
pytestmark = pytest.mark.gui


@pytest.fixture(scope="module")
def app():
    """Single QApplication shared across all overlay tests."""
    instance = QApplication.instance() or QApplication(sys.argv)
    yield instance


@pytest.fixture
def window(app):
    """Fresh OverlayWindow for each test, closed afterwards."""
    w = OverlayWindow()
    yield w
    w._tick_timer.stop()  # Prevent orphaned timers from polluting the event loop
    w.close()


# ---------------------------------------------------------------------------
# Window flags
# ---------------------------------------------------------------------------


def test_always_on_top_flag(window):
    assert window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint


def test_frameless_flag(window):
    assert window.windowFlags() & Qt.WindowType.FramelessWindowHint


def test_click_through_flag(window):
    assert window.windowFlags() & Qt.WindowType.WindowTransparentForInput


# ---------------------------------------------------------------------------
# Window attributes
# ---------------------------------------------------------------------------


def test_translucent_background_attribute(window):
    assert window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)


def test_show_without_activating_attribute(window):
    assert window.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)


# ---------------------------------------------------------------------------
# Visibility lifecycle
# ---------------------------------------------------------------------------


def test_overlay_starts_hidden(window):
    assert not window.isVisible()


def test_show_overlay_makes_visible(window):
    window.show_overlay()
    assert window.isVisible()


def test_hide_overlay_makes_hidden(window):
    window.show_overlay()
    window.hide_overlay()
    assert not window.isVisible()


def test_show_hide_show_cycles_correctly(window):
    window.show_overlay()
    window.hide_overlay()
    window.show_overlay()
    assert window.isVisible()


# ---------------------------------------------------------------------------
# Warning phase — show_warning / hide_warning
# ---------------------------------------------------------------------------


def test_show_warning_makes_overlay_visible(window, app):
    window.show_warning(3.0)
    app.processEvents()
    assert window.isVisible()


def test_show_warning_sets_warning_mode(window, app):
    window.show_warning(3.0)
    app.processEvents()
    assert window._warning_mode is True


def test_show_warning_sets_remaining(window, app):
    window.show_warning(5.0)
    app.processEvents()
    assert window._remaining == pytest.approx(5.0)


def test_hide_warning_clears_warning_mode(window, app):
    window.show_warning(3.0)
    app.processEvents()
    window.hide_warning()
    app.processEvents()
    assert window._warning_mode is False


def test_hide_warning_keeps_overlay_visible(window, app):
    window.show_warning(3.0)
    app.processEvents()
    window.hide_warning()
    app.processEvents()
    assert window.isVisible()


def test_warning_remaining_decreases_on_tick(window, app):
    window.show_warning(3.0)
    app.processEvents()
    before = window._remaining
    window._tick()
    assert window._remaining < before


def test_remaining_does_not_go_below_zero(window):
    window._remaining = 0.05
    window._tick()
    assert window._remaining == pytest.approx(0.0)
