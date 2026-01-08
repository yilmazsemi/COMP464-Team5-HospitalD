"""
PostgreSQL Daily Backup Script
COMP464 – Team 5 (Hospital-D)

This script performs a logical backup of the Hospital-D PostgreSQL database
using pg_dump. It is designed as an operational backup utility and runs
independently from application microservices.

Backup Strategy:
- Frequency: Daily
- Backup Type: Logical SQL dump
- Backup Location: Host filesystem
- Restore: psql < backup.sql
"""

import os
import subprocess
from datetime import datetime
import sys

# --------------------------------------------
# Configuration
# --------------------------------------------
DB_NAME = os.getenv("DB_NAME", "hospitald")
DB_USER = os.getenv("DB_USER", "postgres")
BACKUP_DIR = os.getenv(
    "BACKUP_DIR",
    "/var/backups/hospital-database"
)

# --------------------------------------------
# Prepare backup directory
# --------------------------------------------
try:
    os.makedirs(BACKUP_DIR, exist_ok=True)
except Exception as e:
    print(f"[ERROR] Failed to create backup directory: {e}")
    sys.exit(1)

# --------------------------------------------
# Build backup file path
# --------------------------------------------
filename = f"hospital_d_backup_{datetime.now().strftime('%Y%m%d')}.sql"
backup_path = os.path.join(BACKUP_DIR, filename)

# --------------------------------------------
# Execute pg_dump
# --------------------------------------------
command = [
    "pg_dump",
    "-U", DB_USER,
    DB_NAME
]

try:
    with open(backup_path, "w") as backup_file:
        result = subprocess.run(
            command,
            stdout=backup_file,
            stderr=subprocess.PIPE,
            text=True
        )

    if result.returncode != 0:
        print("[ERROR] Backup failed")
        print(result.stderr)
        sys.exit(1)

except FileNotFoundError:
    print("[ERROR] pg_dump not found. Ensure PostgreSQL client tools are installed.")
    sys.exit(1)

except Exception as e:
    print(f"[ERROR] Unexpected error during backup: {e}")
    sys.exit(1)

# --------------------------------------------
# Success
# --------------------------------------------
print(f"[SUCCESS] Backup created successfully:")
print(f"          {backup_path}")
