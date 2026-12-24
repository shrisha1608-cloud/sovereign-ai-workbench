import pytesseract
from PIL import Image

class OCRUnavailableError(RuntimeError):
    """The local Tesseract engine is not installed or not on PATH."""

class OCRService:
    @staticmethod
    def extract_text(image: Image.Image) -> str:
        """Read text from an image with local Tesseract. Never invents text."""
        try:
            return pytesseract.image_to_string(image).strip()
        except pytesseract.TesseractNotFoundError as e:
            raise OCRUnavailableError("Text recognition (Tesseract) is not installed on the server.") from e
