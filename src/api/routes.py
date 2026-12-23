import base64
import cv2
import numpy as np
from fastapi import APIRouter, File, UploadFile, Query, HTTPException, Form
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any

from src.core.database import (
    list_vehicles, add_or_update_vehicle, delete_vehicle,
    get_recent_detections, get_system_stats, verify_user
)
from src.services.video_pipeline import DetectionPipeline

router = APIRouter(prefix="/api", tags=["Vehicle System"])

# Lazy pipeline singleton
_pipeline: Optional[DetectionPipeline] = None

def get_pipeline() -> DetectionPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = DetectionPipeline()
    return _pipeline

class VehicleInput(BaseModel):
    vehicle_number: str
    owner_name: str
    vehicle_model: str
    registration_year: int
    fuel_type: str
    email: Optional[str] = ""

class LoginInput(BaseModel):
    username: str
    password: str

@router.get("/stats")
def fetch_stats():
    """Retrieve operational dashboard metrics."""
    return get_system_stats()

@router.get("/vehicles")
def get_vehicles(search: str = Query("", description="Search term for number/owner/model"),
                 limit: int = Query(100, ge=1, le=500),
                 offset: int = Query(0, ge=0)):
    """List RTO registered vehicles."""
    vehicles = list_vehicles(limit=limit, offset=offset, search=search)
    return {"count": len(vehicles), "vehicles": vehicles}

@router.post("/vehicles")
def register_vehicle(item: VehicleInput):
    """Add or update an RTO vehicle registry entry."""
    success = add_or_update_vehicle(
        vehicle_number=item.vehicle_number,
        owner_name=item.owner_name,
        vehicle_model=item.vehicle_model,
        registration_year=item.registration_year,
        fuel_type=item.fuel_type,
        email=item.email or ""
    )
    if not success:
        raise HTTPException(status_code=400, detail="Failed to register vehicle")
    return {"success": True, "message": f"Vehicle {item.vehicle_number} registered successfully"}

@router.delete("/vehicles/{vehicle_number}")
def remove_vehicle(vehicle_number: str):
    """Delete a vehicle from the registry."""
    deleted = delete_vehicle(vehicle_number)
    if not deleted:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return {"success": True, "message": f"Vehicle {vehicle_number} deleted successfully"}

@router.get("/detections")
def fetch_detections(limit: int = Query(50, ge=1, le=200),
                     status: Optional[str] = Query(None, description="Filter by status: OUTDATED, ALLOWED, or ALL")):
    """List recent detection events."""
    records = get_recent_detections(limit=limit, status_filter=status)
    return {"count": len(records), "detections": records}

@router.post("/scan-image")
async def scan_uploaded_image(file: UploadFile = File(...)):
    """
    Process an uploaded vehicle image:
    Detects plates, extracts text, queries RTO database, checks age compliance,
    and returns annotated image and structured findings.
    """
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Uploaded file must be an image.")

    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    image_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if image_bgr is None:
        raise HTTPException(status_code=400, detail="Could not decode image file.")

    pipeline = get_pipeline()
    result = pipeline.process_image(image_bgr, save_to_db=True)

    # Convert annotated image to base64 for easy browser display
    annotated = result["annotated_image"]
    _, buffer = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    b64_image = base64.b64encode(buffer).decode("utf-8")

    return {
        "success": True,
        "plates_found": result["plates_found"],
        "detections": result["detections"],
        "annotated_image_b64": f"data:image/jpeg;base64,{b64_image}"
    }

@router.get("/stream")
def video_feed():
    """
    Live MJPEG camera video stream.
    Opens local webcam (device 0) or returns 503 if camera unavailable.
    """
    pipeline = get_pipeline()
    try:
        return StreamingResponse(
            pipeline.generate_mjpeg_stream(0),
            media_type="multipart/x-mixed-replace; boundary=frame"
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Camera stream unavailable: {e}")

@router.post("/auth/login")
def login(creds: LoginInput):
    """Authenticate administrator or enforcement operator."""
    user = verify_user(creds.username, creds.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return {"success": True, "user": user}
