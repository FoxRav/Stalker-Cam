# kyttaaja-cam / camcount.py
import argparse
import time
import os
import subprocess
from pathlib import Path
from collections import defaultdict

import cv2
from ultralytics import YOLO


class CentroidTracker:
    def __init__(self, max_age=30, max_dist=60):
        self.next_id = 1
        self.tracks = {}  # id -> dict(cx, cy, age, bbox)
        self.max_age = max_age
        self.max_dist = max_dist

    def _age_and_prune(self):
        for tid in list(self.tracks.keys()):
            t = self.tracks[tid]
            t["age"] += 1
            if t["age"] > self.max_age:
                del self.tracks[tid]

    def update(self, detections):
        """
        detections: list[dict] {"cx": int, "cy": int, "bbox": (x1,y1,x2,y2)}
        return:
          new_track_ids: list[int]
          new_count: int
          assignments: list[tuple[int, dict]]  # (track_id, det)
        """
        self._age_and_prune()

        assigned = set()
        new_track_ids = []
        assignments = []

        for det in detections:
            cx, cy = det["cx"], det["cy"]

            best_id = None
            best_d = None

            for tid, t in self.tracks.items():
                if tid in assigned:
                    continue
                d = (t["cx"] - cx) ** 2 + (t["cy"] - cy) ** 2
                if best_d is None or d < best_d:
                    best_d = d
                    best_id = tid

            if best_id is not None and best_d <= (self.max_dist ** 2):
                self.tracks[best_id] = {"cx": cx, "cy": cy, "age": 0, "bbox": det["bbox"]}
                assigned.add(best_id)
                assignments.append((best_id, det))
            else:
                tid = self.next_id
                self.next_id += 1
                self.tracks[tid] = {"cx": cx, "cy": cy, "age": 0, "bbox": det["bbox"]}
                assigned.add(tid)
                new_track_ids.append(tid)
                assignments.append((tid, det))

        return new_track_ids, len(new_track_ids), assignments


def save_object_snapshot(frame, cls_name: str, track_id: int, bbox, frame_idx: int, obj_root: Path):
    obj_dir = obj_root / cls_name / f"id_{track_id:06d}"
    obj_dir.mkdir(parents=True, exist_ok=True)

    x1, y1, x2, y2 = map(int, bbox)
    h, w = frame.shape[:2]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    if x2 <= x1 or y2 <= y1:
        return False

    crop = frame[y1:y2, x1:x2]
    ts = int(time.time())

    cv2.imwrite(str(obj_dir / f"{ts}_frame{frame_idx:06d}_crop.jpg"), crop)
    cv2.imwrite(str(obj_dir / f"{ts}_frame{frame_idx:06d}_full.jpg"), frame)
    (obj_dir / f"{ts}_frame{frame_idx:06d}_bbox.txt").write_text(
        f"{x1},{y1},{x2},{y2}\n", encoding="utf-8"
    )
    return True


def run_cmd(cmd: list[str]) -> bool:
    try:
        subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


def get_idle_ms() -> int | None:
    if not os.environ.get("DISPLAY"):
        return None
    try:
        p = subprocess.run(["xprintidle"], check=False, capture_output=True, text=True)
        if p.returncode != 0:
            return None
        s = p.stdout.strip()
        return int(s) if s.isdigit() else None
    except Exception:
        return None


def blank_screen_dpms():
    run_cmd(["xset", "dpms", "force", "off"])


