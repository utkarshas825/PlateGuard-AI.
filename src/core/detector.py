from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
import cv2
import numpy as np
from ultralytics import YOLO
import logging
from src.config import MODEL_PATH

logger = logging.getLogger(__name__)

class PlateDetector:
    def __init__(self, model_path: Optional[Path] = None):
        path = model_path or MODEL_PATH
        if not path.exists():
            raise FileNotFoundError(f"Model file not found at: {path}")
        logger.info(f"Loading YOLOv8 model from {path}...")
        self.model = YOLO(str(path))

    def detect(self, image: np.ndarray, conf_threshold: float = 0.35) -> List[Dict[str, Any]]:
        """
        Run inference on an image array (BGR format).
        Returns list of detections with box coordinates and confidence.
        """
        if image is None or image.size == 0:
            return []

        results = self.model(image, conf=conf_threshold, verbose=False)
        detections = []

        for r in results:
            boxes = r.boxes
            for box in boxes:
                coords = box.xyxy[0].cpu().numpy().astype(int)
                x1, y1, x2, y2 = coords
                conf = float(box.conf[0].cpu().numpy())
                cls_id = int(box.cls[0].cpu().numpy())

                # Boundary clamping
                h, w = image.shape[:2]
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(w, x2), min(h, y2)

                # Ignore degenerate boxes
                if (x2 - x1) < 15 or (y2 - y1) < 10:
                    continue

                cropped_plate = image[y1:y2, x1:x2].copy()

                detections.append({
                    "box": (int(x1), int(y1), int(x2), int(y2)),
                    "confidence": round(conf, 3),
                    "class_id": cls_id,
                    "crop": cropped_plate
                })

        return detections

    @staticmethod
    def draw_annotation(image: np.ndarray, box: Tuple[int, int, int, int], 
                        plate_text: str, status: str, subtext: str = "") -> np.ndarray:
        """
        Draw sleek, high-visibility bounding box and metadata pill.
        """
        x1, y1, x2, y2 = box
        annotated = image.copy()

        # Color mapping: Green for Allowed, Red for Outdated, Amber/Yellow for Unregistered
        status_upper = status.upper()
        if "OUTDATED" in status_upper:
            color = (40, 40, 230)  # Bright Red (BGR)
            badge_text = "OUTDATED / VIOLATION"
        elif "ALLOWED" in status_upper:
            color = (40, 200, 60)  # Vibrant Emerald Green
            badge_text = "ALLOWED / COMPLIANT"
        else:
            color = (0, 180, 255)  # Amber / Orange
            badge_text = "UNREGISTERED"

        # Bounding box
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 3)

        # Header label pill
        label = f"{plate_text or 'PLATE'} | {badge_text}"
        font = cv2.FONT_HERSHEY_SIMPLEX
        scale = 0.65
        thickness = 2
        (tw, th), baseline = cv2.getTextSize(label, font, scale, thickness)

        pill_y1 = max(0, y1 - th - 12)
        pill_y2 = y1
        pill_x2 = min(annotated.shape[1], x1 + tw + 16)

        cv2.rectangle(annotated, (x1, pill_y1), (pill_x2, pill_y2), color, -1)
        cv2.putText(annotated, label, (x1 + 8, pill_y2 - 6), font, scale, (255, 255, 255), thickness, cv2.LINE_AA)

        if subtext:
            (stw, sth), _ = cv2.getTextSize(subtext, font, 0.45, 1)
            cv2.rectangle(annotated, (x1, y2), (min(annotated.shape[1], x1 + stw + 12), y2 + sth + 10), (20, 20, 20), -1)
            cv2.putText(annotated, subtext, (x1 + 6, y2 + sth + 4), font, 0.45, (230, 230, 230), 1, cv2.LINE_AA)

        return annotated
