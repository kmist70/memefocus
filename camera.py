import cv2
import mediapipe as mp
import numpy as np


class GazeTracker:
    def __init__(self):
        self.mp_face_mesh = mp.solutions.face_mesh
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

        frame = cv2.flip(frame, 1)  # Mirror frame
        iris_pos, status = tracker.process_frame(frame)

        # UI Overlay for Focus Tracking
        color = (0, 255, 0) if "Focused" in status else (0, 0, 255)
        if "Calibrating" in status:
            color = (0, 255, 255)

        cv2.putText(frame, status, (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
        if tracker.is_calibrated and iris_pos is not None:
            # Draw a visual indicator for current gaze
            cv2.circle(
                frame,
                (int(iris_pos[0] * frame.shape[1]), int(iris_pos[1] * frame.shape[0])),
                5,
                color,
                -1,
            )

        cv2.imshow("Webcam Feed", frame)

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
