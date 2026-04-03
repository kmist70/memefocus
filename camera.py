import cv2


# new file
def get_camera(index: int = 0) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open camera at index {index}")
    return cap


def run_feed(cap: cv2.VideoCapture) -> None:
    while True:
        ret, frame = cap.read()
        if not ret:
            break

        cv2.imshow("Webcam Feed", frame)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            break


def main() -> None:
    cap = get_camera()
    try:
        run_feed(cap)
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
