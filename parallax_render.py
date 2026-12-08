# -*- coding: utf-8 -*-
"""Parallax 2.5D de una foto fija a partir de su mapa de profundidad.

Uso:  venv/Scripts/python.exe parallax_render.py job.json
      venv/Scripts/python.exe parallax_render.py <foto> <salida.mkv>   (valores por defecto)

job.json (solo "photo" y "out" son obligatorios):
{
  "photo": "foto preparada (sRGB)",
  "out": "salida.mkv",
  "plate": "opcional: fondo ya compuesto (PNG/JPG del tamano del lienzo) sobre el que se pega la foto;
            sin plate el lienzo es la propia foto",
  "rect": [x, y, w, h],          # solo con plate: donde va la foto dentro del lienzo (px)
  "frames": 150, "fps": 30,
  "focus": [0.5, 0.5],           # punto (fraccion de la foto) que queda anclado
  "amp": 0.018,                  # desplazamiento lateral maximo del primer plano (fraccion del ancho)
  "dir": [1.0, 0.2],             # direccion del movimiento de camara
  "dolly": 0.05,                 # cuanto mas crece lo cercano que lo lejano al avanzar
  "overscan": 1.04,              # ampliacion previa para no ver bordes al desplazar
  "ffmpeg": "ffmpeg", "workers": 12,
  "depth_png": "cache del mapa de profundidad (PNG 16 bits); por defecto <out>_depth.png"
}
Salida: video RGB sin perdida (libx264rgb qp 0) del tamano del lienzo.
"""
import json
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageFilter

_G = {}


def smoothstep(p):
    return p * p * (3 - 2 * p)


def _init(job):
    x, y, w, h = job["rect"]
    if job["plate"]:
        plate = np.asarray(Image.open(job["plate"]).convert("RGB"), dtype=np.uint8)
    else:
        plate = np.zeros((h, w, 3), dtype=np.uint8)  # sin fondo: el lienzo es la foto
    ov = job.get("overscan", 1.04)
    ow, oh = int(round(w * ov)), int(round(h * ov))
    photo = Image.open(job["photo"]).convert("RGB").resize((ow, oh), Image.LANCZOS)
    depth = Image.open(job["depth_png"])
    d = np.asarray(depth, dtype=np.float32) / 65535.0
    # dilatar el primer plano un poco y suavizar: evita que el borde del sujeto arrastre textura del fondo
    dimg = Image.fromarray((d * 255).astype(np.uint8)).resize((ow, oh), Image.BICUBIC)
    dimg = dimg.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(6))
    _G.update(job=job, plate=plate, photo=np.asarray(photo, dtype=np.float32),
              depth=np.asarray(dimg, dtype=np.float32) / 255.0, ow=ow, oh=oh)
    fx, fy = job["focus"]
    _G["dref"] = float(_G["depth"][int(fy * (oh - 1)), int(fx * (ow - 1))])
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # coordenadas de salida -> coordenadas en la foto sobreescaneada (centrada)
    _G["gx"] = xx + (ow - w) / 2.0
    _G["gy"] = yy + (oh - h) / 2.0


def _render(i):
    job, P, D = _G["job"], _G["photo"], _G["depth"]
    x, y, w, h = job["rect"]
    ow, oh = _G["ow"], _G["oh"]
    n = job["frames"]
    p = smoothstep(i / max(n - 1, 1))
    s = -1.0 + 2.0 * p
    dx, dy = job.get("dir", [1.0, 0.2])
    fx, fy = job["focus"][0] * ow, job["focus"][1] * oh
    gx, gy = _G["gx"], _G["gy"]
    # profundidad aproximada en la posicion de salida (suficiente para desplazamientos pequenos)
    gi = np.clip(gy.astype(np.int32), 0, oh - 1)
    gj = np.clip(gx.astype(np.int32), 0, ow - 1)
    rel = D[gi, gj] - _G["dref"]
    zoom = 1.0 + job.get("dolly", 0.05) * p * rel
    amp = job.get("amp", 0.018) * ow
    sx = fx + (gx - fx) / zoom - s * amp * dx * rel
    sy = fy + (gy - fy) / zoom - s * amp * dy * rel
    sx = np.clip(sx, 0, ow - 1.001)
    sy = np.clip(sy, 0, oh - 1.001)
    x0 = sx.astype(np.int32)
    y0 = sy.astype(np.int32)
    ax = (sx - x0)[..., None]
    ay = (sy - y0)[..., None]
    c = (P[y0, x0] * (1 - ax) + P[y0, x0 + 1] * ax) * (1 - ay) + \
        (P[y0 + 1, x0] * (1 - ax) + P[y0 + 1, x0 + 1] * ax) * ay
    frame = _G["plate"].copy()
    frame[y:y + h, x:x + w] = np.clip(c + 0.5, 0, 255).astype(np.uint8)
    return frame.tobytes()


def main():
    if len(sys.argv) == 3:
        job = {"photo": sys.argv[1], "out": sys.argv[2]}
    else:
        job = json.load(open(sys.argv[1], encoding="utf-8"))
    job.setdefault("depth_png", os.path.splitext(job["out"])[0] + "_depth.png")
    job.setdefault("frames", 150)
    job.setdefault("fps", 30)
    job.setdefault("focus", [0.5, 0.5])
    job.setdefault("plate", None)
    if not os.path.exists(job["depth_png"]):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from depth import estimate
        d = estimate(Image.open(job["photo"]))
        Image.fromarray((d * 65535).astype(np.uint16)).save(job["depth_png"])
    if job["plate"]:
        H, W = np.asarray(Image.open(job["plate"])).shape[:2]
    else:
        W, H = Image.open(job["photo"]).size
        job["rect"] = [0, 0, W, H]
    enc = subprocess.Popen([job.get("ffmpeg", "ffmpeg"), "-v", "warning", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", "%dx%d" % (W, H), "-r", str(job.get("fps", 30)), "-i", "-",
                            "-c:v", "libx264rgb", "-qp", "0", "-preset", "ultrafast", job["out"]],
                           stdin=subprocess.PIPE)
    with Pool(job.get("workers", 12), initializer=_init, initargs=(job,)) as pool:
        for buf in pool.imap(_render, range(job["frames"]), chunksize=2):
            enc.stdin.write(buf)
    enc.stdin.close()
    if enc.wait() != 0:
        raise SystemExit("ffmpeg fallo en %s" % job["out"])
    print("ok", job["out"], job["frames"], "frames")


if __name__ == "__main__":
    main()
