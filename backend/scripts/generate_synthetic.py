"""
Synthetic data augmentation for training.

Generates augmented versions of diagram images using:
- Random rotation
- Gaussian noise
- Blur
- Perspective transforms
- Brightness/contrast variation

Usage:
    python scripts/generate_synthetic.py --input data/raw_diagrams --output data/augmented --count 5
"""

import argparse
import random
from pathlib import Path

import cv2
import numpy as np


def add_gaussian_noise(image, mean=0, sigma=25):
    """Add Gaussian noise to simulate scan artifacts."""
    noise = np.random.normal(mean, sigma, image.shape).astype(np.uint8)
    noisy = cv2.add(image, noise)
    return noisy


def add_rotation(image, max_angle=10):
    """Apply random rotation to simulate tilted scans."""
    angle = random.uniform(-max_angle, max_angle)
    h, w = image.shape[:2]
    center = (w // 2, h // 2)
    matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    return cv2.warpAffine(image, matrix, (w, h), borderMode=cv2.BORDER_REPLICATE)


def add_blur(image, kernel_range=(3, 7)):
    """Apply random Gaussian blur."""
    k = random.choice(range(kernel_range[0], kernel_range[1] + 1, 2))
    return cv2.GaussianBlur(image, (k, k), 0)


def adjust_brightness_contrast(image, alpha_range=(0.7, 1.3), beta_range=(-30, 30)):
    """Randomly adjust brightness and contrast."""
    alpha = random.uniform(*alpha_range)
    beta = random.uniform(*beta_range)
    return cv2.convertScaleAbs(image, alpha=alpha, beta=beta)


def perspective_transform(image, magnitude=20):
    """Apply random perspective transform to simulate camera angle."""
    h, w = image.shape[:2]
    pts1 = np.float32([[0, 0], [w, 0], [0, h], [w, h]])
    pts2 = np.float32([
        [random.randint(0, magnitude), random.randint(0, magnitude)],
        [w - random.randint(0, magnitude), random.randint(0, magnitude)],
        [random.randint(0, magnitude), h - random.randint(0, magnitude)],
        [w - random.randint(0, magnitude), h - random.randint(0, magnitude)],
    ])
    matrix = cv2.getPerspectiveTransform(pts1, pts2)
    return cv2.warpPerspective(image, matrix, (w, h), borderMode=cv2.BORDER_REPLICATE)


def augment_image(image):
    """Apply a random combination of augmentations."""
    augmentations = [
        (add_gaussian_noise, 0.6),
        (add_rotation, 0.7),
        (add_blur, 0.4),
        (adjust_brightness_contrast, 0.6),
        (perspective_transform, 0.3),
    ]

    result = image.copy()
    for func, probability in augmentations:
        if random.random() < probability:
            result = func(result)

    return result


def generate(input_dir, output_dir, count_per_image):
    """Generate augmented images."""
    input_path = Path(input_dir)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    image_files = list(input_path.glob("*.jpg")) + \
                  list(input_path.glob("*.jpeg")) + \
                  list(input_path.glob("*.png"))

    if not image_files:
        print(f"No images found in {input_dir}")
        return

    total = 0
    for img_file in image_files:
        image = cv2.imread(str(img_file))
        if image is None:
            continue

        stem = img_file.stem
        for i in range(count_per_image):
            augmented = augment_image(image)
            out_name = f"{stem}_aug_{i:03d}.jpg"
            cv2.imwrite(str(output_path / out_name), augmented)
            total += 1

    print(f"Generated {total} augmented images in {output_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate synthetic training data")
    parser.add_argument("--input", type=str, required=True, help="Input image directory")
    parser.add_argument("--output", type=str, required=True, help="Output directory")
    parser.add_argument("--count", type=int, default=5, help="Augmentations per image")
    args = parser.parse_args()
    generate(args.input, args.output, args.count)
