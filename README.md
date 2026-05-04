# MemeFocus

**MemeFocus** is a productivity tool for students that gamifies focus by using real-time gaze tracking to detect when a user looks away from their screen. Unlike traditional site-blockers, MemeFocus uses "positive disruption,” instantly playing user-selected "brainrot" clips, TikTok-style satisfying videos, or high-intensity memes as a humorous punishment. This breaks the procrastination loop and conditions the user to return to their work.

## Team & Roles
- **Krishna**: Gaze Detection & CV Pipeline
- **Aakash**: Frontend (PyQt6) & Media Integration
- **Jason**: Session Logic, Timers, & Integration
- **Toby**: Data Visualization, Testing Infrastructure, & Whitelisting

## Features

### MVP Features
- **Four-Corner Calibration**: Establishes a baseline for focused vs. distracted gaze vectors.
- **Custom Media Library**: Users can upload local video files or link to media sources.
- **Adjustable Sensitivity & Thresholds**: Configurable "Grace Period" before the system triggers a punishment.
- **Session Control**: Start, stop, and manually pause sessions.
- **Testing Mode**: Verifies media playback and overlay positioning without needing a real distraction.

### Stretch Features
- **Chaos Mode**: Layers multiple audio/video clips simultaneously for high-intensity feedback.
- **Productivity Dashboard**: Visual summary of total focus time, distraction counts, and trends.
- **Goal Setting**: Work/break duration goals.

## Tech Stack & Architecture
- **Gaze Detection Engine**: Python, OpenCV, MediaPipe (Face Mesh/Iris tracking).
- **Overlay & Media Controller**: PyQt6 (WindowStaysOnTopHint), VLC-Python bindings.
- **Session Manager & Data Storage**: Python Threading, SQLite / JSON.

## Local Environment Setup
1. Ensure Python 3.9 (e.g., 3.9.6) is installed (Note: Python 3.12+ is currently unsupported by MediaPipe).
2. Clone the repository:
   ```bash
   git clone https://github.com/SP26-UIUC-CS222/Team-26.100.git
   cd Team-26.100
   ```
3. Create a virtual environment and install dependencies:
   ```bash
   python3.9 -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   pip install -r requirements.txt
   ```

## Continuous Integration & Testing
- **Testing**: `pytest` for unit/integration logic; `pytest-cov` for coverage (Target: 80%+).
- **Linting & Formatting**: PEP 8 enforced via `ruff` and `black`.
- **Workflow**: Feature-branch workflow. CI must pass and code must be peer-reviewed before merging into `main`.

## Disclaimer
Please note that the correct camera index may vary across different devices depending on your setup (e.g., built-in vs. external webcams). Additionally, the optimal distance from the camera for accurate gaze detection can vary based on your hardware and environment.

## Privacy
All processing is local-only. No webcam feed is ever uploaded to the cloud.
