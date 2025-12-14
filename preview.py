import cv2

DEV = "/dev/video0"
W, H, FPS = 640, 480, 4

cap = cv2.VideoCapture(DEV, cv2.CAP_V4L2)
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
cap.set(cv2.CAP_PROP_FRAME_WIDTH, W)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, H)
cap.set(cv2.CAP_PROP_FPS, FPS)

print("opened:", cap.isOpened(), "dev:", DEV)

while True:
    ok, frame = cap.read()
    if not ok:
        print("no frame")
        break
    cv2.imshow("preview (ESC quits)", frame)
    if (cv2.waitKey(1) & 0xFF) == 27:
        break

cap.release()
cv2.destroyAllWindows()
