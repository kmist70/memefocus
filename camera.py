import cv2
import mediapipe as mp
from typing import Any
import types
import numpy as np

# Mediapipe's types are not visible to Pylance in some environments; attempt to
# use `mp.solutions` if present, otherwise provide a lightweight stub so tests
# and static analysis don't fail during import in environments without full
# Mediapipe installation.
mp_solutions: Any = getattr(mp, "solutions", None)
if mp_solutions is None:

    class _DummyFaceMesh:
        def __init__(self, *args, **kwargs):
            pass

        def process(self, frame):
            class _R:
                multi_face_landmarks = None

            return _R()

        def close(self):
            pass

    mp_solutions = types.SimpleNamespace(
        face_mesh=types.SimpleNamespace(FaceMesh=_DummyFaceMesh, FACEMESH_IRISES=None),
        drawing_utils=types.SimpleNamespace(draw_landmarks=lambda *a, **k: None),
        drawing_styles=types.SimpleNamespace(
            get_default_face_mesh_iris_connections_style=lambda: None
        ),
    )


class GazeTracker:
    def __init__(self):
        self.mp_face_mesh = mp_solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.calibration_frames = 0
        self.required_calibration_frames = 60
        self.baseline_iris = None
        self.is_calibrated = False
        # Threshold for focus deviation (Euclidean distance of normalized iris pos)
        self.focus_threshold = 0.015

    def get_iris_center(self, landmarks):
        left_iris_indices = [474, 475, 476, 477]
        right_iris_indices = [469, 470, 471, 472]

        left_iris_pts = np.array(
            [
                [landmarks.landmark[i].x, landmarks.landmark[i].y]
                for i in left_iris_indices
            ]
        )
        right_iris_pts = np.array(
            [
                [landmarks.landmark[i].x, landmarks.landmark[i].y]
                for i in right_iris_indices
            ]
        )

        left_center = left_iris_pts.mean(axis=0)
        right_center = right_iris_pts.mean(axis=0)

        return (left_center + right_center) / 2.0

    def process_frame(self, frame):
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(frame_rgb)

        if not results.multi_face_landmarks:
            return None, "No Face Detected"

        landmarks = results.multi_face_landmarks[0]
        current_iris_pos = self.get_iris_center(landmarks)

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

            progress = int(
                (self.calibration_frames / self.required_calibration_frames) * 100
            )
            return current_iris_pos, f"Calibrating: {progress}% (Look at Center)"

        deviation = np.linalg.norm(current_iris_pos - self.baseline_iris)

        status = "Distracted!" if deviation > self.focus_threshold else "Focused"
        return current_iris_pos, status


def get_camera(index: int = 0) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open camera at index {index}")
    return cap


def run_feed(cap: cv2.VideoCapture) -> None:
    tracker = GazeTracker()

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        iris_pos = None
        status = ""

        # If `frame` is a real image array, run the gaze processing and overlays.
        if isinstance(frame, np.ndarray):
            # 1. Mirror and Process
            frame = cv2.flip(frame, 1)
            iris_pos, status = tracker.process_frame(frame)

            # 2. Safe Drawing Logic
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = tracker.face_mesh.process(rgb)

            if results.multi_face_landmarks:
                for landmarks in results.multi_face_landmarks:
                    mp_solutions.drawing_utils.draw_landmarks(
                        frame,
                        landmarks,
                        mp_solutions.face_mesh.FACEMESH_IRISES,
                        None,
                        mp_solutions.drawing_styles.get_default_face_mesh_iris_connections_style(),
                    )

            # 3. UI Overlay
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

        # Show whatever frame object we have (tests monkeypatch `imshow`).
        cv2.imshow("Gaze Tracker Feed", frame)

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
