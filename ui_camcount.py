# -*- coding: utf-8 -*-
"""
kyttaaja-cam UI (Tkinter)
- Kamera-/resoluutio-valinta (v4l2-ctl tai /dev/video*)
- Start/Stop (käynnistää camcount.py subprocessina)
- Pimennä näyttö (xset dpms force off)
- Perusasetukset + Detection + Storage/Logs välilehdet

Käyttö:
  python3 ui_camcount.py

Oletus: ui_camcount.py ja camcount.py samassa hakemistossa.
"""

import os
import re
import sys
import shlex
import queue
import threading
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tkinter import Tk, StringVar, BooleanVar, IntVar, DoubleVar, filedialog, messagebox
from tkinter import ttk


def which(cmd: str) -> bool:
    from shutil import which as _which
    return _which(cmd) is not None


def run_cmd(args, timeout=4):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except Exception as e:
        return 1, "", str(e)


def list_video_devices():
    """
    Returns list of tuples: (label, device_path)
    Tries v4l2-ctl --list-devices; fallback to /dev/video*.
    """
    devices = []

    if which("v4l2-ctl"):
        rc, out, err = run_cmd(["v4l2-ctl", "--list-devices"], timeout=5)
        if rc == 0 and out.strip():
            # Typical format:
            # Logitech BRIO (usb-0000:00:14.0-5):
            #     /dev/video0
            #     /dev/video1
            current_label = None
            for line in out.splitlines():
                if not line.strip():
                    continue
                if not line.startswith(" ") and line.endswith(":"):
                    current_label = line.rstrip(":").strip()
                else:
                    m = re.search(r"(/dev/video\d+)", line)
                    if m:
                        dev = m.group(1)
                        label = f"{current_label} -> {dev}" if current_label else dev
                        devices.append((label, dev))

    if not devices:
        for p in sorted(Path("/dev").glob("video*")):
            if re.fullmatch(r"video\d+", p.name):
                devices.append((str(p), str(p)))

    # De-dup
    seen = set()
    uniq = []
    for label, dev in devices:
        if dev in seen:
            continue
        seen.add(dev)
        uniq.append((label, dev))
    return uniq


def list_resolutions_for_device(dev: str):
    """
    Returns list like ["640x480", "1280x720", ...]
    Best effort parse of v4l2-ctl --list-formats-ext.
    """
    res = set()

    if which("v4l2-ctl"):
        rc, out, err = run_cmd(["v4l2-ctl", "-d", dev, "--list-formats-ext"], timeout=6)
        if rc == 0 and out:
            # Look for lines like: Size: Discrete 1280x720
            for line in out.splitlines():
                m = re.search(r"Size:\s+Discrete\s+(\d+)x(\d+)", line)
                if m:
                    w, h = m.group(1), m.group(2)
                    res.add(f"{w}x{h}")

    if not res:
        # Fallback common
        res = {"640x480", "800x600", "1280x720", "1920x1080"}

    # Sort by area
    def area(s):
        w, h = s.split("x")
        return int(w) * int(h)

    return sorted(res, key=area)


def blank_screen_dpms():
    # Works when DISPLAY is set and X11 tools exist
    if not os.environ.get("DISPLAY"):
        return False, "DISPLAY ei ole asetettu (ei X11-istuntoa)."
    if not which("xset"):
        return False, "xset ei löydy (asenna paketti: x11-xserver-utils)."
    rc, out, err = run_cmd(["xset", "dpms", "force", "off"], timeout=2)
    if rc != 0:
        return False, (err or out or "xset dpms epäonnistui").strip()
    return True, "DPMS off lähetetty."


@dataclass
class RunConfig:
    device: str
    width: int
    height: int
    fps: float
    model: str
    conf: float
    infer_every: int
    headless: bool
    outdir: str
    minutes: int
    save_every_sec: int
    max_save_per_id: int
    ttl_sec: int
    preview_secs: int
    blank_after_sec: int


