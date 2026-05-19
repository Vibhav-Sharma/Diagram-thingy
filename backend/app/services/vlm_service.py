"""
Optional Qwen2.5-VL vision-language model service.

Used as a verification layer to cross-reference deterministic
pipeline results. Feature-flagged via VLM_ENABLED config.

Supports:
- Local vLLM endpoint
- Third-party API (OpenRouter, Fireworks, etc.)
"""

from __future__ import annotations
import json
import base64
from pathlib import Path
from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

VLM_PROMPT = """You are an expert biology teacher evaluating a student's handwritten human heart diagram.

Analyze this image and return a JSON object with:
1. "detected_labels": list of anatomical labels you can read in the diagram
2. "spatial_layout": describe the spatial arrangement (what's on left, right, top, bottom)
3. "blood_flow_arrows": list of connections you can infer from arrows ({"from": "X", "to": "Y"})
4. "structural_issues": list of any structural problems you notice
5. "confidence": your overall confidence in the analysis (0.0 to 1.0)

Return ONLY valid JSON, no other text."""


class VLMService:
    """Qwen2.5-VL multimodal reasoning service (optional)."""

    def __init__(self):
        self._settings = get_settings()

    @property
    def is_enabled(self) -> bool:
        return self._settings.vlm_enabled

    async def analyze_diagram(self, image_path: str) -> dict | None:
        """
        Send image to VLM for analysis.

        Args:
            image_path: Path to the diagram image.

        Returns:
            Parsed JSON response from VLM, or None on failure.
        """
        if not self.is_enabled:
            logger.debug("VLM service is disabled")
            return None

        try:
            import httpx

            # Encode image as base64
            image_data = Path(image_path).read_bytes()
            b64_image = base64.b64encode(image_data).decode("utf-8")

            # Determine file type
            suffix = Path(image_path).suffix.lower()
            mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                        ".png": "image/png", ".webp": "image/webp"}
            mime_type = mime_map.get(suffix, "image/jpeg")

            # Build request
            if self._settings.vlm_provider == "local":
                endpoint = f"{self._settings.vlm_local_endpoint}/chat/completions"
                headers = {"Content-Type": "application/json"}
            else:
                endpoint = f"{self._settings.vlm_api_endpoint}/chat/completions"
                headers = {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self._settings.vlm_api_key}",
                }

            payload = {
                "model": self._settings.vlm_model_name,
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {
                            "url": f"data:{mime_type};base64,{b64_image}"}},
                        {"type": "text", "text": VLM_PROMPT},
                    ],
                }],
                "max_tokens": 1024,
                "temperature": 0.1,
            }

            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(endpoint, json=payload, headers=headers)
                response.raise_for_status()
                result = response.json()

            # Extract content from OpenAI-compatible response
            content = result["choices"][0]["message"]["content"]
            # Try to parse JSON from the response
            # Handle markdown code blocks
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]

            parsed = json.loads(content.strip())
            logger.info(f"VLM analysis complete: {len(parsed.get('detected_labels', []))} labels")
            return parsed

        except Exception as e:
            logger.warning(f"VLM analysis failed (non-critical): {e}")
            return None
