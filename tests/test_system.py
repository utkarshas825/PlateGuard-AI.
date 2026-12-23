import sys
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pytest
from fastapi.testclient import TestClient
from src.core.rule_engine import evaluate_vehicle_compliance
from src.core.database import (
    get_vehicle_by_number, list_vehicles, add_or_update_vehicle, 
    delete_vehicle, get_system_stats, init_db
)
from src.core.ocr_engine import PlateOCREngine
from src.main import app

@pytest.fixture(autouse=True)
def setup_db():
    init_db()

def test_diesel_overaged_rule():
    """Verify 10-year rule on diesel vehicles."""
    vehicle_rec = {
        "vehicle_number": "MH12DE1111",
        "owner_name": "Rahul Verma",
        "vehicle_model": "Mahindra Scorpio",
        "registration_year": 2014,
        "fuel_type": "Diesel"
    }
    # In 2026: 2026 - 2014 = 12 years (> 10 years)
    result = evaluate_vehicle_compliance("MH12DE1111", vehicle_rec, reference_year=2026)
    assert result.status == "Outdated"
    assert result.is_violation is True
    assert result.age == 12
    assert "older than 10 years" in result.reason

def test_diesel_compliant_rule():
    """Verify diesel vehicle <= 10 years is Allowed."""
    vehicle_rec = {
        "vehicle_number": "KA51MB4321",
        "owner_name": "Ananya Hegde",
        "vehicle_model": "Toyota Fortuner",
        "registration_year": 2022,
        "fuel_type": "Diesel"
    }
    # In 2026: 2026 - 2022 = 4 years (<= 10 years)
    result = evaluate_vehicle_compliance("KA51MB4321", vehicle_rec, reference_year=2026)
    assert result.status == "Allowed"
    assert result.is_violation is False
    assert result.age == 4

def test_petrol_overaged_rule():
    """Verify 15-year rule on petrol vehicles."""
    vehicle_rec = {
        "vehicle_number": "DL3CA1234",
        "owner_name": "Amit Sharma",
        "vehicle_model": "Maruti Suzuki Swift",
        "registration_year": 2008,
        "fuel_type": "Petrol"
    }
    # In 2026: 2026 - 2008 = 18 years (> 15 years)
    result = evaluate_vehicle_compliance("DL3CA1234", vehicle_rec, reference_year=2026)
    assert result.status == "Outdated"
    assert result.is_violation is True
    assert result.age == 18
    assert "older than 15 years" in result.reason

def test_electric_vehicle_rule():
    """Verify EV compliance."""
    vehicle_rec = {
        "vehicle_number": "UP16AL9999",
        "owner_name": "Vikram Singh",
        "vehicle_model": "Tata Nexon EV",
        "registration_year": 2021,
        "fuel_type": "Electric"
    }
    result = evaluate_vehicle_compliance("UP16AL9999", vehicle_rec, reference_year=2026)
    assert result.status == "Allowed"
    assert result.is_violation is False

def test_unregistered_vehicle():
    """Verify unregistered vehicle handling."""
    result = evaluate_vehicle_compliance("UNKNOWN999", None, reference_year=2026)
    assert result.status == "UNREGISTERED"
    assert result.is_violation is True

def test_ocr_plate_cleaner():
    """Verify character substitution in Indian license plate normalizer."""
    engine = PlateOCREngine()
    # 'O' in district code should become '0', 'O' in state code should stay 'O' or character
    cleaned = engine.format_indian_plate("DL-03-CA-1234")
    assert cleaned == "DL03CA1234"

def test_database_crud():
    """Verify database CRUD operations."""
    test_plate = "TEST99AA1111"
    add_or_update_vehicle(
        vehicle_number=test_plate,
        owner_name="Test Owner",
        vehicle_model="Test Car",
        registration_year=2020,
        fuel_type="Petrol",
        email="test@example.com"
    )
    rec = get_vehicle_by_number(test_plate)
    assert rec is not None
    assert rec["owner_name"] == "Test Owner"

    # Cleanup
    delete_vehicle(test_plate)
    assert get_vehicle_by_number(test_plate) is None

def test_api_endpoints():
    """Verify FastAPI REST API endpoints."""
    client = TestClient(app)
    
    # Test Stats API
    res = client.get("/api/stats")
    assert res.status_code == 200
    data = res.json()
    assert "total_scans" in data
    assert "registered_vehicles" in data

    # Test Vehicles API
    res = client.get("/api/vehicles")
    assert res.status_code == 200
    v_data = res.json()
    assert "vehicles" in v_data
    assert len(v_data["vehicles"]) > 0

    # Test Detections API
    res = client.get("/api/detections")
    assert res.status_code == 200
    d_data = res.json()
    assert "detections" in d_data
