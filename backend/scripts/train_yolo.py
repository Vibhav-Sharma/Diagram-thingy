"""
YOLOv8 training script for custom heart component detection.

Usage:
    python scripts/train_yolo.py --data yolo_config/heart_detection.yaml --epochs 100

Prerequisites:
    1. Labeled dataset in YOLO format (images + label txt files)
    2. Update yolo_config/heart_detection.yaml with dataset paths
    3. GPU recommended for training
"""

import argparse
from pathlib import Path


def train(args):
    from ultralytics import YOLO

    # Load base model
    print(f"Loading base model: {args.model}")
    model = YOLO(args.model)

    # Train
    print(f"Starting training: {args.epochs} epochs, img={args.imgsz}, batch={args.batch}")
    results = model.train(
        data=args.data,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        name="heart_detector",
        project="runs/detect",
        exist_ok=True,
        patience=20,
        save=True,
        plots=True,
    )

    # Export best model
    best_path = Path("runs/detect/heart_detector/weights/best.pt")
    if best_path.exists():
        print(f"\n✓ Best model saved: {best_path}")
        print(f"  Copy to: weights/heart_detector.pt")
        print(f"  Set YOLO_USE_CUSTOM_MODEL=true in .env")
    else:
        print("\n✗ Training completed but no best.pt found")

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train YOLOv8 heart detector")
    parser.add_argument("--data", type=str, default="yolo_config/heart_detection.yaml",
                        help="Path to data.yaml")
    parser.add_argument("--model", type=str, default="yolov8n.pt",
                        help="Base model to fine-tune")
    parser.add_argument("--epochs", type=int, default=100, help="Training epochs")
    parser.add_argument("--imgsz", type=int, default=640, help="Image size")
    parser.add_argument("--batch", type=int, default=16, help="Batch size")

    args = parser.parse_args()
    train(args)
