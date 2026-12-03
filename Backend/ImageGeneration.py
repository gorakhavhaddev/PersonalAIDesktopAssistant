"""Image generation module supporting Hugging Face Inference API with local Pillow fallback."""

from __future__ import annotations

import re
import textwrap
from datetime import datetime
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

from Backend.Config import Config, GENERATED_IMAGES_DIR
from Backend.StateManager import set_image_generation_flag


def _clean_prompt(raw_query: str) -> str:
    cleaned = re.sub(
        r"^(generate|create|draw|make)\s+(an?\s+)?(image|picture|photo|art|wallpaper|illustration)\s+(of|for)?\s*",
        "",
        raw_query.strip(),
        flags=re.IGNORECASE,
    )
    return cleaned.strip() or raw_query.strip()


def _generate_local_concept_card(prompt: str, output_path: Path) -> Path:
    """Create a polished local concept artwork card when no cloud image API key is set."""
    width, height = 768, 512
    img = Image.new("RGB", (width, height), (14, 20, 38))
    draw = ImageDraw.Draw(img)

    # Subtle gradient background
    for y in range(height):
        r = int(14 + (y / height) * 24)
        g = int(20 + (y / height) * 35)
        b = int(38 + (y / height) * 65)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Decorative geometric accent rings
    draw.ellipse([500, -60, 820, 260], outline=(56, 189, 248), width=3)
    draw.ellipse([540, -20, 780, 220], outline=(168, 85, 247), width=2)
    draw.rounded_rectangle([32, 32, width - 32, height - 32], radius=24, outline=(56, 189, 248), width=2)

    font_title = ImageFont.load_default()
    draw.text((60, 68), f"{Config.ASSISTANT_NAME} AI Image Preview (Local Mode)", fill=(56, 189, 248), font=font_title)

    wrapped = textwrap.wrap(f"Prompt: {prompt}", width=58)
    y_cursor = 140
    for line in wrapped[:8]:
        draw.text((60, y_cursor), line, fill=(241, 245, 249), font=font_title)
        y_cursor += 28

    draw.text(
        (60, height - 80),
        "Tip: Add HUGGINGFACE_API_KEY in .env to generate photorealistic AI images.",
        fill=(148, 163, 184),
        font=font_title,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path)
    return output_path


def generate_image(raw_query: str) -> tuple[str, Path | None]:
    """Generate an image from prompt and return (status_message, image_path)."""
    prompt = _clean_prompt(raw_query)
    set_image_generation_flag(prompt, active=True)
    GENERATED_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", prompt[:32]).strip("_") or "image"
    output_path = GENERATED_IMAGES_DIR / f"{safe_slug}_{datetime.now().strftime('%H%M%S')}.png"

    if Config.HUGGINGFACE_API_KEY:
        try:
            api_url = f"https://router.huggingface.co/hf-inference/models/{Config.HUGGINGFACE_IMAGE_MODEL}"
            resp = requests.post(
                api_url,
                headers={"Authorization": f"Bearer {Config.HUGGINGFACE_API_KEY}"},
                json={"inputs": prompt},
                timeout=45,
            )
            resp.raise_for_status()
            output_path.write_bytes(resp.content)
            set_image_generation_flag(prompt, active=False)
            return f"Generated AI image for '{prompt}' and saved to {output_path}.", output_path
        except Exception as exc:
            _generate_local_concept_card(prompt, output_path)
            set_image_generation_flag(prompt, active=False)
            return (
                f"Cloud image API failed ({exc}); generated a local preview card at {output_path}.",
                output_path,
            )

    _generate_local_concept_card(prompt, output_path)
    set_image_generation_flag(prompt, active=False)
    return (
        f"Created a local AI concept card for '{prompt}' at {output_path}. "
        f"(Set HUGGINGFACE_API_KEY in .env for cloud diffusion image generation.)",
        output_path,
    )
