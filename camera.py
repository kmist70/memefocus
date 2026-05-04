import cv2
import mediapipe as mp
import os
import time
from typing import Any, Optional
import numpy as np

try:
    from mediapipe.tasks.python import vision as _mp_vision
    from mediapipe.tasks.python.core import base_options as _mp_base_options

    _TASKS_AVAILABLE = True
except Exception:
    _TASKS_AVAILABLE = False

_LEFT_IRIS_INDICES = [474, 475, 476, 477]
_RIGHT_IRIS_INDICES = [469, 470, 471, 472]

_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "face_landmarker/face_landmarker/float16/1/face_landmarker.task"
)
_FACE_LANDMARKER_MODEL = os.path.join(os.path.dirname(__file__), "face_landmarker.task")


def _ensure_model(path: str) -> bool:
    if os.path.exists(path):
        return True
    try:
        import urllib.request

        print("[MemeFocus] Downloading face landmarker model (~4 MB)...")
        urllib.request.urlretrieve(_MODEL_URL, path)
        print("[MemeFocus] Model downloaded successfully.")
        return True
    except Exception as e:
        print(f"[MemeFocus] Could not download model: {e}")
        return False


class GazeTracker:
    def __init__(self):
        min_det = float(os.environ.get("MP_MIN_DETECTION_CONFIDENCE", "0.5"))
        min_track = float(os.environ.get("MP_MIN_TRACKING_CONFIDENCE", "0.5"))

        self._landmarker = None
        # face_mesh kept as public attr so main.py cleanup (face_mesh.close()) still works
        self.face_mesh = None

        if _TASKS_AVAILABLE and _ensure_model(_FACE_LANDMARKER_MODEL):
            try:
                options = _mp_vision.FaceLandmarkerOptions(
                    base_options=_mp_base_options.BaseOptions(
                        model_asset_path=_FACE_LANDMARKER_MODEL
                    ),
                    running_mode=_mp_vision.RunningMode.IMAGE,
                    num_faces=1,
                    min_face_detection_confidence=min_det,
                    min_face_presence_confidence=min_det,
                    min_tracking_confidence=min_track,
                )
                self._landmarker = _mp_vision.FaceLandmarker.create_from_options(
                    options
                )
                self.face_mesh = self._landmarker
            except Exception as e:
                print(
                    f"[MemeFocus] FaceLandmarker init failed: {e} — using Haar fallback"
                )

        self.calibration_frames = 0
        self.required_calibration_frames = int(
            os.environ.get("REQUIRED_CALIBRATION_FRAMES", "60")
        )
        self.baseline_iris = None
        self.is_calibrated = False
        self.focus_threshold = float(os.environ.get("FOCUS_THRESHOLD", "0.05"))

        # Require this many consecutive frames exceeding the focus threshold
        # before declaring the user distracted. At ~30 FPS, 30 frames ≈ 1s
        # of continuous distraction before triggering.
        self._distracted_counter = 0
        self._distracted_persistence = int(
            os.environ.get("DISTRACTED_PERSISTENCE", "30")
        )

        self.haar_cascade = None
        try:
            cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            if os.path.exists(cascade_path):
                self.haar_cascade = cv2.CascadeClassifier(cascade_path)
        except Exception:
            self.haar_cascade = None

        self._last_detection_result = None
        self.last_face_bbox = None
        self._debug_save_frames = os.environ.get("SAVE_DEBUG_FRAMES", "0") in (
            "1",
            "true",
            "True",
        )
        self._last_debug_save_time = 0.0
        self._debug_save_interval = float(os.environ.get("DEBUG_SAVE_INTERVAL", "5.0"))

    def get_iris_center(self, face_landmarks: list) -> np.ndarray:
        """face_landmarks: flat List[NormalizedLandmark] from the Tasks API."""
        left_pts = np.array(
            [[face_landmarks[i].x, face_landmarks[i].y] for i in _LEFT_IRIS_INDICES]
        )
        right_pts = np.array(
            [[face_landmarks[i].x, face_landmarks[i].y] for i in _RIGHT_IRIS_INDICES]
        )
        return (left_pts.mean(axis=0) + right_pts.mean(axis=0)) / 2.0

    def _maybe_save_debug_frame(self, frame: np.ndarray, label: str) -> None:
        now = time.time()
        if now - self._last_debug_save_time >= self._debug_save_interval:
            try:
                os.makedirs("debug_frames", exist_ok=True)
                fname = f"debug_frames/{label}_{int(now)}.jpg"
                cv2.imwrite(fname, frame)
                print(f"Saved debug frame: {fname}")
                self._last_debug_save_time = now
            except Exception:
                pass

    def process_frame(self, frame: np.ndarray):
        self._last_detection_result = None
        self.last_face_bbox = None

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = None

        if self._landmarker is not None:
            try:
                # If the Tasks API is available, create an mp.Image and pass
                # it to the landmarker. In headless test environments the
                # module-level `_TASKS_AVAILABLE` may be False but tests may
                # still inject a mock `self._landmarker`; in that case avoid
                # constructing an mp.Image (which can raise) and call the
                # mock directly with the raw frame instead.
                if _TASKS_AVAILABLE:
                    mp_image = mp.Image(
                        image_format=mp.ImageFormat.SRGB,
                        data=np.ascontiguousarray(frame_rgb),
                    )
                    result = self._landmarker.detect(mp_image)
                else:
                    # pass the raw RGB frame to the mock landmarker (tests
                    # set a MagicMock which doesn't care about the argument)
                    result = self._landmarker.detect(frame_rgb)
                self._last_detection_result = result
            except Exception:
                result = None

        if result is None or not result.face_landmarks:
            # Haar cascade fallback for a coarse face bbox
            if self.haar_cascade is not None:
                try:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    faces = self.haar_cascade.detectMultiScale(
                        gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60)
                    )
                    if len(faces) > 0:
                        x, y, w, h = faces[0]
                        self.last_face_bbox = (int(x), int(y), int(w), int(h))
                        if self._debug_save_frames:
                            self._maybe_save_debug_frame(frame, "no_landmarks")
                        return None, "Face Detected (no landmarks)"
                except Exception:
                    pass

            # Reset transient distraction counter when face/landmarks are lost
            self._distracted_counter = 0
            if self._debug_save_frames:
                self._maybe_save_debug_frame(frame, "no_face")
            return None, "No Face Detected"

        face_landmarks = result.face_landmarks[0]
        current_iris_pos = self.get_iris_center(face_landmarks)

        if not self.is_calibrated:
            if self.baseline_iris is None:
                self.baseline_iris = current_iris_pos
            else:
                self.baseline_iris = (
                    self.baseline_iris * self.calibration_frames + current_iris_pos
                ) / (self.calibration_frames + 1)

            self.calibration_frames += 1
            if self.calibration_frames >= self.required_calibration_frames:
                self.is_calibrated = True

            # Reset transient distraction counter during calibration
            self._distracted_counter = 0
            progress = int(
                (self.calibration_frames / self.required_calibration_frames) * 100
            )
            return current_iris_pos, f"Calibrating: {progress}% (Look at Center)"

        deviation = np.linalg.norm(current_iris_pos - self.baseline_iris)

        # Bump or reset the distracted frame counter depending on deviation.
        if deviation > self.focus_threshold:
            self._distracted_counter += 1
            status = (
                "Distracted!"
                if self._distracted_counter >= self._distracted_persistence
                else "Looking away..."
            )
        else:
            self._distracted_counter = 0
            status = "Focused"
        return current_iris_pos, status


