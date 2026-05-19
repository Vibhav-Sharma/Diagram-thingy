# Setup Instructions

## Prerequisites

- **Python** 3.10+ (3.11 recommended)
- **Node.js** 18+ and npm
- **Git**
- **GPU** (optional but recommended for YOLO and VLM)

---

## Backend Setup

### 1. Create virtual environment

```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

> **Note:** PaddlePaddle installation may vary by platform.
> - CPU: `pip install paddlepaddle`
> - GPU (CUDA 11.8): `pip install paddlepaddle-gpu`
> See: https://www.paddlepaddle.org.cn/install/quick

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env with your settings
```

Key settings to review:
- `DATABASE_URL` — SQLite works out of the box
- `OCR_USE_GPU` — Set to `true` if you have a CUDA GPU
- `VLM_ENABLED` — Set to `true` to enable Qwen2.5-VL verification
- `VLM_API_KEY` — Required if using API-based VLM

### 4. Start the backend

```bash
uvicorn app.main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`.
Swagger docs at `http://localhost:8000/docs`.

### 5. Verify

```bash
curl http://localhost:8000/api/v1/health
```

---

## Frontend Setup

### 1. Install dependencies

```bash
cd frontend
npm install
```

### 2. Start dev server

```bash
npm run dev
```

The frontend will be at `http://localhost:5173`.
API calls are proxied to `http://localhost:8000`.

---

## Running Tests

```bash
cd backend
python -m pytest tests/ -v
```

---

## Custom YOLO Model Training (Optional)

1. Prepare a labeled dataset (use Roboflow or CVAT for annotation)
2. Update `yolo_config/heart_detection.yaml` with dataset paths
3. Run training:

```bash
cd backend
python scripts/train_yolo.py --epochs 100 --batch 16
```

4. Copy the best model:

```bash
cp runs/detect/heart_detector/weights/best.pt weights/heart_detector.pt
```

5. Update `.env`:

```
YOLO_USE_CUSTOM_MODEL=true
YOLO_CUSTOM_MODEL_PATH=weights/heart_detector.pt
```

---

## Synthetic Data Generation (Optional)

```bash
cd backend
python scripts/generate_synthetic.py \
  --input data/raw_diagrams \
  --output data/augmented \
  --count 5
```
