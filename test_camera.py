import pytest
from unittest.mock import MagicMock
import numpy as np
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

    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    mock_cap.read.side_effect = [(True, dummy_frame), (False, None)]

    monkeypatch.setattr(camera.cv2, "imshow", lambda *args, **kwargs: None)
    monkeypatch.setattr(camera.cv2, "waitKey", lambda x: 0)

    mock_tracker = MagicMock()
    mock_tracker.process_frame.return_value = ((0.5, 0.5), "Focused")
    mock_tracker.is_calibrated = True
    monkeypatch.setattr(camera, "GazeTracker", lambda: mock_tracker)

    camera.run_feed(mock_cap)

    assert mock_cap.read.call_count == 2


def test_run_feed_quit_on_q_key(monkeypatch):
    mock_cap = MagicMock()

    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    mock_cap.read.return_value = (True, dummy_frame)

    key_presses = [ord("q")]

    def mock_waitKey(_):
        return key_presses.pop(0) if key_presses else 0

    monkeypatch.setattr(camera.cv2, "imshow", lambda *args, **kwargs: None)
    monkeypatch.setattr(camera.cv2, "waitKey", mock_waitKey)

    mock_tracker = MagicMock()
    mock_tracker.process_frame.return_value = ((0.5, 0.5), "Focused")
    mock_tracker.is_calibrated = True
    monkeypatch.setattr(camera, "GazeTracker", lambda: mock_tracker)

    camera.run_feed(mock_cap)

    assert mock_cap.read.call_count == 1


def test_main(monkeypatch):
    mock_cap = MagicMock()
    mock_cap.isOpened.return_value = True
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    mock_cap.read.side_effect = [(True, dummy_frame), (False, None)]

    monkeypatch.setattr(camera.cv2, "VideoCapture", lambda idx: mock_cap)
    monkeypatch.setattr(camera.cv2, "imshow", lambda *args, **kwargs: None)
    monkeypatch.setattr(camera.cv2, "waitKey", lambda x: 0)
    monkeypatch.setattr(camera.cv2, "destroyAllWindows", lambda: None)

    mock_tracker = MagicMock()
    mock_tracker.process_frame.return_value = ((0.5, 0.5), "Focused")
    mock_tracker.is_calibrated = True
    monkeypatch.setattr(camera, "GazeTracker", lambda: mock_tracker)

    mock_cap.release = MagicMock()

    camera.main()

    assert mock_cap.release.called
    assert mock_cap.read.call_count == 2


def _make_mock_landmarks(x: float = 0.5, y: float = 0.5) -> list:
    """Return a flat list of 478 mock NormalizedLandmark-like objects."""
    return [MagicMock(x=x, y=y) for _ in range(478)]


def _make_mock_landmarker(face_landmarks: list):
    """Return a mock FaceLandmarker whose detect() returns the given landmark list."""
    mock_result = MagicMock()
    mock_result.face_landmarks = [face_landmarks]
    mock_lm = MagicMock()
    mock_lm.detect.return_value = mock_result
    return mock_lm


def test_gaze_tracker_init(monkeypatch):
    monkeypatch.setattr(camera, "_TASKS_AVAILABLE", False)
    tracker = camera.GazeTracker()

    assert tracker.calibration_frames == 0
    assert tracker.required_calibration_frames == 60
    assert tracker.baseline_iris is None
    assert tracker.is_calibrated is False
    assert tracker.focus_threshold == 0.015


def test_get_iris_center(monkeypatch):
    monkeypatch.setattr(camera, "_TASKS_AVAILABLE", False)
    tracker = camera.GazeTracker()

    # Tasks API: flat list of NormalizedLandmark-like objects
    lms = _make_mock_landmarks()
    for i in [474, 475, 476, 477]:  # left iris
        lms[i].x = 0.4
        lms[i].y = 0.5
    for i in [469, 470, 471, 472]:  # right iris
        lms[i].x = 0.6
        lms[i].y = 0.5

    result = tracker.get_iris_center(lms)

    assert result is not None
    assert len(result) == 2
    assert np.isclose(result[0], 0.5)
    assert np.isclose(result[1], 0.5)


def test_process_frame_no_face(monkeypatch):
    monkeypatch.setattr(camera, "_TASKS_AVAILABLE", False)
    tracker = camera.GazeTracker()
    tracker._landmarker = None
    tracker.haar_cascade = None

    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    result = tracker.process_frame(dummy_frame)

    assert result == (None, "No Face Detected")


def test_process_frame_calibration(monkeypatch):
    monkeypatch.setattr(camera, "_TASKS_AVAILABLE", False)
    tracker = camera.GazeTracker()
    tracker._landmarker = _make_mock_landmarker(_make_mock_landmarks())

    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    iris_pos, status = tracker.process_frame(dummy_frame)

    assert "Calibrating" in status
    assert tracker.calibration_frames == 1
    assert tracker.baseline_iris is not None


def test_process_frame_focused(monkeypatch):
    monkeypatch.setattr(camera, "_TASKS_AVAILABLE", False)
    tracker = camera.GazeTracker()
    tracker._landmarker = _make_mock_landmarker(_make_mock_landmarks())
    tracker.is_calibrated = True
    tracker.baseline_iris = np.array([0.5, 0.5])

    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    iris_pos, status = tracker.process_frame(dummy_frame)

    assert status == "Focused"
    assert iris_pos is not None


def test_process_frame_distracted(monkeypatch):
    monkeypatch.setattr(camera, "_TASKS_AVAILABLE", False)
    tracker = camera.GazeTracker()
    tracker._landmarker = _make_mock_landmarker(_make_mock_landmarks())
    tracker.is_calibrated = True
    tracker.baseline_iris = np.array([0.3, 0.3])

    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    # Distracted must persist across multiple consecutive frames to avoid
    # single-frame spikes (such as blinks) causing an immediate distraction.
    persistence = getattr(tracker, "_distracted_persistence", 3)
    # For the first (persistence-1) frames we should still be reported as Focused
    for _ in range(max(0, persistence - 1)):
        iris_pos, status = tracker.process_frame(dummy_frame)
        assert status == "Focused"

    # On the Nth consecutive noisy frame, we should transition to Distracted
    iris_pos, status = tracker.process_frame(dummy_frame)
    assert status == "Distracted!"
