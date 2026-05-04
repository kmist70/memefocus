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
    mock_tracker._last_detection_result = None
    mock_tracker.last_face_bbox = None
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
    mock_tracker._last_detection_result = None
    mock_tracker.last_face_bbox = None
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
    mock_tracker._last_detection_result = None
    mock_tracker.last_face_bbox = None
    monkeypatch.setattr(camera, "GazeTracker", lambda: mock_tracker)

    mock_cap.release = MagicMock()

    camera.main()

    assert mock_cap.release.called
    assert mock_cap.read.call_count == 2


def test_gaze_tracker_init(monkeypatch):
    monkeypatch.setattr(camera, "mp", MagicMock())
    monkeypatch.setattr(camera, "_TASKS_AVAILABLE", False)  # Prevent background thread spawn
    tracker = camera.GazeTracker()

    assert tracker.calibration_frames == 0
    assert tracker.required_calibration_frames == 60
    assert tracker.baseline_iris is None
    assert tracker.is_calibrated is False
    assert tracker.focus_threshold == 0.05


def test_get_iris_center(monkeypatch):
    monkeypatch.setattr(camera, "mp", MagicMock())
    monkeypatch.setattr(camera, "_TASKS_AVAILABLE", False)
    tracker = camera.GazeTracker()

    # Mock landmarks
    mock_landmarks = [MagicMock() for _ in range(478)]

    # Set iris point coordinates
    for i in [474, 475, 476, 477]:  # left iris
        mock_landmarks[i].x = 0.4
        mock_landmarks[i].y = 0.5

    for i in [469, 470, 471, 472]:  # right iris
        mock_landmarks[i].x = 0.6
        mock_landmarks[i].y = 0.5

    result = tracker.get_iris_center(mock_landmarks)

    assert result is not None
    assert len(result) == 2
    assert np.isclose(result[0], 0.5)  # average of 0.4 and 0.6
    assert np.isclose(result[1], 0.5)


def test_process_frame_no_face(monkeypatch):
    monkeypatch.setattr(camera, "mp", MagicMock())
    monkeypatch.setattr(camera, "_TASKS_AVAILABLE", False)
    tracker = camera.GazeTracker()
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    mock_landmarker = MagicMock()
    mock_landmarker.detect.return_value = MagicMock(face_landmarks=[])
    tracker._landmarker = mock_landmarker

    monkeypatch.setattr(camera.cv2, "cvtColor", lambda x, y: x)

    result = tracker.process_frame(dummy_frame)

    assert result == (None, "No Face Detected")


def test_process_frame_calibration(monkeypatch):
    monkeypatch.setattr(camera, "mp", MagicMock())
    monkeypatch.setattr(camera, "_TASKS_AVAILABLE", False)
    tracker = camera.GazeTracker()
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    # Mock landmarker and landmarks
    mock_landmarks = [MagicMock(x=0.5, y=0.5) for _ in range(478)]

    mock_landmarker = MagicMock()
    mock_landmarker.detect.return_value = MagicMock(
        face_landmarks=[mock_landmarks]
    )
    tracker._landmarker = mock_landmarker

    monkeypatch.setattr(camera.cv2, "cvtColor", lambda x, y: x)

    iris_pos, status = tracker.process_frame(dummy_frame)

    assert "Calibrating" in status
    assert tracker.calibration_frames == 1
    assert tracker.baseline_iris is not None


def test_process_frame_focused(monkeypatch):
    monkeypatch.setattr(camera, "mp", MagicMock())
    monkeypatch.setattr(camera, "_TASKS_AVAILABLE", False)
    tracker = camera.GazeTracker()
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    # Mock landmarker and landmarks
    mock_landmarks = [MagicMock(x=0.5, y=0.5) for _ in range(478)]

    mock_landmarker = MagicMock()
    mock_landmarker.detect.return_value = MagicMock(
        face_landmarks=[mock_landmarks]
    )
    tracker._landmarker = mock_landmarker

    monkeypatch.setattr(camera.cv2, "cvtColor", lambda x, y: x)

    # Manually calibrate
    tracker.is_calibrated = True
    tracker.baseline_iris = np.array([0.5, 0.5])

    iris_pos, status = tracker.process_frame(dummy_frame)

    assert status == "Focused"
    assert iris_pos is not None


def test_process_frame_distracted(monkeypatch):
    monkeypatch.setattr(camera, "mp", MagicMock())
    monkeypatch.setattr(camera, "_TASKS_AVAILABLE", False)
    tracker = camera.GazeTracker()
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    # Mock landmarker and landmarks with different iris position
    mock_landmarks = [MagicMock(x=0.5, y=0.5) for _ in range(478)]

    mock_landmarker = MagicMock()
    mock_landmarker.detect.return_value = MagicMock(
        face_landmarks=[mock_landmarks]
    )
    tracker._landmarker = mock_landmarker

    monkeypatch.setattr(camera.cv2, "cvtColor", lambda x, y: x)

    # Manually calibrate with baseline far from current position
    tracker.is_calibrated = True
    tracker.baseline_iris = np.array([0.3, 0.3])
    # Force instant distraction for the test
    tracker._distracted_persistence = 1

    iris_pos, status = tracker.process_frame(dummy_frame)

    assert status == "Distracted!"


def test_process_frame_looking_away(monkeypatch):
    monkeypatch.setattr(camera, "mp", MagicMock())
    monkeypatch.setattr(camera, "_TASKS_AVAILABLE", False)
    tracker = camera.GazeTracker()
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    # Mock landmarker and landmarks with different iris position
    mock_landmarks = [MagicMock(x=0.5, y=0.5) for _ in range(478)]

    mock_landmarker = MagicMock()
    mock_landmarker.detect.return_value = MagicMock(
        face_landmarks=[mock_landmarks]
    )
    tracker._landmarker = mock_landmarker

    monkeypatch.setattr(camera.cv2, "cvtColor", lambda x, y: x)

    # Manually calibrate with baseline far from current position
    tracker.is_calibrated = True
    tracker.baseline_iris = np.array([0.3, 0.3])
    # Ensure persistence is high enough so it triggers "Looking away..." first
    tracker._distracted_persistence = 30

    iris_pos, status = tracker.process_frame(dummy_frame)

    assert status == "Looking away..."
