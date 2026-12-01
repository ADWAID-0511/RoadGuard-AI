# RoadGuard AI — GPU Training Environment Readiness Audit

**Audit Date:** 2026-11-20  
**Auditor Role:** GPU Environment Auditor & ML Infrastructure Engineer  
**Scope:** Hardware, driver, CUDA compatibility, Python runtime, and PyTorch environment audit for fine-tuning YOLO11n on an NVIDIA GeForce RTX 3050 Laptop GPU.  
**Operational Mode:** Non-destructive read-only inspection. No packages were installed/uninstalled, no environments modified, no weights downloaded, and no training started.

---

## 1. Executive Summary & Verdict

### Overall Verdict: **BLOCKED (Actionable Software Prerequisites Required)**

| Layer | Status | Key Finding |
| :--- | :---: | :--- |
| **GPU Hardware** | **READY** | NVIDIA GeForce RTX 3050 Laptop GPU (4,096 MiB VRAM, Ampere Compute 8.6, 60W TGP). |
| **NVIDIA Driver** | **READY** | Driver `621.24` (WDDM), supports up to **CUDA 13.5**. Modern and fully compatible. |
| **Host Disk Space** | **READY** | **165.91 GB free** on C: drive (plenty of headroom for wheels, caches, and runs). |
| **PyTorch Environment** | **BLOCKED** | Currently installed PyTorch is `2.15.0+cpu` (CPU-only). `torch.cuda.is_available() == False`. |
| **System RAM** | **CONSTRAINED** | **7.75 GB Total RAM**, with only **~0.76 GB Available** at audit time. Strict worker and memory settings required. |
| **Base Model Checkpoint** | **PENDING** | Pre-trained `yolo11n.pt` base weights need to be staged before fine-tuning starts. |

### Summary Decision
The underlying machine has a modern, capable NVIDIA Ampere GPU and driver, but **GPU training cannot execute in the current environment** because the active Python environment only possesses CPU-only PyTorch binaries. An isolated virtual environment with a CUDA-enabled PyTorch build (`cu124` or `cu121`) must be created before launching model training.

---

## 2. Hardware & Driver Inspection

Live hardware query executed via `nvidia-smi` and system utilities:

| Property | Measured Value | Analysis / Significance |
| :--- | :--- | :--- |
| **GPU Name** | NVIDIA GeForce RTX 3050 Laptop GPU | Ampere Architecture (GA107 silicon). |
| **Compute Capability** | `8.6` (`sm_86`) | 2nd-gen Ray Tracing Cores, 3rd-gen Tensor Cores; full FP16/BF16/TF32 hardware support. |
| **Total Dedicated VRAM** | `4,096 MiB` (4.0 GB GDDR6) | Limited VRAM; requires conservative batch sizing (`batch=8`) and FP16 AMP. |
| **Power Target / Limit** | 14W current / 60W Cap | Standard mobile TGP profile. |
| **Current Temperature** | 70°C | Normal laptop operating temperature under typical multi-tab workload. |
| **Driver Version** | `621.24` | Modern driver supporting all current CUDA releases. |
| **Driver Model** | WDDM | Windows Desktop Window Manager shares VRAM for desktop rendering (~300–500 MB overhead). |
| **CUDA UMD Supported** | `13.5` | Backward-compatible with CUDA 11.8, 12.1, 12.4, 12.6, and 12.8 runtimes. |
| **Host CPU** | 4 Physical Cores / 8 Threads | Mobile 4-core processor; dataloader worker count must not exceed 2–4. |
| **System RAM** | **7.75 GB Total / 0.76 GB Available** | **Critical constraint**: High worker counts or dataset caching in RAM will trigger OOM. |
| **Storage Availability** | Total: 475.76 GB \| **Free: 165.91 GB** | Sufficient for PyTorch wheels (~2.5 GB), run logs (~500 MB), and weights (~20 MB). |

---

## 3. Current Python & ML Environment Diagnosis

### 3.1 Active Python Runtime
- **Interpreter Location:** `C:\Users\nirli\AppData\Local\Programs\Python\Python312\python.exe`
- **Python Version:** `3.12.4` (MSC v.1940 64-bit AMD64)
- **Virtual Environment Status:** **None**. Operating directly within the global user site-packages.
- **Repository `.venv` Status:** Absent. No local `.venv/` folder exists in `c:\Users\nirli\Desktop\Pothole detection\road-hazard\`.

### 3.2 Installed Deep Learning Packages
| Package | Installed Version | CUDA Enabled? | Details |
| :--- | :---: | :---: | :--- |
| `torch` | `2.15.0+cpu` | **NO** | `torch.version.cuda = None`, `torch.cuda.is_available() = False` |
| `torchvision` | `0.29.2+cpu` | **NO** | CPU build without CUDA kernels |
| `ultralytics` | `8.4.213` | N/A | Compatible with YOLO11, but blocked on CPU execution |
| `onnx` | `1.23.2` | N/A | Installed |
| `onnxruntime` | `1.32.0` | N/A | CPU execution provider |
| `opencv-python` | `4.13.0.92` | N/A | Installed |
| `numpy` | `2.4.4` | N/A | Installed |
| `scipy` | `1.17.1` | N/A | Installed |

### 3.3 Root Cause of Inability to Train on GPU
PyTorch was installed from the standard PyPI CPU wheel index rather than the PyTorch CUDA wheel repository (`https://download.pytorch.org/whl/cu...`). Because `torch.cuda.is_available()` returns `False`, any call to `YOLO("yolo11n.pt").train(device=0)` will fail or revert to training on the 4-core CPU, which would take days instead of minutes.

---

## 4. Virtual Environment & Isolation Strategy

### Is an isolated virtual environment advisable? **YES, STRONGLY ADVISABLE.**

