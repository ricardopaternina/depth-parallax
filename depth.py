# -*- coding: utf-8 -*-
"""Mapa de profundidad relativa (cerca = 1.0, lejos = 0.0) con Depth Anything V2
Small (ONNX, Apache-2.0, onnx-community/depth-anything-v2-small).

Uso:  venv/Scripts/python.exe depth.py <imagen> <salida.png> [--size 518]
Salida: PNG 16 bits en escala de grises con la resolucion de la imagen de entrada.
"""
import argparse
import os

import numpy as np
import onnxruntime as ort
from PIL import Image

MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "depth-anything-v2-small.onnx")
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def estimate(img, size=518, session=None):
    """Devuelve profundidad relativa float32 (h, w) normalizada 0..1 (1 = cerca)."""
    session = session or ort.InferenceSession(MODEL, providers=["CPUExecutionProvider"])
    rgb = img.convert("RGB")
    w, h = rgb.size
    scale = size / min(w, h)                       # lado corto = size, como el preprocesado oficial
    nw, nh = max(14, round(w * scale / 14) * 14), max(14, round(h * scale / 14) * 14)
    x = np.asarray(rgb.resize((nw, nh), Image.BICUBIC), dtype=np.float32) / 255.0
    x = ((x - MEAN) / STD).transpose(2, 0, 1)[None]
    pred = session.run(["predicted_depth"], {"pixel_values": x})[0][0]
    lo, hi = np.percentile(pred, 1), np.percentile(pred, 99)
    d = np.clip((pred - lo) / max(hi - lo, 1e-6), 0, 1)
    return np.asarray(Image.fromarray(d.astype(np.float32)).resize((w, h), Image.BICUBIC), dtype=np.float32).clip(0, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("out")
    ap.add_argument("--size", type=int, default=518)
    a = ap.parse_args()
    d = estimate(Image.open(a.image), a.size)
    Image.fromarray((d * 65535).astype(np.uint16)).save(a.out)
    print("ok", a.out, d.shape)


if __name__ == "__main__":
    main()
