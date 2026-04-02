import pytest
from unittest.mock import MagicMock
import camera


def test_get_camera_success(monkeypatch):
    mock_cap = MagicMock()
    mock_cap.isOpened.return_value = True

    monkeypatch.setattr(camera.cv2, "VideoCapture", lambda idx: mock_cap)

    cap = camera.get_camera(0)

    assert cap is mock_cap
    mock_cap.isOpened.assert_called_once()


def test_get_camera_failure(monkeypatch):
    mock_cap = MagicMock()
    mock_cap.isOpened.return_value = False

    monkeypatch.setattr(camera.cv2, "VideoCapture", lambda idx: mock_cap)

    with pytest.raises(RuntimeError):
        camera.get_camera(0)


def test_run_feed_break_on_read_failure(monkeypatch):
    mock_cap = MagicMock()

    mock_cap.read.side_effect = [(True, "frame1"), (False, None)]

    monkeypatch.setattr(camera.cv2, "imshow", lambda *args, **kwargs: None)
    monkeypatch.setattr(camera.cv2, "waitKey", lambda x: 0)

    camera.run_feed(mock_cap)

    assert mock_cap.read.call_count == 2


def test_run_feed_quit_on_q_key(monkeypatch):
    mock_cap = MagicMock()

    mock_cap.read.return_value = (True, "frame")

    key_presses = [ord("q")]

    def mock_waitKey(_):
        return key_presses.pop(0) if key_presses else 0

    monkeypatch.setattr(camera.cv2, "imshow", lambda *args, **kwargs: None)
    monkeypatch.setattr(camera.cv2, "waitKey", mock_waitKey)

    camera.run_feed(mock_cap)

    assert mock_cap.read.call_count == 1


def test_main(monkeypatch):
    mock_cap = MagicMock()
    mock_cap.isOpened.return_value = True
    mock_cap.read.side_effect = [(True, "frame"), (False, None)]

    monkeypatch.setattr(camera.cv2, "VideoCapture", lambda idx: mock_cap)
    monkeypatch.setattr(camera.cv2, "imshow", lambda *args, **kwargs: None)
    monkeypatch.setattr(camera.cv2, "waitKey", lambda x: 0)
    monkeypatch.setattr(camera.cv2, "destroyAllWindows", lambda: None)

    mock_cap.release = MagicMock()

    camera.main()

    assert mock_cap.release.called
    assert mock_cap.read.call_count == 2
