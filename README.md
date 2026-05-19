# DiagramIQ — AI-Powered Handwritten Diagram Evaluation System

> A research-grade multimodal pipeline for automatically evaluating handwritten biology diagrams. Currently supports **human heart** diagram assessment with weighted partial scoring and explainable feedback.

## Overview

DiagramIQ converts student-drawn diagrams into structured graph representations, compares them against a teacher-defined answer schema, and produces detailed scores with feedback — no raw image comparison.

### Pipeline

```
Image Upload → Preprocessing → OCR + Object Detection + Contour Analysis
    → Diagram Graph → Schema Comparison → Weighted Scoring → Feedback
```

### Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React, TailwindCSS, Vite |
| Backend | FastAPI, Python 3.10+ |
| OCR | PaddleOCR |
| Detection | YOLOv8 (Ultralytics) |
| Vision | OpenCV |
| Reasoning | Qwen2.5-VL (optional) |
| Database | SQLite (dev) / PostgreSQL (prod) |

## Quick Start

```bash
# Backend
cd backend
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

See [docs/SETUP.md](docs/SETUP.md) for detailed instructions.

## Project Structure

```
├── backend/           # FastAPI + AI pipeline
│   ├── app/
│   │   ├── api/       # Route handlers
│   │   ├── services/  # AI services (modular pipeline)
│   │   ├── schemas/   # Pydantic models
│   │   ├── models/    # DB models
│   │   └── config.py  # Settings
│   ├── answer_schemas/ # Ground truth JSON schemas
│   └── scripts/       # Training & data generation
├── frontend/          # React upload + results UI
└── docs/              # Architecture & setup docs
```

## Supported Diagrams

- ✅ Human Heart (Phase 1)
- 🔜 Circuits, UML, DFD, Chemistry structures (future)

## License

MIT