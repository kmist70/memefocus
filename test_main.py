import sys
import cv2
import numpy as np
from PyQt6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import QTimer, Qt, QRect
from PyQt6.QtGui import QImage, QPixmap, QColor, QFont
from PyQt6.QtCore import pyqtSignal

from camera import get_camera, GazeTracker, process_and_draw


class CameraTestWindow(QWidget):
    """Test window to visualize camera calibration and gaze tracking."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("MemeFocus — Calibration Test")
        self.setGeometry(100, 100, 1200, 800)

        self.tracker = GazeTracker()
        try:
            self.cap = get_camera()
        except RuntimeError as e:
            print(f"Failed to initialize camera: {e}")
            sys.exit(1)

        layout = QVBoxLayout(self)
        self.video_label = QLabel()
        self.video_label.setMinimumSize(800, 600)
        self.video_label.setStyleSheet(
            "background-color: black; border: 2px solid white;"
        )
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.video_label)

        self.info_label = QLabel()
        self.info_label.setStyleSheet(
            "color: white; background-color: #222; font-family: monospace;"
        )
        font = QFont("Courier")
        font.setPointSize(10)
        self.info_label.setFont(font)
        layout.addWidget(self.info_label)

        self.setLayout(layout)
        self.setStyleSheet("background-color: #111;")

        # Update timer
        self.timer = QTimer()
        self.timer.timeout.connect(self._update_frame)
        self.timer.start(33)  # ~30 FPS

    def _update_frame(self):
        ret, frame = self.cap.read()
        if not ret:
            return

        # Process frame through tracker
        frame, iris_pos, status = process_and_draw(self.tracker, frame)

        # Draw debug info on frame
        h, w = frame.shape[:2]
        debug_info = [
            f"Status: {status}",
            f"Calibrated: {self.tracker.is_calibrated}",
            f"Calibration Progress: {self.tracker.calibration_frames}/{self.tracker.required_calibration_frames}",
        ]

        if self.tracker.is_calibrated and self.tracker.baseline_iris is not None:
            debug_info.append(
                f"Baseline Iris: ({self.tracker.baseline_iris[0]:.3f}, {self.tracker.baseline_iris[1]:.3f})"
            )
            if iris_pos is not None:
                debug_info.append(
                    f"Current Iris: ({iris_pos[0]:.3f}, {iris_pos[1]:.3f})"
                )
                deviation = np.linalg.norm(iris_pos - self.tracker.baseline_iris)
                debug_info.append(f"Deviation: {deviation:.4f}")
                debug_info.append(
                    f"Focus Threshold: {self.tracker.focus_threshold:.4f}"
                )
                debug_info.append(
                    f"Distracted Counter: {self.tracker._distracted_counter}/{self.tracker._distracted_persistence}"
                )

        # Draw debug text on frame
        y_offset = 30
        for i, text in enumerate(debug_info):
            color = (
                (0, 255, 0)
                if "Calibrated: True" in text or "Focused" in status
                else (0, 0, 255)
            )
            cv2.putText(
                frame,
                text,
                (10, y_offset + i * 25),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                color,
                1,
            )

        # Convert frame to QPixmap for display
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h_frame, w_frame = rgb_frame.shape[:2]
        bytes_per_line = 3 * w_frame
        qt_image = QImage(
            rgb_frame.data,
            w_frame,
            h_frame,
            bytes_per_line,
            QImage.Format.Format_RGB888,
        )
        pixmap = QPixmap.fromImage(qt_image)
        scaled_pixmap = pixmap.scaled(
            800,
            600,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.video_label.setPixmap(scaled_pixmap)

        # Update info label
        info_text = "\n".join(debug_info)
        self.info_label.setText(info_text)

    def closeEvent(self, event):
        self.timer.stop()
        if self.tracker.face_mesh is not None:
            try:
                self.tracker.face_mesh.close()
            except Exception:
                pass
        self.cap.release()
        event.accept()


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    window = CameraTestWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
