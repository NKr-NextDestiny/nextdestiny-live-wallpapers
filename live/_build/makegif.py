"""Turn captured frames into seamless looping GIFs.

frames/<key>/*.jpg  (SECS*FPS frames)  ->  ../<key>/showcase.gif  (960x540, full fps)
                                          ../<key>/preview.gif   (480x270, 12 fps, Workshop preview)
Loop: the last XF seconds are cross-faded into the first XF seconds, so the GIF wraps without a jump.
usage: python makegif.py key1 key2 ...   (default: all captured)
"""
import os, sys, glob, shutil, subprocess
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, ".."))
FPS, XF = 20, 1.0
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


def loop_frames(key):
    src = sorted(glob.glob(os.path.join(HERE, "frames", key, "*.jpg")))
    n, x = len(src), int(XF * FPS)
    tmp = os.path.join(HERE, "frames", key + "_loop")
    shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    # output frame i (0..n-x-1) = src[i+x]; the tail blends towards src[i] of the head
    m = n - x
    for i in range(m):
        a = Image.open(src[i + x]).convert("RGB")
        if i >= m - x:
            k = (i - (m - x) + 1) / (x + 1)
            b = Image.open(src[i - (m - x)]).convert("RGB")
            a = Image.blend(a, b, k)
        a.save(os.path.join(tmp, f"{i:04d}.png"))
    return tmp, m


def gif(tmp, dst, width, fps, colors=192):
    vf = f"hqdn3d=1.5:1.5:4:4,fps={fps},scale={width}:-1:flags=lanczos"
    pal = os.path.join(tmp, "palette.png")
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "%04d.png"),
                    "-vf", f"{vf},palettegen=max_colors={colors}:stats_mode=diff", pal], check=True)
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "%04d.png"), "-i", pal,
                    "-lavfi", f"{vf}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle", "-loop", "0", dst], check=True)


def mp4(tmp, dst):
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "%04d.png"),
                    "-vf", "scale=1920:-2:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", dst], check=True)


keys = sys.argv[1:] or sorted(d for d in os.listdir(os.path.join(HERE, "frames")) if not d.endswith("_loop"))
for key in keys:
    tmp, m = loop_frames(key)
    d = os.path.join(OUT, key)
    gif(tmp, os.path.join(d, "showcase.gif"), 960, 15)
    gif(tmp, os.path.join(d, "preview.gif"), 480, 12, colors=128)
    mp4(tmp, os.path.join(d, "showcase.mp4"))
    sz = lambda f: os.path.getsize(os.path.join(d, f)) / 1e6
    print(f"{key}: {m} frames  showcase.gif {sz('showcase.gif'):.1f} MB  preview.gif {sz('preview.gif'):.1f} MB  showcase.mp4 {sz('showcase.mp4'):.1f} MB")
    shutil.rmtree(tmp, ignore_errors=True)
