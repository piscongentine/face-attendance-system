"""Settings shared by every script. Real values live in .env (never committed)."""
import os
import sys
from datetime import datetime
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv

# The menus print emoji, which crash on a legacy Windows console code page
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

REGISTER_DIR = str(BASE_DIR / "register_cv")
DATA_DIR = str(BASE_DIR / "24bcsdata")
PDF_DIR = str(BASE_DIR / "attendance_pdfs")

# ArcFace encodings have their own file: they cannot be mixed with the old dlib ones
MODEL_PATH = os.getenv("ARCFACE_MODEL") or str(BASE_DIR / "model.onnx")
ENCODINGS_FILE = "arcface_faces.pkl"
MATCH_THRESHOLD = 0.45  # cosine similarity; raise it to make matching stricter

CLASS_ID = "2a"
SUBJECTS = ["24bcs301", "24bcs302"]
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sept", "oct", "nov", "dec"]

# Absence emails are off unless .env says SEND_EMAILS=true
SEND_EMAILS = os.getenv("SEND_EMAILS", "false").strip().lower() == "true"
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
MOBILE_CAMERA_URL = os.getenv("MOBILE_CAMERA_URL", "http://192.168.137.1:8080/video")


def attendance_table(subject, month=None):
    return f"att_{subject}_{month or MONTHS[datetime.now().month - 1]}"


def connect_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "face_app"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "face_recog"),
    )
