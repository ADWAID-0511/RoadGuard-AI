# RoadGuard AI — Isolated CUDA Training Environment Setup

**Date:** 2026-11-20  
**Result:** Setup and CUDA verification passed. No training or weight download was performed.

## Repository and environment preflight

- Repository: `C:\Users\nirli\Desktop\Pothole detection\road-hazard`.
- `.gitignore` already contains `.venv/`; the environment will not appear as a repository change.
- `.venv` did not exist before this task, so there was no existing environment or user data to overwrite.
- Global interpreter: Python 3.12.4 at `C:\Users\nirli\AppData\Local\Programs\Python\Python312\python.exe`.
- The provided hardware audit lists 7.75 GB system RAM. `nvidia-smi` confirmed an NVIDIA GeForce RTX 3050 Laptop GPU, 4,096 MiB VRAM, and driver 621.24. The existing global PyTorch was `2.15.0+cpu` and reported CUDA unavailable.
- The task did not modify `.gitignore`, `requirements.txt`, training scripts, datasets, ONNX files, or GSD files.

## Commands executed

Create the new local environment:

```powershell
python -m venv .venv
```

Activate it in PowerShell:

```powershell
& .\.venv\Scripts\Activate.ps1
```

Install the exact requested PyTorch and TorchVision CUDA 12.4 builds:

```powershell
.venv\Scripts\python.exe -m pip install torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
```

Install the repository requirements and pinned Ultralytics release while keeping the requested Torch versions fixed:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt ultralytics==8.4.213 torch==2.6.0 torchvision==0.21.0
```

Verify Python, package versions, CUDA, device, allocation, and computation:

```powershell
.venv\Scripts\python.exe -c "import sys, torch, torchvision, ultralytics; print('python='+sys.version.split()[0]); print('python_executable='+sys.executable); print('torch='+torch.__version__); print('torchvision='+torchvision.__version__); print('ultralytics='+ultralytics.__version__); print('cuda_available='+str(torch.cuda.is_available())); print('cuda_runtime='+str(torch.version.cuda)); print('gpu='+torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'gpu=UNAVAILABLE'); a=torch.tensor([[1.0,2.0],[3.0,4.0]],device='cuda'); b=torch.tensor([[5.0,6.0],[7.0,8.0]],device='cuda'); c=a@b; torch.cuda.synchronize(); print('gpu_tensor_device='+str(c.device)); print('gpu_tensor_result='+str(c.cpu().tolist()))"
```

Dependency consistency and global interpreter checks:

```powershell
.venv\Scripts\python.exe -m pip check
python -c "import sys, torch; print('global_python='+sys.version.split()[0]); print('global_executable='+sys.executable); print('global_torch='+torch.__version__); print('global_cuda_available='+str(torch.cuda.is_available()))"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
.venv\Scripts\python.exe -m pip freeze
```

## Verification output

```text
VIRTUAL_ENV=C:\Users\nirli\Desktop\Pothole detection\road-hazard\.venv
Python 3.12.4
C:\Users\nirli\Desktop\Pothole detection\road-hazard\.venv\Scripts\python.exe
torch=2.6.0+cu124
torchvision=0.21.0+cu124
ultralytics=8.4.213
cuda_available=True
cuda_runtime=12.4
gpu=NVIDIA GeForce RTX 3050 Laptop GPU
gpu_tensor_device=cuda:0
gpu_tensor_result=[[19.0, 22.0], [43.0, 50.0]]
No broken requirements found.
NVIDIA GeForce RTX 3050 Laptop GPU, 4096 MiB, 621.24
```

The post-install global interpreter check still reported:

```text
global_python=3.12.4
global_torch=2.15.0+cpu
global_cuda_available=False
```

The environment lock inventory from `pip freeze` is:

```text
altair==6.3.0
anyio==4.16.0
attrs==26.1.0
certifi==2026.10.23
charset-normalizer==3.5.2
click==8.5.1
colorama==0.4.6
contourpy==1.4.0
cycler==0.12.1
filelock==4.2.4
fonttools==4.68.0
fsspec==2026.9.0
h11==0.16.0
httpcore==1.0.9
httpx==0.28.1
idna==3.20
iniconfig==2.3.1
itsdangerous==2.2.0
Jinja2==3.1.6
jsonschema==4.26.0
jsonschema-specifications==2025.9.1
kiwisolver==1.5.1
MarkupSafe==3.0.3
matplotlib==3.11.2
mpmath==1.3.0
narwhals==2.29.0
networkx==3.7
numpy==2.5.4
nvidia-ml-py==13.615.71
opencv-python==5.1.0.95
packaging==26.3
pandas==3.1.1
pillow==13.0.0
pluggy==1.7.0
polars==2.1.0
polars-runtime-32==2.1.0
protobuf==7.36.2
psutil==7.2.2
pyarrow==26.0.1
pydeck==0.9.3
Pygments==2.21.0
pyparsing==3.3.3
pytest==9.2.0
python-dateutil==4.0.0
python-multipart==0.0.34
referencing==0.37.0
remotezip==0.12.6
requests==2.34.2
rpds-py==2026.9.1
setuptools==78.1.0
starlette==1.10.0
streamlit==1.67.0
sympy==1.13.1
torch==2.6.0+cu124
torchvision==0.21.0+cu124
typing_extensions==4.16.0
tzdata==2026.6
ultralytics==8.4.213
ultralytics-platform==0.1.119
ultralytics-thop==2.2.5
urllib3==2.8.0
uvicorn==0.54.0
watchdog==7.1.0
websockets==17.4
```

## Warnings and boundaries

- The first PyTorch index attempt in the restricted sandbox failed DNS resolution. Retrying the identical pinned command with network access succeeded; no alternate versions were used.
- The PyTorch CUDA 12.4 wheel was approximately 2.53 GB. It installed with its bundled CUDA runtime; no full CUDA Toolkit was installed.
- The repository requirements specify lower bounds for most dependencies. The fresh environment resolved compatible current packages; the full resulting package list is recorded above. Torch, TorchVision, and Ultralytics are at the requested versions.
- No YOLO checkpoint or other weights were downloaded. No training, training smoke test, test-set evaluation, production ONNX modification, dataset modification, or training-script change occurred.