class CamcountUI:
    def __init__(self, root: Tk):
        self.root = root
        self.root.title("Stalker-Cam")
        self.proc = None
        self.log_q = queue.Queue()
        self.reader_thread = None

        # Vars
        self.device_label = StringVar(value="")
        self.device_path = StringVar(value="/dev/video0")
        self.resolution = StringVar(value="640x480")
        self.fps = DoubleVar(value=4.0)
        self.outdir = StringVar(value=str(Path.cwd() / "runs"))
        self.model = StringVar(value="yolov8n.pt")
        self.conf = DoubleVar(value=0.35)
        self.infer_every = IntVar(value=2)
        self.headless = BooleanVar(value=False)
        self.preview_secs = IntVar(value=0)
        self.minutes = IntVar(value=0)

        self.save_every_sec = IntVar(value=120)
        self.max_save_per_id = IntVar(value=50)
        self.ttl_sec = IntVar(value=1800)
        self.blank_after_sec = IntVar(value=0)

        self.status = StringVar(value="Stopped")

        self._build()
        self._refresh_cameras(initial=True)
        self._tick_logs()

    def _build(self):
        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=8, pady=8)

        self.tab_basic = ttk.Frame(nb)
        self.tab_det = ttk.Frame(nb)
        self.tab_store = ttk.Frame(nb)

        nb.add(self.tab_basic, text="Basic")
        nb.add(self.tab_det, text="Detection")
        nb.add(self.tab_store, text="Storage / Logs")

        # Style (harmaa, selkeä kontrasti)
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TFrame", background="#2b2b2b")
        style.configure("TLabel", background="#2b2b2b", foreground="#e6e6e6")
        style.configure("TButton", padding=6)
        style.configure("TNotebook", background="#2b2b2b")
        style.configure("TNotebook.Tab", padding=(10, 6))

        # --- Basic tab ---
        f = self.tab_basic

        row = 0
        ttk.Label(f, text="Kamera:").grid(row=row, column=0, sticky="w", padx=6, pady=6)
        self.cmb_camera = ttk.Combobox(f, state="readonly", values=[])
        self.cmb_camera.grid(row=row, column=1, sticky="ew", padx=6, pady=6)
        self.cmb_camera.bind("<<ComboboxSelected>>", self._on_camera_selected)

        btn_refresh = ttk.Button(f, text="Päivitä listat", command=self._refresh_cameras)
        btn_refresh.grid(row=row, column=2, sticky="ew", padx=6, pady=6)

        row += 1
        ttk.Label(f, text="Resoluutio:").grid(row=row, column=0, sticky="w", padx=6, pady=6)
        self.cmb_res = ttk.Combobox(f, state="readonly", values=[], textvariable=self.resolution)
        self.cmb_res.grid(row=row, column=1, sticky="ew", padx=6, pady=6)

        ttk.Label(f, text="FPS:").grid(row=row, column=2, sticky="w", padx=6, pady=6)
        self.ent_fps = ttk.Entry(f, textvariable=self.fps, width=8)
        self.ent_fps.grid(row=row, column=3, sticky="w", padx=6, pady=6)

        row += 1
        ttk.Label(f, text="Output dir:").grid(row=row, column=0, sticky="w", padx=6, pady=6)
        self.ent_out = ttk.Entry(f, textvariable=self.outdir)
        self.ent_out.grid(row=row, column=1, columnspan=2, sticky="ew", padx=6, pady=6)
        btn_browse = ttk.Button(f, text="Valitse...", command=self._browse_outdir)
        btn_browse.grid(row=row, column=3, sticky="ew", padx=6, pady=6)

        row += 1
        ttk.Label(f, text="Ajominuutit (0=ei rajoitusta):").grid(row=row, column=0, sticky="w", padx=6, pady=6)
        ttk.Spinbox(f, from_=0, to=1440, textvariable=self.minutes, width=8).grid(row=row, column=1, sticky="w", padx=6, pady=6)

        row += 1
        btn_start = ttk.Button(f, text="START", command=self.start)
        btn_stop = ttk.Button(f, text="STOP", command=self.stop)
        btn_blank = ttk.Button(f, text="Pimennä näyttö nyt", command=self.blank_now)

        btn_start.grid(row=row, column=0, sticky="ew", padx=6, pady=10)
        btn_stop.grid(row=row, column=1, sticky="ew", padx=6, pady=10)
        btn_blank.grid(row=row, column=2, columnspan=2, sticky="ew", padx=6, pady=10)

        row += 1
        ttk.Label(f, text="Status:").grid(row=row, column=0, sticky="w", padx=6, pady=6)
        self.lbl_status = ttk.Label(f, textvariable=self.status)
        self.lbl_status.grid(row=row, column=1, columnspan=3, sticky="w", padx=6, pady=6)

        for c in range(4):
            f.columnconfigure(c, weight=1)

        # --- Detection tab ---
        f = self.tab_det
        row = 0
        ttk.Label(f, text="Model:").grid(row=row, column=0, sticky="w", padx=6, pady=6)
        ttk.Entry(f, textvariable=self.model).grid(row=row, column=1, columnspan=3, sticky="ew", padx=6, pady=6)

        row += 1
        ttk.Label(f, text="Conf:").grid(row=row, column=0, sticky="w", padx=6, pady=6)
        ttk.Scale(f, from_=0.05, to=0.95, variable=self.conf, orient="horizontal").grid(row=row, column=1, columnspan=2, sticky="ew", padx=6, pady=6)
        ttk.Label(f, textvariable=self.conf).grid(row=row, column=3, sticky="w", padx=6, pady=6)

        row += 1
        ttk.Label(f, text="Infer every N frames:").grid(row=row, column=0, sticky="w", padx=6, pady=6)
        ttk.Spinbox(f, from_=1, to=60, textvariable=self.infer_every, width=8).grid(row=row, column=1, sticky="w", padx=6, pady=6)

        ttk.Checkbutton(f, text="Headless (ei preview-ikkunaa)", variable=self.headless).grid(row=row, column=2, columnspan=2, sticky="w", padx=6, pady=6)

        row += 1
        ttk.Label(f, text="Preview secs (kohdistus):").grid(row=row, column=0, sticky="w", padx=6, pady=6)
        ttk.Spinbox(f, from_=0, to=120, textvariable=self.preview_secs, width=8).grid(row=row, column=1, sticky="w", padx=6, pady=6)

        for c in range(4):
            f.columnconfigure(c, weight=1)

        # --- Storage / Logs tab ---
        f = self.tab_store
        row = 0
        ttk.Label(f, text="save_every_sec:").grid(row=row, column=0, sticky="w", padx=6, pady=6)
        ttk.Spinbox(f, from_=1, to=3600, textvariable=self.save_every_sec, width=10).grid(row=row, column=1, sticky="w", padx=6, pady=6)

        ttk.Label(f, text="max_save_per_id:").grid(row=row, column=2, sticky="w", padx=6, pady=6)
        ttk.Spinbox(f, from_=1, to=100000, textvariable=self.max_save_per_id, width=10).grid(row=row, column=3, sticky="w", padx=6, pady=6)

        row += 1
        ttk.Label(f, text="ttl_sec:").grid(row=row, column=0, sticky="w", padx=6, pady=6)
        ttk.Spinbox(f, from_=60, to=86400, textvariable=self.ttl_sec, width=10).grid(row=row, column=1, sticky="w", padx=6, pady=6)

        ttk.Label(f, text="blank_after_sec (0=off):").grid(row=row, column=2, sticky="w", padx=6, pady=6)
        ttk.Spinbox(f, from_=0, to=86400, textvariable=self.blank_after_sec, width=10).grid(row=row, column=3, sticky="w", padx=6, pady=6)

        row += 1
        ttk.Label(f, text="Logs:").grid(row=row, column=0, sticky="w", padx=6, pady=6)

        self.txt = ttk.Treeview(f, columns=("msg",), show="tree")
        self.txt.grid(row=row + 1, column=0, columnspan=4, sticky="nsew", padx=6, pady=6)

        btn_open = ttk.Button(f, text="Avaa output-kansio", command=self._open_outdir)
        btn_open.grid(row=row + 2, column=0, sticky="w", padx=6, pady=8)

        f.columnconfigure(0, weight=1)
        f.columnconfigure(1, weight=1)
        f.columnconfigure(2, weight=1)
        f.columnconfigure(3, weight=1)
        f.rowconfigure(row + 1, weight=1)

    def _log(self, s: str):
        self.log_q.put(s)

    def _tick_logs(self):
        try:
            while True:
                msg = self.log_q.get_nowait()
                # keep tree small
                if len(self.txt.get_children("")) > 200:
                    first = self.txt.get_children("")[0]
                    self.txt.delete(first)
                self.txt.insert("", "end", text=msg)
                self.txt.yview_moveto(1.0)
        except queue.Empty:
            pass
        self.root.after(150, self._tick_logs)

    def _refresh_cameras(self, initial=False):
        cams = list_video_devices()
        if not cams:
            messagebox.showerror("Kamera", "Kameraa ei löytynyt (/dev/video*).")
            return

        self._cams = cams
        labels = [c[0] for c in cams]
        self.cmb_camera["values"] = labels

        # Select first or keep current
        if initial:
            self.cmb_camera.current(0)
            self.device_label.set(labels[0])
            self.device_path.set(cams[0][1])
        else:
            # try keep current device
            cur = self.device_path.get()
            idx = 0
            for i, (_, dev) in enumerate(cams):
                if dev == cur:
                    idx = i
                    break
            self.cmb_camera.current(idx)
            self.device_label.set(labels[idx])
            self.device_path.set(cams[idx][1])

        self._refresh_resolutions()

    def _on_camera_selected(self, _evt=None):
        idx = self.cmb_camera.current()
        if idx < 0:
            return
        label, dev = self._cams[idx]
        self.device_label.set(label)
        self.device_path.set(dev)
        self._refresh_resolutions()

    def _refresh_resolutions(self):
        dev = self.device_path.get()
        res_list = list_resolutions_for_device(dev)
        self.cmb_res["values"] = res_list
        # prefer 1280x720 if available
        pick = None
        for preferred in ("1280x720", "1920x1080", "640x480"):
            if preferred in res_list:
                pick = preferred
                break
        if pick is None:
            pick = res_list[0]
        self.resolution.set(pick)

    def _browse_outdir(self):
        p = filedialog.askdirectory(initialdir=self.outdir.get() or str(Path.cwd()))
        if p:
            self.outdir.set(p)

    def _open_outdir(self):
        p = self.outdir.get()
        if not p:
            return
        path = Path(p)
        path.mkdir(parents=True, exist_ok=True)
        # xdg-open
        if which("xdg-open"):
            subprocess.Popen(["xdg-open", str(path)])
        else:
            messagebox.showinfo("Avaa kansio", f"Polku: {path}")

    def _camcount_path(self) -> Path:
        here = Path(__file__).resolve().parent
        p = here / "camcount.py"
        return p

    def build_config(self) -> RunConfig:
        dev = self.device_path.get().strip()
        rx = self.resolution.get().strip()
        m = re.fullmatch(r"(\d+)x(\d+)", rx)
        if not m:
            raise ValueError("Resoluutio ei ole muotoa WxH.")
        width, height = int(m.group(1)), int(m.group(2))

        outdir = self.outdir.get().strip()
        if not outdir:
            raise ValueError("Output dir puuttuu.")

        cfg = RunConfig(
            device=dev,
            width=width,
            height=height,
            fps=float(self.fps.get()),
            model=self.model.get().strip(),
            conf=float(self.conf.get()),
            infer_every=int(self.infer_every.get()),
            headless=bool(self.headless.get()),
            outdir=outdir,
            minutes=int(self.minutes.get()),
            save_every_sec=int(self.save_every_sec.get()),
            max_save_per_id=int(self.max_save_per_id.get()),
            ttl_sec=int(self.ttl_sec.get()),
            preview_secs=int(self.preview_secs.get()),
            blank_after_sec=int(self.blank_after_sec.get()),
        )
        return cfg

    def start(self):
        if self.proc and self.proc.poll() is None:
            messagebox.showinfo("Ajo", "Prosessi on jo käynnissä.")
            return

        camcount = self._camcount_path()
        if not camcount.exists():
            messagebox.showerror("Virhe", f"camcount.py ei löydy: {camcount}")
            return

        try:
            cfg = self.build_config()
        except Exception as e:
            messagebox.showerror("Asetukset", str(e))
            return

        Path(cfg.outdir).mkdir(parents=True, exist_ok=True)

        cmd = [
            sys.executable,
            str(camcount),
            "--device", cfg.device,
            "--width", str(cfg.width),
            "--height", str(cfg.height),
            "--fps", str(cfg.fps),
            "--model", cfg.model,
            "--conf", str(cfg.conf),
            "--infer_every", str(cfg.infer_every),
            "--outdir", cfg.outdir,
            "--minutes", str(cfg.minutes),
            "--save_every_sec", str(cfg.save_every_sec),
            "--max_save_per_id", str(cfg.max_save_per_id),
            "--ttl_sec", str(cfg.ttl_sec),
            "--preview_secs", str(cfg.preview_secs),
            "--blank_after_sec", str(cfg.blank_after_sec),
        ]
        if cfg.headless:
            cmd.append("--headless")

        self._log("CMD: " + " ".join(shlex.quote(x) for x in cmd))
        self.status.set("Running")

        # Start process
        self.proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )

        self.reader_thread = threading.Thread(target=self._reader_loop, daemon=True)
        self.reader_thread.start()

    def _reader_loop(self):
        try:
            assert self.proc and self.proc.stdout
            for line in self.proc.stdout:
                self._log(line.rstrip("\n"))
        except Exception as e:
            self._log(f"[UI] reader error: {e}")
        finally:
            code = None
            try:
                if self.proc:
                    code = self.proc.poll()
            except Exception:
                pass
            self.status.set(f"Stopped (exit={code})")
            self.proc = None

    def stop(self):
        if not self.proc or self.proc.poll() is not None:
            self.status.set("Stopped")
            return
        self._log("[UI] STOP requested")
        try:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._log("[UI] terminate timeout -> kill")
                self.proc.kill()
        except Exception as e:
            self._log(f"[UI] stop error: {e}")
        self.status.set("Stopped")

    def blank_now(self):
        ok, msg = blank_screen_dpms()
        if ok:
            self._log("[UI] " + msg)
        else:
            messagebox.showwarning("Pimennys", msg)
            self._log("[UI] Pimennys epäonnistui: " + msg)


def main():
    root = Tk()
    ui = CamcountUI(root)
    root.geometry("860x520")
    root.mainloop()


if __name__ == "__main__":
    main()