1. **Safety for Existing Global Setup:** Modifying or replacing `torch 2.15.0+cpu` globally in `AppData\Local\Programs\Python\Python312` can break other utilities on the user's workstation or encounter Windows DLL file-lock errors if running processes have loaded the CPU binaries.
2. **Project Hygiene:** `.gitignore` in `road-hazard/` already contains `.venv/`. Creating a local virtual environment keeps all heavy CUDA DLLs (~4.5 GB) confined to the project directory without polluting source control or the OS.
3. **Clean Dependencies:** A dedicated `.venv` ensures exact version pinning for PyTorch, TorchVision, and Ultralytics without unexpected package drift.

---

## 5. Recommended Configuration for RTX 3050 Laptop GPU

Given the hardware constraints (4 GB VRAM, 7.75 GB system RAM, 4 CPU cores), the following hyperparameters are recommended for training YOLO11n on `data/yolo_combined`:

| Parameter | Recommended Setting | Rationale |
| :--- | :---: | :--- |
| **Model** | `yolo11n.pt` | Nano architecture (~2.6M parameters). Fast convergence, low memory footprint. |
| **Image Resolution (`imgsz`)** | `640` | Standard YOLO11 resolution; matches current production deployment and baseline. |
| **Starting Batch Size (`batch`)** | **`8`** | **Crucial for 4 GB VRAM**. A batch of 16 risks hitting the 4,096 MiB ceiling under WDDM. Once verified stable with >1.2 GB VRAM headroom in `nvidia-smi`, `batch=16` can be evaluated. |
| **Automatic Mixed Precision (`amp`)** | **`True`** | Enabled by default in Ultralytics CUDA. Utilizes 3rd-gen Ampere Tensor Cores; cuts activation memory by ~50% and speeds up training by ~2.5x. |
| **Dataloader Workers (`workers`)** | **`2`** | Windows uses `spawn` multiprocessing. With only 7.75 GB system RAM, setting workers to 4 or 8 will exhaust RAM and cause heavy swapping. `workers=2` is safe and stable. |
| **Dataset Caching (`cache`)** | **`False` / `disk`** | **NEVER use `cache=True` or `cache='ram'`**. Caching 8,266 images into RAM requires 5–8 GB and will immediately cause system RAM exhaustion. |
| **Optimization Epochs (`epochs`)** | `50` | Matches original baseline configuration. |
| **Optimizer Patience (`patience`)** | `0` | Preserves baseline protocol (no early stopping) to allow final 10 unaugmented epochs. |
| **Evaluation Split** | Dual Evaluation | Score best checkpoint on both `data/yolo/data.yaml` (RDD test) and `data/yolo_citizen/data.yaml` (Citizen test). |

---

## 6. Recommended Installation Commands

To safely configure the GPU environment without disturbing the global Python installation:

### Step 1: Create and Activate Local Virtual Environment
```powershell
cd "c:\Users\nirli\Desktop\Pothole detection\road-hazard"

# Create a clean Python 3.12 virtual environment
python -m venv .venv

# Activate the virtual environment
.\.venv\Scripts\Activate.ps1
```

### Step 2: Install CUDA-Enabled PyTorch & TorchVision
The recommended build for Ampere (sm_86) and Driver 621.24 on Python 3.12 is **CUDA 12.4**:

```powershell
# Install PyTorch and TorchVision with bundled CUDA 12.4 runtime wheels
pip install --upgrade pip
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
```
*(Note: PyTorch wheels bundle `cudart`, `cublas`, `cudnn`, and CUDA runtime libraries internally. A separate system-wide CUDA Toolkit download is NOT required.)*

### Step 3: Install Ultralytics and Project Dependencies
```powershell
pip install ultralytics==8.4.213 onnx onnxruntime opencv-python pytest
```

### Step 4: Verify CUDA Device Recognition
```powershell
python -c "import torch; print('CUDA Available:', torch.cuda.is_available()); print('Device Name:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'None')"
```
*Expected output: `CUDA Available: True`, `Device Name: NVIDIA GeForce RTX 3050 Laptop GPU`.*

---

## 7. Storage & Resource Budgeting

| Item | Space Requirement | Available Space | Status |
| :--- | :---: | :---: | :---: |
| **PyTorch + CUDA Pip Cache** | ~2.5 GB | 165.91 GB | PASS |
| **`.venv` Environment Directory** | ~4.8 GB | 165.91 GB | PASS |
| **Base Weights (`yolo11n.pt`)** | ~6.5 MB | 165.91 GB | PASS |
| **Training Run Artifacts (`runs/`)** | ~400 MB | 165.91 GB | PASS |
| **Dataset on Disk (`data/yolo_combined`)** | ~600 MB (already on disk) | 165.91 GB | PASS |
| **Total New Disk Footprint** | **~7.8 GB** | **165.91 GB** | **PASS (Plenty of Margin)** |

---

## 8. Exact Next Steps for Controlled GPU Training

1. **User Close Background Apps:** Close memory-heavy browser tabs or applications to free up system RAM (bringing available RAM from 0.76 GB up to 3.0+ GB).
2. **Setup Isolated `.venv`:** Execute the installation commands above outside the sandbox to allow network access to `download.pytorch.org`.
3. **Stage Starting Checkpoint:** Acquire the standard `yolo11n.pt` base weights (since the original fine-tuned checkpoint was missing from disk).
4. **Dry Run on GPU:** Run a 1-epoch test on a small subset or batch=8 to confirm VRAM stability and zero memory leakage.
5. **Execute Fine-Tuning:** Launch fine-tuning with `batch=8`, `workers=2`, `imgsz=640`, and `amp=True`.
6. **Execute Dual Evaluation:** Run `src/evaluate_dual.py` across both the frozen RDD test set and the isolated citizen test set.
