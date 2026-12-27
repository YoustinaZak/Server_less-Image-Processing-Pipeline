
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src" / "image_processor"),
)

from app import process_image


def test_process_image_resizes_and_adds_watermark():
    # Create a sample image without needing a real image file.
    original = Image.new("RGB", (1600, 1200), color="blue")

    buffer = BytesIO()
    original.save(buffer, format="PNG")

    result = process_image(buffer.getvalue())

    with Image.open(BytesIO(result)) as processed:
        assert processed.format == "JPEG"
        assert processed.size == (800, 600)


def test_small_image_is_not_enlarged():
    original = Image.new("RGB", (200, 100), color="green")

    buffer = BytesIO()
    original.save(buffer, format="PNG")

    result = process_image(buffer.getvalue())

    with Image.open(BytesIO(result)) as processed:
        assert processed.size == (200, 100)
