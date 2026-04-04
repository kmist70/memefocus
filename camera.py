import cv2
import mediapipe as mp


def get_camera(index: int = 0) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open camera at index {index}")
    return cap


def run_feed(cap: cv2.VideoCapture) -> None:
    face_mesh = mp.solutions.face_mesh.FaceMesh(
        max_num_faces=1,
        refine_landmarks=True,  # enables iris landmarks
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    draw = mp.solutions.drawing_utils
    draw_spec = draw.DrawingSpec(thickness=1, circle_radius=1)

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = face_mesh.process(rgb)

        if results.multi_face_landmarks:
            for landmarks in results.multi_face_landmarks:
                draw.draw_landmarks(
                    frame,
                    landmarks,
                    mp.solutions.face_mesh.FACEMESH_IRISES,
                    landmark_drawing_spec=None,
                    connection_drawing_spec=draw_spec,
                )

        cv2.imshow("MemeFocus - Gaze Feed", frame)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    face_mesh.close()


def main() -> None:
    cap = get_camera()
    try:
        run_feed(cap)
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
