# install.ps1 - sets up depth-parallax in this folder (Windows, PowerShell)
# 1) isolated venv  2) Python libraries  3) Depth Anything V2 Small ONNX model (~99 MB)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
New-Item -ItemType Directory -Force models | Out-Null
Invoke-WebRequest "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx" -OutFile "models\depth-anything-v2-small.onnx"

Write-Host "Done. Try: .\venv\Scripts\python.exe parallax_render.py photo.jpg parallax.mkv"
