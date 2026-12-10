"""用 EasyOCR 在本机识别简体中文和英文。"""

from pathlib import Path


class OCREngine:
    def __init__(self, *, download_enabled=False):
        import easyocr

        self.reader = easyocr.Reader(
            ["ch_sim", "en"], gpu=False, verbose=False, download_enabled=download_enabled
        )

    def recognize(self, image_path):
        import numpy as np
        from PIL import Image

        if not Path(image_path).is_file():
            return ""

        with Image.open(image_path) as image:
            pixels = np.array(image.convert("RGB"))
        return "\n".join(self.reader.readtext(pixels, detail=0))
