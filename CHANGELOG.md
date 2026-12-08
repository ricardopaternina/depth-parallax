# Changelog

## 1.0.0 — 2026-12-08

First public release.

- `depth.py`: photo → 16-bit relative depth map with Depth Anything V2 Small (ONNX Runtime, CPU).
- `parallax_render.py`: photo + depth → lossless 2.5D parallax video, rendered in parallel and piped into FFmpeg.
- Quick mode: `parallax_render.py photo.jpg out.mkv`, with only `photo` and `out` required.
- Compositing mode: paste the animated photo onto a background (`plate`) at a given position (`rect`).
- `install.ps1`: venv, libraries and model download in one step.
- Demo made from a CC0 photo, with a strong dolly towards the subject.
