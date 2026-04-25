import sys
import cv2
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer

from camera import get_camera, GazeTracker, process_and_draw
from overlay import OverlayWindow


def main() -> None:
    app = QApplication.instance() or QApplication(sys.argv)

    try:
        cap = get_camera()
    except RuntimeError as e:
        print(f"Failed to initialize camera: {e}")
        sys.exit(1)

    tracker = GazeTracker()
    overlay = OverlayWindow()

    def update_frame() -> None:
        ret, frame = cap.read()
        if not ret:
            return

        frame, _, status = process_and_draw(tracker, frame)

        # Overlay Control Logic
        if "Distracted" in status:
            if not overlay.isVisible():
                overlay.show_overlay()
        elif "Focused" in status:
            if overlay.isVisible():
                overlay.hide_overlay()

        cv2.imshow("MemeFocus Gaze Tracker", frame)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            app.quit()

    # Poll camera and update at ~30 FPS (every 33ms)
    timer = QTimer()
    timer.timeout.connect(update_frame)
    timer.start(33)

    exit_code = app.exec()

    # Cleanup
    if tracker.face_mesh is not None:
        try:
            tracker.face_mesh.close()
        except Exception:
            pass

    cap.release()
    cv2.destroyAllWindows()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
