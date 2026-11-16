#!/usr/bin/env python3
"""Replace the background of a talking-head video (no green screen needed).

Robust Video Matting (ONNX, CPU) cuts the person out frame by frame, keeping
temporal state so edges do not flicker; the person is composited over a still
background image (cover-fit). Original audio is copied.

Usage: replace_bg.py input.mp4 background.jpg output.mp4 [--downsample 0.25]
"""
import argparse, json, subprocess, sys, time
import numpy as np

MODEL = "/root/.cache/rvm/rvm_mobilenetv3_fp32.onnx"
CREAM = np.array([0.96, 0.92, 0.86], dtype=np.float32)


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate",
                          "-of", "json", path], capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return s["width"], s["height"], float(num) / float(den)


def cover_fit(img, w, h):
    """Resize+center-crop a PIL image to exactly w x h, returned as float32 HxWx3 in 0..1."""
    from PIL import Image
    iw, ih = img.size
    k = max(w / iw, h / ih)
    img = img.convert("RGB").resize((max(w, round(iw * k)), max(h, round(ih * k))), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return np.asarray(img.crop((x, y, x + w, y + h)), dtype=np.float32) / 255.0


def composite(fgr, pha, bg):
    """fgr HxWx3, pha HxWx1 in 0..1, bg HxWx3 -> uint8 HxWx3."""
    return (np.clip(fgr * pha + bg * (1.0 - pha), 0, 1) * 255).round().astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("bg"); ap.add_argument("out")
    ap.add_argument("--downsample", type=float, default=0.25)
    ap.add_argument("--max-seconds", type=float, default=0, help="process only N seconds (preview)")
    ap.add_argument("--start", type=float, default=0, help="preview start second")
    ap.add_argument("--smooth", type=float, default=0, help="alpha EMA weight of previous frame (0..0.8), less flicker")
    ap.add_argument("--self-blur", type=int, default=0,
                    help="ignore bg image: blur the original background (portrait mode); value = blur radius px")
    ap.add_argument("--lighten", type=float, default=0, help="with --self-blur: mix blurred bg toward warm cream (0..1)")
    a = ap.parse_args()

    import onnxruntime as ort
    from PIL import Image
    sess = ort.InferenceSession(MODEL, providers=["CPUExecutionProvider"])
    # ffmpeg applies rotation metadata on decode, so read the real decoded size from one frame
    w, h, fps = probe(a.src)
    t_args = (["-ss", str(a.start)] if a.start else []) + (["-t", str(a.max_seconds)] if a.max_seconds else [])
    first = subprocess.run(["ffmpeg", "-v", "error", "-i", a.src, "-frames:v", "1", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    if len(first) != w * h * 3:
        w, h = h, w
    bg = None if a.self_blur else cover_fit(Image.open(a.bg), w, h)
    if a.self_blur:
        import cv2
        k = a.self_blur * 2 + 1

    dec = subprocess.Popen(["ffmpeg", "-v", "error", *t_args, "-i", a.src, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", f"{fps}", "-i", "-", *t_args, "-i", a.src, "-map", "0:v", "-map", "1:a?",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", a.out],
                           stdin=subprocess.PIPE)
    rec = [np.zeros([1, 1, 1, 1], dtype=np.float32)] * 4
    ds = np.array([a.downsample], dtype=np.float32)
    n, t0, size = 0, time.time(), w * h * 3
    while True:
        buf = dec.stdout.read(size)
        if len(buf) < size:
            break
        frame = np.frombuffer(buf, np.uint8).reshape(h, w, 3).astype(np.float32) / 255.0
        src = frame.transpose(2, 0, 1)[None]
        fgr, pha, *rec = sess.run(None, {"src": src, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2],
                                         "r4i": rec[3], "downsample_ratio": ds})
        alpha = pha[0].transpose(1, 2, 0)
        if a.smooth:
            alpha = alpha if n == 0 else a.smooth * prev + (1 - a.smooth) * alpha
            prev = alpha
        back = cv2.GaussianBlur(frame, (k, k), 0) if a.self_blur else bg
        if a.self_blur and a.lighten:
            back = back * (1 - a.lighten) + CREAM * a.lighten
        fg = frame if a.self_blur else fgr[0].transpose(1, 2, 0)
        enc.stdin.write(composite(fg, alpha, back).tobytes())
        n += 1
        if n % 250 == 0:
            print(f"{n} frames, {n / (time.time() - t0):.1f} fps", flush=True)
    enc.stdin.close(); enc.wait(); dec.wait()
    print(f"done: {n} frames in {time.time() - t0:.0f}s -> {a.out}")
    return 0 if enc.returncode == 0 and n else 1


if __name__ == "__main__":
    sys.exit(main())
