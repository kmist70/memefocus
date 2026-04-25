import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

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
    mock_win.exec.return_value = 1  # QDialog.DialogCode.Accepted == 1
    mock_win.get_library.return_value = mock_library
    monkeypatch.setattr(main_module, "SettingsWindow", lambda: mock_win)
    return mock_library


def test_main_integration(monkeypatch):
    _mock_settings_window(monkeypatch)

    mock_cap = MagicMock()
    mock_cap.isOpened.return_value = True

    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    mock_cap.read.return_value = (True, dummy_frame)

    monkeypatch.setattr(main_module, "get_camera", lambda index=0: mock_cap)
    monkeypatch.setattr(main_module.cv2, "imshow", lambda *args: None)

    key_presses = [0, 0, ord("q")]

    def mock_wait_key(*args):
        if key_presses:
            return key_presses.pop(0)
        return ord("q")

    monkeypatch.setattr(main_module.cv2, "waitKey", mock_wait_key)
    monkeypatch.setattr(main_module.cv2, "destroyAllWindows", lambda: None)

    mock_tracker = MagicMock()
    mock_tracker.face_mesh = MagicMock()
    monkeypatch.setattr(main_module, "GazeTracker", lambda: mock_tracker)

    statuses = ["Distracted!", "Focused", "Focused"]

    def mock_process_and_draw(tracker, frame):
        status = statuses.pop(0) if statuses else "Focused"
        return frame, (0.5, 0.5), status

    monkeypatch.setattr(main_module, "process_and_draw", mock_process_and_draw)

    original_start = main_module.QTimer.start

    def fast_start(self, ms):
        original_start(self, 1)

    monkeypatch.setattr(main_module.QTimer, "start", fast_start)

    try:
        main_module.main()
    except SystemExit as e:
        assert e.code == 0

    assert mock_cap.release.called


def test_main_camera_failure(monkeypatch, capsys):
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
