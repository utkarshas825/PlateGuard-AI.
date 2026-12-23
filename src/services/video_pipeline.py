import time
import uuid
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Generator
import cv2
import numpy as np
import logging

from src.config import SAVED_FRAMES_DIR, SAVED_PLATES_DIR
from src.core.detector import PlateDetector
from src.core.ocr_engine import PlateOCREngine
from src.core.rule_engine import evaluate_vehicle_compliance, ComplianceResult
from src.core.database import get_vehicle_by_number, record_detection

logger = logging.getLogger(__name__)

class DetectionPipeline:
    def __init__(self, detector: Optional[PlateDetector] = None, ocr_engine: Optional[PlateOCREngine] = None):
        self.detector = detector or PlateDetector()
        self.ocr_engine = ocr_engine or PlateOCREngine()
        # Cooldown map: plate_number -> last_logged_timestamp (seconds)
        self._logged_cache: Dict[str, float] = {}
        self.cooldown_seconds: float = 8.0

    def process_image(self, image_bgr: np.ndarray, save_to_db: bool = True) -> Dict[str, Any]:
        """
        Process a single image frame:
        1. Run YOLOv8 plate detector.
        2. Run OCR on cropped plate(s).
        3. Query RTO vehicle database.
        4. Apply compliance rules.
        5. Save artifacts and log detection to database if applicable.
        6. Return annotated image and metadata.
        """
        if image_bgr is None or image_bgr.size == 0:
            return {"success": False, "error": "Invalid image"}

        h, w = image_bgr.shape[:2]
        plate_detections = self.detector.detect(image_bgr)
        annotated_image = image_bgr.copy()
        results: List[Dict[str, Any]] = []

        now = time.time()

        for det in plate_detections:
            box = det["box"]
            crop = det["crop"]
            plate_raw, ocr_conf = self.ocr_engine.extract_text(crop)

            if not plate_raw:
                # Detected bounding box, but unable to read text
                annotated_image = self.detector.draw_annotation(
                    annotated_image, box, "DETECTED", "UNKNOWN", "Unable to read characters"
                )
                continue

            # Look up vehicle in database
            vehicle_rec = get_vehicle_by_number(plate_raw)
            compliance: ComplianceResult = evaluate_vehicle_compliance(plate_raw, vehicle_rec)
            comp_dict = compliance.to_dict()
            comp_dict["ocr_confidence"] = ocr_conf
            comp_dict["box"] = box

            # Save plate crop and full frame if logging
            plate_filename = ""
            frame_filename = ""

            should_log = save_to_db and (
                plate_raw not in self._logged_cache or (now - self._logged_cache[plate_raw]) > self.cooldown_seconds
            )

            if should_log:
                uid = uuid.uuid4().hex[:8]
                plate_filename = f"plate_{plate_raw}_{uid}.jpg"
                frame_filename = f"frame_{plate_raw}_{uid}.jpg"

                plate_path = SAVED_PLATES_DIR / plate_filename
                frame_path = SAVED_FRAMES_DIR / frame_filename

                cv2.imwrite(str(plate_path), crop)
                cv2.imwrite(str(frame_path), image_bgr)

                # Record in database
                detection_id = record_detection(
                    vehicle_number=compliance.vehicle_number,
                    owner_name=compliance.owner_name,
                    vehicle_model=compliance.vehicle_model,
                    registration_year=compliance.registration_year,
                    fuel_type=compliance.fuel_type,
                    age=compliance.age,
                    status=compliance.status,
                    reason=compliance.reason,
                    image_path=f"/saved_images/frames/{frame_filename}",
                    cropped_plate_path=f"/saved_images/plates/{plate_filename}"
                )
                comp_dict["detection_id"] = detection_id
                self._logged_cache[plate_raw] = now
                logger.info(f"Recorded detection: {compliance.vehicle_number} | {compliance.status} | {compliance.reason}")

            # Draw sleek visual overlay
            subtext = f"{compliance.vehicle_model or ''} ({compliance.fuel_type or 'Unknown'}) - {compliance.reason}"
            annotated_image = self.detector.draw_annotation(
                annotated_image, box, compliance.vehicle_number, compliance.status, subtext[:55]
            )

            results.append(comp_dict)

        return {
            "success": True,
            "plates_found": len(results),
            "detections": results,
            "annotated_image": annotated_image
        }

    def generate_mjpeg_stream(self, video_source: Any = 0) -> Generator[bytes, None, None]:
        """
        Stream annotated frames as MJPEG multipart for browser video display.
        Video source can be device index (0 for webcam), RTSP stream, or video file path.
        """
        cap = cv2.VideoCapture(video_source)
        if not cap.isOpened():
            logger.error(f"Cannot open video source: {video_source}")
            return

        frame_interval = 0.04  # ~25 FPS max
        try:
            while cap.isOpened():
                start_time = time.time()
                ret, frame = cap.read()
                if not ret:
                    break

                res = self.process_image(frame, save_to_db=True)
                out_frame = res["annotated_image"]

                # Encode to JPEG
                _, buffer = cv2.imencode(".jpg", out_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
                frame_bytes = buffer.tobytes()

                yield (b"--frame\r\n"
                       b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n")

                elapsed = time.time() - start_time
                if elapsed < frame_interval:
                    time.sleep(frame_interval - elapsed)
        finally:
            cap.release()
