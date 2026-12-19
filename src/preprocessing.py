"""Decode local screenshots safely. No paths or network connections from input."""
from io import BytesIO
import numpy as np
from PIL import Image, ImageOps

SIZE = 224
MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 16_000_000


def decode_screenshot(raw: bytes) -> Image.Image:
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Choose a non-empty PNG or JPEG up to 10 MB.")
    try:
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG"]) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ValueError("Image exceeds the 16 megapixel limit.")
            if getattr(image, "is_animated", False):
                raise ValueError("Please use a single still screenshot.")
            image.load()
            return ImageOps.exif_transpose(image).convert("RGB")
    except (OSError, SyntaxError, Image.DecompressionBombError, OverflowError) as exc:
        raise ValueError("Cannot read this image. Choose an intact PNG or JPEG.") from exc


def resize(image: Image.Image) -> np.ndarray:
    return np.asarray(image.resize((SIZE, SIZE), Image.Resampling.BILINEAR), dtype=np.uint8)


def model_input(pixels: np.ndarray) -> np.ndarray:
    """MobileNetV2 expects [-1, 1]. Apply this once, after resizing."""
    return pixels.astype(np.float32) / 127.5 - 1.0
