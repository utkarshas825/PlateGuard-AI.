import re
import cv2
import numpy as np
from typing import Tuple, Optional, List
import logging

logger = logging.getLogger(__name__)

# Character ambiguity mapping
CHAR_TO_NUM = {'O': '0', 'I': '1', 'J': '1', 'Z': '2', 'S': '5', 'B': '8', 'G': '6', 'D': '0'}
NUM_TO_CHAR = {'0': 'O', '1': 'I', '2': 'Z', '5': 'S', '8': 'B', '6': 'G'}

class PlateOCREngine:
    def __init__(self, use_gpu: bool = False):
        self._reader = None
        self.use_gpu = use_gpu

    @property
    def reader(self):
        """Lazy loader for EasyOCR to ensure fast startup."""
        if self._reader is None:
            try:
                import easyocr
                logger.info("Initializing EasyOCR reader (en)...")
                self._reader = easyocr.Reader(['en'], gpu=self.use_gpu, verbose=False)
            except Exception as e:
                logger.error(f"Failed to initialize EasyOCR: {e}")
                self._reader = None
        return self._reader

    def preprocess_plate(self, plate_img: np.ndarray) -> np.ndarray:
        """Enhance plate contrast and binarize for OCR."""
        if plate_img is None or plate_img.size == 0:
            return plate_img

        # Resize if plate is too small
        h, w = plate_img.shape[:2]
        if h < 60 or w < 160:
            scale = max(60 / max(h, 1), 160 / max(w, 1))
            plate_img = cv2.resize(plate_img, (0, 0), fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

        if len(plate_img.shape) == 3:
            gray = cv2.cvtColor(plate_img, cv2.COLOR_BGR2GRAY)
        else:
            gray = plate_img

        # Denoise & contrast stretch
        bilateral = cv2.bilateralFilter(gray, 9, 75, 75)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(bilateral)
        return enhanced

    def clean_text(self, text: str) -> str:
        """Strip non-alphanumeric chars and capitalize."""
        return re.sub(r'[^A-Za-z0-9]', '', text).upper()

    def format_indian_plate(self, raw_plate: str) -> str:
        """
        Normalize and fix character substitutions for Indian license plate formats:
        Examples: MH12DE1111, DL3CA1234, KA51MB4321
        """
        raw = self.clean_text(raw_plate)
        if len(raw) < 6:
            return raw

        chars = list(raw)

        # State code (first 2 chars) must be letters
        for i in range(min(2, len(chars))):
            if chars[i] in NUM_TO_CHAR:
                chars[i] = NUM_TO_CHAR[chars[i]]

        # District code (chars 2 to 3 or 4) are numbers
        # Pattern can be DL3C... (1 digit) or DL03C... (2 digits)
        idx = 2
        while idx < min(4, len(chars)) and (chars[idx].isdigit() or chars[idx] in CHAR_TO_NUM):
            if chars[idx] in CHAR_TO_NUM:
                chars[idx] = CHAR_TO_NUM[chars[idx]]
            idx += 1

        # Last 4 characters should be numbers if length allows
        if len(chars) >= 8:
            for j in range(len(chars) - 4, len(chars)):
                if chars[j] in CHAR_TO_NUM:
                    chars[j] = CHAR_TO_NUM[chars[j]]

        return "".join(chars)

    def extract_text(self, plate_img: np.ndarray) -> Tuple[str, float]:
        """
        Perform OCR on plate image.
        Returns: (normalized_plate_text, confidence_score)
        """
        if plate_img is None or plate_img.size == 0 or self.reader is None:
            return "", 0.0

        try:
            processed = self.preprocess_plate(plate_img)
            results = self.reader.readtext(processed, detail=1)
            
            if not results:
                # Retry on raw image
                results = self.reader.readtext(plate_img, detail=1)

            if not results:
                return "", 0.0

            # Sort bounding boxes left-to-right
            results = sorted(results, key=lambda r: r[0][0][0])
            
            combined_text = "".join([r[1] for r in results])
            confidences = [r[2] for r in results]
            avg_conf = float(np.mean(confidences)) if confidences else 0.0

            cleaned = self.format_indian_plate(combined_text)
            return cleaned, round(avg_conf, 3)

        except Exception as e:
            logger.error(f"Error during OCR extraction: {e}")
            return "", 0.0
