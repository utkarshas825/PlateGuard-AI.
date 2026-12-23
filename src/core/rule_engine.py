from typing import Optional, Dict, Any
from src.config import DIESEL_MAX_AGE_YEARS, PETROL_MAX_AGE_YEARS, get_current_year

class ComplianceResult:
    def __init__(self, vehicle_number: str, is_registered: bool, owner_name: Optional[str] = None,
                 vehicle_model: Optional[str] = None, registration_year: Optional[int] = None,
                 fuel_type: Optional[str] = None, age: Optional[int] = None,
                 status: str = "ALLOWED", reason: str = "", is_violation: bool = False):
        self.vehicle_number = vehicle_number
        self.is_registered = is_registered
        self.owner_name = owner_name
        self.vehicle_model = vehicle_model
        self.registration_year = registration_year
        self.fuel_type = fuel_type
        self.age = age
        self.status = status
        self.reason = reason
        self.is_violation = is_violation

    def to_dict(self) -> Dict[str, Any]:
        return {
            "vehicle_number": self.vehicle_number,
            "is_registered": self.is_registered,
            "owner_name": self.owner_name,
            "vehicle_model": self.vehicle_model,
            "registration_year": self.registration_year,
            "fuel_type": self.fuel_type,
            "age": self.age,
            "status": self.status,
            "reason": self.reason,
            "is_violation": self.is_violation
        }

def evaluate_vehicle_compliance(plate_number: str, vehicle_record: Optional[Dict[str, Any]], 
                                reference_year: Optional[int] = None) -> ComplianceResult:
    """
    Evaluate NGT and Central Motor Vehicle Rules compliance for a given vehicle plate.
    - Diesel vehicles older than 10 years are Outdated.
    - Petrol/CNG vehicles older than 15 years are Outdated.
    - Electric vehicles are permitted.
    """
    clean_plate = "".join(plate_number.split()).upper()
    current_year = reference_year or get_current_year()

    if not vehicle_record:
        return ComplianceResult(
            vehicle_number=clean_plate,
            is_registered=False,
            status="UNREGISTERED",
            reason="Plate not registered in official RTO database",
            is_violation=True
        )

    reg_year = int(vehicle_record.get("registration_year", current_year))
    fuel_raw = str(vehicle_record.get("fuel_type", "")).strip()
    fuel = fuel_raw.lower()
    owner = vehicle_record.get("owner_name", "Unknown")
    model = vehicle_record.get("vehicle_model", "Unknown")

    age = max(0, current_year - reg_year)

    if "diesel" in fuel:
        if age > DIESEL_MAX_AGE_YEARS:
            return ComplianceResult(
                vehicle_number=clean_plate,
                is_registered=True,
                owner_name=owner,
                vehicle_model=model,
                registration_year=reg_year,
                fuel_type=fuel_raw,
                age=age,
                status="Outdated",
                reason=f"Diesel vehicle older than {DIESEL_MAX_AGE_YEARS} years ({age} years)",
                is_violation=True
            )
        else:
            return ComplianceResult(
                vehicle_number=clean_plate,
                is_registered=True,
                owner_name=owner,
                vehicle_model=model,
                registration_year=reg_year,
                fuel_type=fuel_raw,
                age=age,
                status="Allowed",
                reason=f"Compliant Diesel vehicle ({age} years <= {DIESEL_MAX_AGE_YEARS} years)",
                is_violation=False
            )

    elif any(f in fuel for f in ["petrol", "cng", "lpg"]):
        if age > PETROL_MAX_AGE_YEARS:
            return ComplianceResult(
                vehicle_number=clean_plate,
                is_registered=True,
                owner_name=owner,
                vehicle_model=model,
                registration_year=reg_year,
                fuel_type=fuel_raw,
                age=age,
                status="Outdated",
                reason=f"Petrol/CNG older than {PETROL_MAX_AGE_YEARS} years ({age} years)",
                is_violation=True
            )
        else:
            return ComplianceResult(
                vehicle_number=clean_plate,
                is_registered=True,
                owner_name=owner,
                vehicle_model=model,
                registration_year=reg_year,
                fuel_type=fuel_raw,
                age=age,
                status="Allowed",
                reason=f"Compliant Petrol/CNG vehicle ({age} years <= {PETROL_MAX_AGE_YEARS} years)",
                is_violation=False
            )

    elif any(f in fuel for f in ["electric", "ev"]):
        return ComplianceResult(
            vehicle_number=clean_plate,
            is_registered=True,
            owner_name=owner,
            vehicle_model=model,
            registration_year=reg_year,
            fuel_type=fuel_raw,
            age=age,
            status="Allowed",
            reason=f"Zero-emission Electric Vehicle ({age} years)",
            is_violation=False
        )

    else:
        # Default policy: 15 years lifespan
        if age > 15:
            return ComplianceResult(
                vehicle_number=clean_plate,
                is_registered=True,
                owner_name=owner,
                vehicle_model=model,
                registration_year=reg_year,
                fuel_type=fuel_raw,
                age=age,
                status="Outdated",
                reason=f"Vehicle exceeds 15 years lifespan ({age} years)",
                is_violation=True
            )
        return ComplianceResult(
            vehicle_number=clean_plate,
            is_registered=True,
            owner_name=owner,
            vehicle_model=model,
            registration_year=reg_year,
            fuel_type=fuel_raw,
            age=age,
            status="Allowed",
            reason=f"Vehicle within permissible lifespan ({age} years)",
            is_violation=False
        )
