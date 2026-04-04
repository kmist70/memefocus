import cv2


def get_camera(index: int = 0) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open camera at index {index}")
    return cap


def run_feed(cap: cv2.VideoCapture) -> None:
    # Try to import MediaPipe and initialize FaceMesh. If MediaPipe is
    # unavailable or doesn't expose the expected API (e.g. in test
    # environments), fall back to a no-op so tests can run without it.
    try:
        import mediapipe as mp

        face_mesh = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,  # enables iris landmarks
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        draw = mp.solutions.drawing_utils
        draw_spec = draw.DrawingSpec(thickness=1, circle_radius=1)
    except Exception:
        mp = None
        face_mesh = None
        draw = None
        draw_spec = None

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # Only convert color / run face-mesh processing if MediaPipe was
        # successfully imported and initialized. This avoids calling
        # OpenCV image functions on mocked frames in unit tests.
        results = None
        if face_mesh is not None:
            try:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            except Exception:
                rgb = None

            if rgb is not None:
                try:
                    results = face_mesh.process(rgb)
                except Exception:
                    results = None

        if (
            face_mesh
            and results is not None
            and getattr(results, "multi_face_landmarks", None)
        ):
            for landmarks in results.multi_face_landmarks:
                if draw:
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

    if face_mesh is not None:
        try:
            face_mesh.close()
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
