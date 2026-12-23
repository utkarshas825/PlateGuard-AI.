# 🚗 ANPR Sentry: Automated Number Plate Recognition & Overaged Vehicle Enforcement System

An intelligent, real-time traffic surveillance and compliance enforcement system designed to detect license plates, cross-reference state vehicle registration registries (RTO), and automatically flag overaged vehicles violating NGT (National Green Tribunal) and CMVR emission norms.

---

## 📌 Compliance Enforcement Rules
- **Diesel Vehicles:** Maximum permissible age is **10 Years**. Any diesel vehicle older than 10 years is classified as **`OUTDATED / VIOLATION`**.
- **Petrol & CNG Vehicles:** Maximum permissible age is **15 Years**. Any petrol or CNG vehicle older than 15 years is classified as **`OUTDATED / VIOLATION`**.
- **Electric Vehicles (EVs):** Permitted with zero-emission compliance.
- **Unregistered Vehicles:** Vehicles not found in the RTO database are flagged for manual inspection.

---

## 🚀 Running on Localhost

The server is currently running on **`http://127.0.0.1:8000`** (or **`http://localhost:8000`**).

### Interactive Web Dashboard
Open your browser and navigate to:
```
http://localhost:8000
```

### Interactive API Documentation (Swagger UI)
```
http://localhost:8000/docs
```

---

## 🛠️ Architecture & Tech Stack

```
Input Video / Image
       │
       ▼
Ultralytics YOLOv8 (license_plate_detector.pt)
       │ (Bounding Box Coordinates)
       ▼
Plate Image Normalization (CLAHE, Bilateral Filter)
       │
       ▼
EasyOCR Character Extraction + Regex Normalization
       │ (Formatted Plate String)
       ▼
SQLite Database (vehicles_db lookup)
       │
       ▼
NGT Compliance Engine (10y Diesel / 15y Petrol)
       │
       ├─► Live Web Dashboard (WebSocket / MJPEG / REST)
       ├─► Audit Logging (detections & history_detections tables)
       └─► Evidence Capture (saved_images/frames & saved_images/plates)
```

- **Backend:** FastAPI (Python 3.9+) with asynchronous request handling.
- **Object Detection:** Ultralytics YOLOv8 (`license_plate_detector.pt`).
- **OCR:** EasyOCR with bilateral filtering and Indian vehicle plate regex cleansing.
- **Database:** SQLite3 (`vehicle_system.db`) with WAL (Write-Ahead Logging) mode.
- **Frontend:** Vanilla HTML5, Modern CSS (Glassmorphism dark theme), Vanilla JavaScript.
- **Testing:** pytest & HTTPX test client.

---

## 📁 Project Structure

```
VECHILE PROJECT/
├── license_plate_detector.pt     # Pre-trained YOLOv8 license plate detector
├── vehicle_system.db             # SQLite database (RTO registry, logs, users)
├── vehicle_system.db.bak         # SQLite database backup
├── saved_images/                 # Evidence storage directory
│   ├── frames/                   # Full vehicle frame captures
│   └── plates/                   # Cropped license plate images
├── system_logs/                  # System and audit error logs
├── src/
│   ├── config.py                 # Paths, constants, age limits (10y/15y)
│   ├── main.py                   # FastAPI app entry point & static mounting
│   ├── core/
│   │   ├── database.py           # SQLite connection pool & queries
│   │   ├── detector.py           # YOLOv8 inference & visual bounding box drawer
│   │   ├── ocr_engine.py         # EasyOCR & Indian plate normalizer
│   │   └── rule_engine.py        # 10/15-year compliance logic
│   ├── api/
│   │   └── routes.py             # REST API routes (/stats, /vehicles, /scan-image)
│   └── services/
│       └── video_pipeline.py     # End-to-end stream & image processor
├── static/                       # Web Dashboard
│   ├── index.html                # Responsive operations center UI
│   ├── css/styles.css            # Dark mode glassmorphic UI
│   └── js/app.js                 # Real-time state & streaming controls
├── tests/
│   └── test_system.py            # Automated pytest test suite
└── requirements.txt              # Pinned dependencies
```

---

## 🧪 Running Automated Tests

To run the complete automated test suite:
```bash
PYTHONPATH=. ./.venv/bin/pytest tests/test_system.py -v
```

---

## 🔌 API Summary

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Operational Control Room Dashboard |
| `GET` | `/docs` | Interactive Swagger API documentation |
| `GET` | `/api/stats` | Real-time counts (total scans, violations, allowed, unregistered) |
| `GET` | `/api/vehicles` | Search and list RTO registry vehicles |
| `POST`| `/api/vehicles` | Register a new vehicle into RTO database |
| `DELETE`| `/api/vehicles/{plate}` | Delete a vehicle record |
| `GET` | `/api/detections` | Fetch recent detections with status filter |
| `POST`| `/api/scan-image` | Upload image for plate detection, OCR, and compliance check |
| `GET` | `/api/stream` | Live MJPEG camera video feed |
