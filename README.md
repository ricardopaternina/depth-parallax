# depth-parallax

**Turn a single still photo into a short 2.5D parallax video, where near things move more than far things, like a small camera move.** The depth map comes from **Depth Anything V2 Small** running locally on the CPU. You don't need a GPU, PyTorch or any cloud service.

**Your photos never leave your computer.** There are no uploads and no account.

![Parallax demo](docs/demo.gif)

## ⚡ Install

You need Windows 10/11, Python 3.10+ and [FFmpeg](https://ffmpeg.org/) on your `PATH`.

```powershell
git clone https://github.com/ricardopaternina/depth-parallax.git
cd depth-parallax
powershell -ExecutionPolicy Bypass -File install.ps1
```

The installer creates an isolated `venv` (~120 MB, no PyTorch), installs three libraries and downloads the ONNX model (~99 MB) to `models/`. Everything stays inside the folder: delete the folder and it's uninstalled.

Then:

```powershell
.\venv\Scripts\python.exe parallax_render.py photo.jpg parallax.mkv
```

## 🚀 What you get

- **One photo in, one video out.** Give it a photo and an output path; sensible defaults do the rest.
- **A depth map you can reuse.** `depth.py` saves a 16-bit PNG (white = near, black = far). It is also cached next to the video, so re-rendering with new motion settings skips the model.
- **Controllable camera move:** the direction, the amount of sideways shift, a dolly-in, and the point that stays still (`focus`).
- **Dolly-in for strong, clean results.** Moving *towards* the subject reveals much less hidden background than sliding sideways, so it can be pushed harder without stretching. The demo above does this: a strong dolly towards the lighthouse with a light sideways glide ([`examples/job.json`](examples/job.json)).
- **Lossless output.** RGB H.264 at `qp 0` (`libx264rgb`), so you can grade or re-encode it without generation loss.
- **Compositing mode.** The animated photo can be pasted into a larger background (`plate`) at a given position (`rect`), for example a photo inside a frame or a page.
- **Fast on a CPU.** On a 24-core laptop CPU, a 90-frame 960×720 clip (depth + render) took about 5 s.

## 🎯 How it works (and what it won't do)

1. `depth.py` resizes the photo (short side 518 px, a multiple of 14), runs Depth Anything V2 Small through ONNX Runtime, and normalises the result to 0..1 (1 = near).
2. `parallax_render.py` slightly enlarges the photo (`overscan`) so the edges never show. It also dilates and blurs the depth map so subject edges don't drag background texture.
3. For every frame, each pixel moves in proportion to how much nearer or farther it is than the `focus` point. The motion eases in and out (smoothstep).
4. Frames are rendered in parallel worker processes and piped raw into FFmpeg.

What it won't do:

- **Invent hidden content.** It's 2.5D, not 3D: there is no inpainting, so large sideways moves stretch the edges of near objects. Keep `amp` small (0.015–0.04), and get extra drama from `dolly` instead.
- **Animate the scene.** People, water and clouds stay frozen. Only the virtual camera moves.
- **Give metric depth.** The depth is relative: what is nearer, not how many metres.

## 📂 Two ways to use it

| Command | When |
|---|---|
| `parallax_render.py photo.jpg out.mkv` | Quick result with the default settings |
| `parallax_render.py job.json` | Full control, or compositing onto a background ([`examples/job.json`](examples/job.json) reproduces the demo) |
| `depth.py photo.jpg depth.png [--size 518]` | Only the depth map |

## 🔧 Configuration

`job.json` (see [`examples/job.json`](examples/job.json)). Only `photo` and `out` are required:

```jsonc
{
  "photo": "photo.jpg",
  "out": "parallax.mkv",
  "frames": 150, "fps": 30,     // length of the clip
  "focus": [0.5, 0.5],          // point that stays still (fraction of width, height)
  "amp": 0.018,                 // max sideways shift of the foreground (fraction of width)
  "dir": [1.0, 0.2],            // camera direction (x, y)
  "dolly": 0.05,                // how much near things grow as the camera moves in
  "overscan": 1.04,             // pre-zoom so edges never show
  "workers": 12,                // parallel render processes
  "ffmpeg": "ffmpeg",           // path to ffmpeg if it is not on PATH
  "depth_png": "...",           // depth cache; default <out>_depth.png
  "plate": "background.png",    // optional: canvas to paste the photo onto
  "rect": [x, y, w, h]          // with plate: where the photo goes (px)
}
```

## 📦 Manual setup (what install.ps1 does)

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
mkdir models
Invoke-WebRequest "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx" -OutFile models\depth-anything-v2-small.onnx
```

> On macOS or Linux, use `venv/bin/python` and download the same file with `curl -L -o models/depth-anything-v2-small.onnx <url>`.

## 📊 Example output

The photo next to its depth map (white = near):

![Photo and depth map](docs/photo_vs_depth.jpg)

The lossless `.mkv` is big (about 50 MB for 3 s at 960×720). To share it, re-encode:

```powershell
ffmpeg -i parallax.mkv -c:v libx264 -crf 18 -pix_fmt yuv420p parallax.mp4
```

## 🏗 Architecture

```
depth-parallax/
├── depth.py              # photo -> 16-bit depth map (ONNX Runtime, CPU)
├── parallax_render.py    # photo + depth -> parallax video (multiprocess + FFmpeg)
├── install.ps1           # venv + libraries + model
├── requirements.txt      # onnxruntime, numpy, pillow
├── CHANGELOG.md
├── examples/job.json     # reproduces the demo
├── docs/                 # demo GIF and images for this README
├── venv/                 # created by install.ps1 (git-ignored)
└── models/               # created by install.ps1 (git-ignored)
```

No PyTorch, on purpose: the ONNX export plus ONNX Runtime does the same inference in about 120 MB instead of several GB.

## 🔒 Privacy

Everything runs on your machine. After the one-time model download there are no network calls, no telemetry and no uploads. Renders and depth caches are git-ignored.

## ⚠️ Known limitations

- The installer is written for Windows PowerShell. The Python scripts are plain cross-platform code, but they haven't been tested on macOS or Linux.
- Many workers on top of other heavy jobs (for example several renders at once) can make FFmpeg close the pipe. Lower `workers` or run renders one after another.
- The depth model can confuse glass, mirrors, reflections and very flat lighting.

## 🙏 Credits

- [Depth Anything V2](https://github.com/DepthAnything/Depth-Anything-V2) (Yang et al., 2024). The **Small** model is Apache-2.0; the Base and Large models are CC BY-NC 4.0, so they are not used here.
- [onnx-community/depth-anything-v2-small](https://huggingface.co/onnx-community/depth-anything-v2-small) for the ONNX export.
- [ONNX Runtime](https://onnxruntime.ai/), [NumPy](https://numpy.org/), [Pillow](https://python-pillow.org/) and [FFmpeg](https://ffmpeg.org/).
- Demo photo: [*Belle Tout Lighthouse, June 2020*](https://commons.wikimedia.org/wiki/File:Belle_Tout_Lighthouse,_June_2020_01.jpg) by Poliphilo, CC0, via Wikimedia Commons.

## 📄 License

MIT License. See [LICENSE](LICENSE). The model you download keeps its own Apache-2.0 license.
