import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["GRACE_PERIOD"] = "0.01"  # Make session timers fire almost instantly

import pytest
import numpy as np
from unittest.mock import MagicMock

try:
    import main as main_module
    from settings import MediaLibrary
except Exception as exc:
    pytest.skip(
        f"Requirements unavailable: {exc}",
        allow_module_level=True,
    )

pytestmark = pytest.mark.gui


def _mock_settings_window(monkeypatch, files=None, chaos_mode=False, chaos_count=3):
    """Patch SettingsWindow so main() doesn't block on the dialog."""
    mock_library = MediaLibrary(
        files=files or ["/fake/clip.mp4"],
        chaos_mode=chaos_mode,
        chaos_count=chaos_count,
    )
    mock_win = MagicMock()
    # Use the actual enum so it matches the check in main.py exactly
    mock_win.exec.return_value = main_module.QDialog.DialogCode.Accepted
    mock_win.get_library.return_value = mock_library
    monkeypatch.setattr(main_module, "SettingsWindow", lambda: mock_win)
    return mock_library


def test_main_integration(monkeypatch):
    # Mock MediaController to prevent actual media playback, a common source of hangs
    mock_media_controller_instance = MagicMock()
    monkeypatch.setattr(
        main_module, "MediaController", lambda: mock_media_controller_instance
    )
    _mock_settings_window(monkeypatch)

    mock_cap = MagicMock()
    mock_cap.isOpened.return_value = True

    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    mock_cap.read.return_value = (True, dummy_frame)

    monkeypatch.setattr(main_module, "get_camera", lambda index=0: mock_cap)
    monkeypatch.setattr(main_module.cv2, "imshow", lambda *args: None)

    # Simulate waitKey to process exactly 80 frames and then quit cleanly
    key_presses = [0] * 80 + [ord("q")]

    def mock_wait_key(*args):
        if key_presses:
            return key_presses.pop(0)
        return ord("q")

    monkeypatch.setattr(main_module.cv2, "waitKey", mock_wait_key)
    monkeypatch.setattr(main_module.cv2, "destroyAllWindows", lambda: None)

    mock_tracker = MagicMock()
    mock_tracker.face_mesh = MagicMock()
    # Prevent MagicMock math crash in process_and_draw
    mock_tracker._last_detection_result = None
    mock_tracker.last_face_bbox = None
    monkeypatch.setattr(main_module, "GazeTracker", lambda: mock_tracker)

    statuses = (
        ["Calibrating"] * 5
        + ["Focused"] * 5
        + ["Distracted!"] * 30
        + ["Focused"] * 20
    )

    def mock_process_and_draw(tracker, frame):
        status = statuses.pop(0) if statuses else "Focused"
        return frame, None, status

    monkeypatch.setattr(main_module, "process_and_draw", mock_process_and_draw)

    # GUARANTEED FAILSAFE: Force the real Qt event loop to quit after exactly 3.5 seconds.
    # This mathematical bound ensures the test can NEVER hang infinitely.
    app = main_module.QApplication.instance() or main_module.QApplication([])
    failsafe_timer = main_module.QTimer()
    failsafe_timer.setSingleShot(True)
    failsafe_timer.timeout.connect(app.quit)
    failsafe_timer.start(3500)

    try:
        main_module.main()
    except SystemExit as e:
        assert e.code == 0
    finally:
        failsafe_timer.stop()  # Clean up so it doesn't randomly fire in later tests

    assert mock_cap.release.called
    # Verify that the distraction caused a punishment (media played)
    # and the return to focus cleared it.
    mock_media_controller_instance.play.assert_called_once()
    mock_media_controller_instance.stop.assert_called()


def test_main_camera_failure(monkeypatch, capsys):
    # Also mock MediaController here to be safe, though it shouldn't be reached
    monkeypatch.setattr(main_module, "MediaController", MagicMock())

    _mock_settings_window(monkeypatch)

    def mock_get_camera(index=0):
        raise RuntimeError("Camera boom")

    monkeypatch.setattr(main_module, "get_camera", mock_get_camera)

    try:
        main_module.main()
    except SystemExit as e:
        assert e.code == 1

    captured = capsys.readouterr()
    assert "Failed to initialize camera: Camera boom" in captured.out