def get_camera(index: Optional[int] = None) -> cv2.VideoCapture:
    if index is None:
        index = int(os.environ.get("CAMERA_INDEX", "0"))
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open camera at index {index}")
    return cap


def process_and_draw(tracker: GazeTracker, frame: Any) -> tuple[Any, Any, str]:
    iris_pos = None
    status = ""

    if isinstance(frame, np.ndarray):
        frame = cv2.flip(frame, 1)
        iris_pos, status = tracker.process_frame(frame)

        det_result = getattr(tracker, "_last_detection_result", None)
        if det_result and det_result.face_landmarks:
            lms = det_result.face_landmarks[0]
            h, w = frame.shape[:2]
            for idx in _LEFT_IRIS_INDICES + _RIGHT_IRIS_INDICES:
                lm = lms[idx]
                cv2.circle(
                    frame,
                    (int(lm.x * w), int(lm.y * h)),
                    2,
                    (0, 255, 200),
                    -1,
                )
        else:
            bbox = getattr(tracker, "last_face_bbox", None)
            if bbox is not None:
                x, y, w, h = bbox
                cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 0, 0), 2)

        color = (0, 255, 0) if "Focused" in status else (0, 0, 255)
        if "Calibrating" in status:
            color = (0, 255, 255)

        cv2.putText(frame, status, (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)

        if tracker.is_calibrated and iris_pos is not None:
            cv2.circle(
                frame,
                (
                    int(iris_pos[0] * frame.shape[1]),
                    int(iris_pos[1] * frame.shape[0]),
                ),
                5,
                color,
                -1,
            )

    return frame, iris_pos, status


def run_feed(cap: cv2.VideoCapture, session=None) -> None:
    tracker = GazeTracker()

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame, iris_pos, status = process_and_draw(tracker, frame)
        cv2.imshow("Gaze Tracker Feed", frame)

        if session is not None and tracker.is_calibrated:
            if status == "Distracted!":
                session.gaze_lost()
            elif status == "Focused":
                session.gaze_returned()

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    if tracker.face_mesh is not None:
        try:
            tracker.face_mesh.close()
        except Exception:
            pass


def main() -> None:
    cap = get_camera()
    try:
        run_feed(cap)
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
