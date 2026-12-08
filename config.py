
import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")

    DATABASE_URL = os.getenv("DATABASE_URL")
    if not DATABASE_URL:
        database_path = Path(__file__).resolve().parent / "instance" / "faculty_attendance.db"
        DATABASE_URL = f"sqlite:///{database_path.as_posix()}"

    SQLALCHEMY_DATABASE_URI = DATABASE_URL

    SQLALCHEMY_TRACK_MODIFICATIONS = False
