import os
import queue
import random
import sys
import cv2
from PyQt6.QtWidgets import QApplication, QDialog
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QColor
import signal

from camera import get_camera, GazeTracker, process_and_draw
from control_panel import ControlPanel
from media.controller import MediaController
from overlay import OverlayWindow
from session import SessionManager
from settings import SettingsWindow


def main() -> None:
    app = QApplication.instance() or QApplication(sys.argv)

    try:
        cap = get_camera()
    except RuntimeError as e:
        print(f"Failed to initialize camera: {e}")
        sys.exit(1)

    settings_win = SettingsWindow()
    if settings_win.exec() != QDialog.DialogCode.Accepted:
        sys.exit(0)
    library = settings_win.get_library()

    tracker = GazeTracker()
    overlay = OverlayWindow()
    control_panel = ControlPanel()
    media_controller = MediaController()

    _event_queue: queue.Queue = queue.Queue()

    session = SessionManager(
        grace_period=float(os.environ.get("GRACE_PERIOD", "3.0")),
        on_warning=lambda: _event_queue.put("warning"),
        on_punishment=lambda: _event_queue.put("punishment"),
        on_clear=lambda: _event_queue.put("clear"),
    )

    def _on_session_paused(is_paused: bool) -> None:
        """Handle session pause/resume."""
        if is_paused:
            session.stop()
            overlay.hide_overlay()
            overlay.hide_warning()
            try:
                media_controller.stop()
            except Exception:
                pass
            distraction_state["active"] = False

    def _on_session_ended() -> None:
        """Handle end session request."""
        app.quit()

    control_panel.session_paused.connect(_on_session_paused)
    control_panel.session_ended.connect(_on_session_ended)
    control_panel.show()

    # If the overlay is hidden manually (e.g. user clicks to close), ensure
    # internal distraction state and any media playback are reset so a
    # subsequent distraction will re-open the overlay and restart media.
    def _on_overlay_hidden() -> None:
        session.stop()
        if distraction_state.get("active"):
            try:
                media_controller.stop()
            except Exception:
                pass
            distraction_state["active"] = False

    try:
        overlay.overlay_hidden.connect(_on_overlay_hidden)
    except Exception:
        # If the overlay doesn't expose a Qt signal in some test environments,
        # ignore and continue (tests will still exercise show/hide behavior).
        pass

    # Holder for last printed status so we only log on changes
    last_status_holder = {"value": None}
    # Track distraction state so play/stop fire on transitions, not every frame
    distraction_state = {"active": False}

    # Whether to show OpenCV windows (default: off). Set `SHOW_OPENCV_WINDOW=1` to enable.
    SHOW_OPENCV_WINDOW = os.environ.get("SHOW_OPENCV_WINDOW", "0") in (
        "1",
        "true",
        "True",
    )

    # Allow Ctrl+C in the terminal to quit the app cleanly
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    signal.signal(signal.SIGTERM, lambda *_: app.quit())

    def update_frame() -> None:
        try:
            ret, frame = cap.read()
            if not ret:
                return

            frame, _, status = process_and_draw(tracker, frame)

            # Print status changes for debugging when running headless
            if status != last_status_holder["value"]:
                print(
                    f"[MemeFocus] Status: {status} | Calibrated: {tracker.is_calibrated}"
                )
                last_status_holder["value"] = status

            # Drain session events posted from the timer thread
            try:
                while not _event_queue.empty():
                    event = _event_queue.get_nowait()
                    if event == "warning":
                        if not session.is_punished():
                            overlay.show_warning(session.grace_period)
                    elif event == "punishment":
                        overlay.hide_warning()
                        distraction_state["active"] = True
                        overlay.set_message(
                            "\u26a0 FOCUS BROKEN", QColor(255, 50, 50, 255)
                        )
                        overlay.show_overlay()
                        if library.files:
                            try:
                                if library.chaos_mode:
                                    media_controller.chaos(
                                        library.files, count=library.chaos_count
                                    )
                                else:
                                    media_controller.play(
                                        random.choice(library.files), loop=True
                                    )
                            except Exception:
                                pass
                    elif event == "clear":
                        overlay.hide_warning()
                        distraction_state["active"] = False
                        try:
                            media_controller.stop()
                        except Exception:
                            pass
                        overlay.clear_message()
                        overlay.hide_overlay()
            except Exception:
                pass

            # Overlay + Media Control Logic
            try:
                if control_panel.is_paused():
                    # When paused, skip all gaze tracking logic
                    pass
                else:
                    # Calibration phase: show progress message in overlay
                    if "Calibrating" in status:
                        overlay.set_message(status, QColor(255, 215, 0, 255))
                        if not overlay.isVisible():
                            overlay.show_overlay()
                        try:
                            media_controller.stop()
                        except Exception:
                            pass

                    # Face detected but no landmarks: prompt user to center face
                    elif (
                        "Face Detected (no landmarks)" in status
                        or "No Face Detected" in status
                    ):
                        if not tracker.is_calibrated:
                            prompt = "Position face & look at camera"
                            overlay.set_message(prompt, QColor(200, 200, 255, 255))
                            if not overlay.isVisible():
                                overlay.show_overlay()
                            try:
                                media_controller.stop()
                            except Exception:
                                pass
                        elif not session.is_punished():
                            session.gaze_lost()

                    # After calibration: delegate to SessionManager for grace period
                    elif "Distracted" in status:
                        if tracker.is_calibrated and not session.is_punished():
                            session.gaze_lost()

                    elif "Focused" in status:
                        session.gaze_returned()

            except Exception:
                # defensive: don't allow overlay/media errors to crash the app
                pass

            if SHOW_OPENCV_WINDOW:
                cv2.imshow("MemeFocus Gaze Tracker", frame)

            # Always call waitKey (safe) so tests that monkeypatch it can signal quit.
            try:
                k = cv2.waitKey(1)
                if isinstance(k, int) and (k & 0xFF) == ord("q"):
                    app.quit()
            except Exception:
                # Some environments may not support waitKey; ignore failures.
                pass
        except Exception as exc:
            # Log error and continue; avoid crashing the whole app on single-frame errors
            print("Error in update_frame:", exc)

    # Poll camera and update at ~30 FPS (every 33ms)
    timer = QTimer()
    timer.timeout.connect(update_frame)
    timer.start(33)

    exit_code = app.exec()

    # Cleanup
    control_panel.close()
    session.stop()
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
