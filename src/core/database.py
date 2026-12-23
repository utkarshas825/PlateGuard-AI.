import sqlite3
import hashlib
from typing import Optional, List, Dict, Any
from pathlib import Path
from src.config import DB_PATH

def get_db_connection() -> sqlite3.Connection:
    """Create and return a configured SQLite database connection."""
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn

def init_db():
    """Ensure all required tables and default indices exist."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS vehicles_db (
                vehicle_number TEXT PRIMARY KEY,
                owner_name TEXT NOT NULL,
                vehicle_model TEXT NOT NULL,
                registration_year INTEGER NOT NULL,
                fuel_type TEXT NOT NULL,
                email TEXT
            );
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS detections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                vehicle_number TEXT NOT NULL,
                owner_name TEXT,
                vehicle_model TEXT,
                registration_year INTEGER,
                fuel_type TEXT,
                age INTEGER,
                status TEXT,
                reason TEXT,
                image_path TEXT,
                cropped_plate_path TEXT
            );
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS history_detections (
                history_id INTEGER PRIMARY KEY AUTOINCREMENT,
                logged_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                vehicle_number TEXT NOT NULL,
                owner_name TEXT,
                vehicle_model TEXT,
                registration_year INTEGER,
                fuel_type TEXT,
                age INTEGER,
                status TEXT,
                reason TEXT,
                image_path TEXT,
                cropped_plate_path TEXT,
                log_status TEXT DEFAULT 'SUCCESS',
                error_message TEXT
            );
        """)
        
        # Ensure default admin user exists if table is empty
        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            default_hash = hashlib.sha256("admin123".encode()).hexdigest()
            cursor.execute(
                "INSERT INTO users (username, password_hash, full_name) VALUES (?, ?, ?)",
                ("admin", default_hash, "System Administrator")
            )
        conn.commit()

def hash_password(password: str) -> str:
    """Return SHA-256 hash of password."""
    return hashlib.sha256(password.encode()).hexdigest()

def verify_user(username: str, password: str) -> Optional[Dict[str, Any]]:
    """Verify credentials and return user info if valid."""
    p_hash = hash_password(password)
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, username, full_name, created_at FROM users WHERE username = ? AND password_hash = ?", (username, p_hash))
        row = cursor.fetchone()
        return dict(row) if row else None

def get_vehicle_by_number(vehicle_number: str) -> Optional[Dict[str, Any]]:
    """Look up a vehicle by registration number (ignoring spaces and case)."""
    clean_number = "".join(vehicle_number.split()).upper()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM vehicles_db WHERE REPLACE(vehicle_number, ' ', '') = ? COLLATE NOCASE", (clean_number,))
        row = cursor.fetchone()
        return dict(row) if row else None

def list_vehicles(limit: int = 100, offset: int = 0, search: str = "") -> List[Dict[str, Any]]:
    """List registered vehicles with optional search filter."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if search.strip():
            query_pattern = f"%{search.strip()}%"
            cursor.execute("""
                SELECT * FROM vehicles_db 
                WHERE vehicle_number LIKE ? OR owner_name LIKE ? OR vehicle_model LIKE ?
                ORDER BY registration_year ASC LIMIT ? OFFSET ?
            """, (query_pattern, query_pattern, query_pattern, limit, offset))
        else:
            cursor.execute("SELECT * FROM vehicles_db ORDER BY registration_year ASC LIMIT ? OFFSET ?", (limit, offset))
        return [dict(row) for row in cursor.fetchall()]

def add_or_update_vehicle(vehicle_number: str, owner_name: str, vehicle_model: str, 
                          registration_year: int, fuel_type: str, email: str = "") -> bool:
    """Insert or replace a vehicle in vehicles_db."""
    clean_num = "".join(vehicle_number.split()).upper()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO vehicles_db (vehicle_number, owner_name, vehicle_model, registration_year, fuel_type, email)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (clean_num, owner_name.strip(), vehicle_model.strip(), registration_year, fuel_type.strip(), email.strip()))
        conn.commit()
        return True

def delete_vehicle(vehicle_number: str) -> bool:
    """Delete a vehicle from vehicles_db."""
    clean_num = "".join(vehicle_number.split()).upper()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM vehicles_db WHERE REPLACE(vehicle_number, ' ', '') = ? COLLATE NOCASE", (clean_num,))
        conn.commit()
        return cursor.rowcount > 0

def record_detection(vehicle_number: str, owner_name: Optional[str], vehicle_model: Optional[str],
                     registration_year: Optional[int], fuel_type: Optional[str], age: Optional[int],
                     status: str, reason: str, image_path: str = "", cropped_plate_path: str = "") -> int:
    """Insert into detections and history_detections."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO detections (vehicle_number, owner_name, vehicle_model, registration_year, fuel_type, age, status, reason, image_path, cropped_plate_path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (vehicle_number, owner_name, vehicle_model, registration_year, fuel_type, age, status, reason, image_path, cropped_plate_path))
        detection_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO history_detections (vehicle_number, owner_name, vehicle_model, registration_year, fuel_type, age, status, reason, image_path, cropped_plate_path, log_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'SUCCESS')
        """, (vehicle_number, owner_name, vehicle_model, registration_year, fuel_type, age, status, reason, image_path, cropped_plate_path))
        conn.commit()
        return detection_id

def get_recent_detections(limit: int = 50, status_filter: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieve recent detection logs."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if status_filter and status_filter.upper() != "ALL":
            cursor.execute("""
                SELECT * FROM detections WHERE UPPER(status) = ? ORDER BY id DESC LIMIT ?
            """, (status_filter.upper(), limit))
        else:
            cursor.execute("SELECT * FROM detections ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(row) for row in cursor.fetchall()]

def get_system_stats() -> Dict[str, Any]:
    """Calculate operational statistics for the dashboard."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM detections")
        total_scans = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM detections WHERE UPPER(status) = 'OUTDATED'")
        outdated_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM detections WHERE UPPER(status) = 'ALLOWED'")
        allowed_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM detections WHERE UPPER(status) LIKE '%UNREGISTERED%'")
        unregistered_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM vehicles_db")
        registered_vehicles = cursor.fetchone()[0]

        cursor.execute("""
            SELECT fuel_type, COUNT(*) as count 
            FROM detections 
            WHERE fuel_type IS NOT NULL AND fuel_type != ''
            GROUP BY fuel_type
        """)
        fuel_breakdown = {row["fuel_type"]: row["count"] for row in cursor.fetchall()}

        return {
            "total_scans": total_scans,
            "outdated_count": outdated_count,
            "allowed_count": allowed_count,
            "unregistered_count": unregistered_count,
            "registered_vehicles": registered_vehicles,
            "fuel_breakdown": fuel_breakdown
        }