def apply_zoom_pan(frame, zoom: float, pan_x: float, pan_y: float):
    if zoom <= 1.0001:
        return frame

    h, w = frame.shape[:2]
    crop_w = int(w / zoom)
    crop_h = int(h / zoom)

    cx = w // 2 + int(pan_x * (w // 2 - crop_w // 2))
    cy = h // 2 + int(pan_y * (h // 2 - crop_h // 2))

    x1 = max(0, min(w - crop_w, cx - crop_w // 2))
    y1 = max(0, min(h - crop_h, cy - crop_h // 2))
    x2 = x1 + crop_w
    y2 = y1 + crop_h

    crop = frame[y1:y2, x1:x2]
    return cv2.resize(crop, (w, h), interpolation=cv2.INTER_LINEAR)


def preview_aim(cap, width, height, fps, preview_secs: int):
    zoom = 1.0
    pan_x = 0.0
    pan_y = 0.0

    t_start = time.time()

    win = "kyttaaja-cam preview (+=zoom, arrows/WASD=pan, r=reset, q=continue)"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)

    while True:
        ok, frame = cap.read()
        if not ok or frame is None:
            time.sleep(0.05)
            continue

        frame2 = apply_zoom_pan(frame, zoom, pan_x, pan_y)

        cv2.putText(frame2, f"zoom={zoom:.2f} pan=({pan_x:.2f},{pan_y:.2f})",
                    (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)

        elapsed = int(time.time() - t_start)
        if preview_secs > 0:
            cv2.putText(frame2, f"preview remaining: {max(0, preview_secs - elapsed)}s",
                        (10, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)

        cv2.imshow(win, frame2)

        key = cv2.waitKey(1) & 0xFF

        if key == ord("q"):
            break
        if preview_secs > 0 and (time.time() - t_start) >= preview_secs:
            break

        if key in (ord("+"), ord("=")):
            zoom = min(4.0, zoom * 1.15)
        elif key == ord("-"):
            zoom = max(1.0, zoom / 1.15)

        step = 0.06
        if key in (81, ord("a")):
            pan_x = max(-1.0, pan_x - step)
        elif key in (83, ord("d")):
            pan_x = min(1.0, pan_x + step)
        elif key in (82, ord("w")):
            pan_y = max(-1.0, pan_y - step)
        elif key in (84, ord("s")):
            pan_y = min(1.0, pan_y + step)

        if key == ord("r"):
            zoom = 1.0
            pan_x = 0.0
            pan_y = 0.0

    cv2.destroyWindow(win)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="/dev/video0")
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--height", type=int, default=480)

    # Huom: tämä fps on nyt OMA ohjelmallinen rajoitin (ei vain cap.set-toive)
    ap.add_argument("--fps", type=float, default=4.0)

    ap.add_argument("--model", default="yolov8n.pt")
    ap.add_argument("--conf", type=float, default=0.35)
    ap.add_argument("--infer_every", type=int, default=2)
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--outdir", default="./runs")
    ap.add_argument("--minutes", type=int, default=0)

    ap.add_argument("--save_every_sec", type=int, default=120)
    ap.add_argument("--max_save_per_id", type=int, default=50)
    ap.add_argument("--ttl_sec", type=int, default=1800)

    ap.add_argument("--preview_secs", type=int, default=0)
    ap.add_argument("--blank_after_sec", type=int, default=0)

    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    log_path = os.path.join(args.outdir, "counts.csv")

    obj_root = Path(args.outdir) / "objects"
    obj_root.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(args.device, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    # Tämä ei ole luotettava rajoitin, mutta ei haittaa:
    cap.set(cv2.CAP_PROP_FPS, float(args.fps))

    if not cap.isOpened():
        print("ERROR: camera not opened:", args.device)
        return

    if args.preview_secs and args.preview_secs > 0:
        preview_aim(cap, args.width, args.height, args.fps, args.preview_secs)

    model = YOLO(args.model)

    wanted = {"person", "car", "dog", "cat"}
    trackers = {k: CentroidTracker(max_age=25, max_dist=70) for k in wanted}

    last_saved_ts = {}
    save_count = {}

    if not os.path.exists(log_path):
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("ts,person_new,car_new,dog_new,cat_new,person_frame,car_frame,dog_frame,cat_frame\n")

    frame_idx = 0
    t0 = time.time()
    last_print = 0
    last_cleanup = time.time()
    last_blank_cmd = 0

    # >>> OMA FPS-RAJOITUS TÄSSÄ <<<
    target_fps = float(args.fps)
    frame_period = 1.0 / max(0.1, target_fps)  # minimi 0.1 fps
    next_frame_t = time.time()

    try:
        while True:
            # --- FPS throttle: älä lue framea useammin kuin haluttu fps ---
            now_t = time.time()
            if now_t < next_frame_t:
                time.sleep(min(0.05, next_frame_t - now_t))
                continue

            ok, frame = cap.read()
            if not ok or frame is None:
                print("WARN: no frame")
                time.sleep(0.2)
                next_frame_t = time.time() + frame_period
                continue

            # päivitä seuraava aikaleima heti kun frame on hyväksytty
            next_frame_t = now_t + frame_period

            frame_idx += 1

            if args.blank_after_sec and args.blank_after_sec > 0:
                idle_ms = get_idle_ms()
                if idle_ms is not None and idle_ms >= args.blank_after_sec * 1000:
                    if time.time() - last_blank_cmd > 10:
                        blank_screen_dpms()
                        last_blank_cmd = time.time()

            new_counts = defaultdict(int)
            frame_counts = defaultdict(int)

            if frame_idx % args.infer_every == 0:
                results = model.predict(frame, conf=args.conf, verbose=False)
                r = results[0]

                dets_by_cls = defaultdict(list)

                if r.boxes is not None and len(r.boxes) > 0:
                    for b in r.boxes:
                        cls_id = int(b.cls.item())
                        name = model.names.get(cls_id, str(cls_id))
                        if name not in wanted:
                            continue

                        x1, y1, x2, y2 = b.xyxy[0].tolist()
                        cx = int((x1 + x2) / 2)
                        cy = int((y1 + y2) / 2)

                        dets_by_cls[name].append({"cx": cx, "cy": cy, "bbox": (x1, y1, x2, y2)})
                        frame_counts[name] += 1

                now = int(time.time())

                for name in wanted:
                    new_ids, new_counts[name], assignments = trackers[name].update(dets_by_cls.get(name, []))
                    new_set = set(new_ids)

                    for (tid, det) in assignments:
                        key = (name, tid)

                        if save_count.get(key, 0) >= args.max_save_per_id:
                            continue

                        prev = last_saved_ts.get(key)

                        should_save = False
                        if tid in new_set:
                            should_save = True
                        else:
                            if prev is None or (now - prev >= args.save_every_sec):
                                should_save = True

                        if should_save:
                            if save_object_snapshot(frame, name, tid, det["bbox"], frame_idx, obj_root):
                                last_saved_ts[key] = now
                                save_count[key] = save_count.get(key, 0) + 1

                ts = int(time.time())
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(
                        f"{ts},"
                        f"{new_counts['person']},{new_counts['car']},{new_counts['dog']},{new_counts['cat']},"
                        f"{frame_counts['person']},{frame_counts['car']},{frame_counts['dog']},{frame_counts['cat']}\n"
                    )

            if not args.headless:
                cv2.putText(
                    frame,
                    f"fps(target)={args.fps} infer_every={args.infer_every} save_every={args.save_every_sec}s blank_after={args.blank_after_sec}s",
                    (10, 20),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1,
                )
                cv2.imshow("camcount", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

            if args.minutes > 0 and (time.time() - t0) >= args.minutes * 60:
                break

            if time.time() - last_cleanup >= 30:
                cutoff = int(time.time()) - args.ttl_sec
                for k in list(last_saved_ts.keys()):
                    if last_saved_ts[k] < cutoff:
                        last_saved_ts.pop(k, None)
                        save_count.pop(k, None)
                last_cleanup = time.time()

            if time.time() - last_print > 5:
                last_print = time.time()
                print(f"ok: frames={frame_idx} log={log_path} objects={obj_root}")

    except KeyboardInterrupt:
        print("Stopping...")

    finally:
        cap.release()
        cv2.destroyAllWindows()
        print("DONE. log:", log_path)
        print("DONE. objects:", obj_root)


if __name__ == "__main__":
    main()

