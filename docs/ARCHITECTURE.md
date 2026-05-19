# Architecture

## System Overview

DiagramIQ is a modular, pipeline-based system for evaluating handwritten biology diagrams. It converts visual diagram information into structured graph representations, then compares against teacher-defined answer schemas.

## Pipeline Architecture

```
┌─────────────┐     ┌─────────────────┐     ┌──────────────────┐
│   Upload     │────▶│  Preprocessor   │────▶│    OCR Service    │
│  (FastAPI)   │     │   (OpenCV)      │     │   (PaddleOCR)     │
└─────────────┘     └─────────────────┘     └──────────────────┘
                           │                         │
                           │                         ▼
                    ┌──────▼──────────┐     ┌──────────────────┐
                    │ Contour Service  │     │ Detector Service  │
                    │   (OpenCV)       │     │   (YOLOv8)        │
                    └─────────────────┘     └──────────────────┘
                           │                         │
                           └─────────┬───────────────┘
                                     ▼
                            ┌─────────────────┐
                            │  Diagram Parser  │
                            │ (Graph Builder)  │
                            └─────────────────┘
                                     │
                           ┌─────────▼─────────┐
                           │  VLM Service       │ (optional)
                           │  (Qwen2.5-VL)      │
                           └─────────┬─────────┘
                                     ▼
                            ┌─────────────────┐
                            │ Schema Comparator│
                            └─────────────────┘
                                     │
                            ┌────────▼────────┐
                            │ Scoring Engine   │
                            └─────────────────┘
                                     │
                            ┌────────▼────────┐
                            │ Feedback Gen     │
                            └─────────────────┘
                                     │
                                     ▼
                             EvaluationResponse
```

## Key Design Decisions

### Graph-Based Comparison (not pixel comparison)
Diagrams are converted to `DiagramGraph` objects with nodes (labeled components) and connections (arrows/flow). This enables:
- Robust comparison regardless of drawing style
- Partial credit for correct labels in wrong positions
- Explainable scoring via component-level breakdown

### Multi-Source Fusion
Three detection sources are fused in the Diagram Parser:
1. **PaddleOCR** — reads handwritten text labels
2. **YOLOv8** — detects visual components (chambers, vessels)
3. **OpenCV** — detects arrows and structural shapes

When sources agree, confidence is boosted. When they conflict, higher-confidence detections win.

### Additive Scoring
Scoring is purely additive (no negative marks). Students earn points for:
- Correct labels (full weight)
- Misplaced labels (50% weight)
- Correct blood flow arrows
- Structural correctness checks

### Extensible Schema System
Answer schemas are JSON files in `backend/answer_schemas/`. Adding a new diagram type (e.g., circuit diagram) requires:
1. New JSON schema file
2. Updated OCR term dictionary
3. Updated YOLO classes (if using custom detection)

No code changes to the comparison or scoring engines.

## Extension Points

| Feature | What to Modify |
|---------|---------------|
| New diagram type | Add JSON schema + OCR terms |
| New AI model | Add new service in `services/` |
| Authentication | Add middleware in `app/main.py` |
| Teacher dashboard | New React routes + API endpoints |
| Cloud deployment | Add Dockerfile + docker-compose |
