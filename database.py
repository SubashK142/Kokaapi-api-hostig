# from sqlalchemy import create_engine
# from sqlalchemy.ext.declarative import declarative_base
# from sqlalchemy.orm import sessionmaker

# SQLALCHEMY_DATABASE_URL = "sqlite:///./data.db"

# engine = create_engine(
#     SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
# )
# SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
# Base = declarative_base()

import os
import sys
import shutil
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

def get_documents_path():
    if sys.platform == "win32":
        base = os.path.join(os.environ.get("USERPROFILE", ""), "Documents", "Ko-Kaapi-Database")
    else:
        base = os.path.join(os.path.expanduser("~"), "Documents", "Ko-Kaapi-Database")
    os.makedirs(base, exist_ok=True)
    return base

# --- Define paths ---
DB_DIR = get_documents_path()
DB_PATH = os.path.join(DB_DIR, "data.db")

print(f"[Backend] Using database path: {DB_PATH}")

# --- Create DB file if missing ---
def ensure_database():
    """Ensure data.db exists in the Documents folder."""
    if os.path.exists(DB_PATH):
        return

    try:
        if getattr(sys, 'frozen', False):
            template_path = os.path.join(sys._MEIPASS, "data.db")
        else:
            template_path = os.path.join(os.path.dirname(__file__), "data.db")

        if os.path.exists(template_path):
            shutil.copy(template_path, DB_PATH)
            print(f"[Backend] Database copied from template to: {DB_PATH}")
        else:
            open(DB_PATH, "a").close()
            print(f"[Backend] New empty database created at: {DB_PATH}")
    except Exception as e:
        print(f"[Backend Error] Failed to create DB: {e}")

ensure_database()

SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    pool_pre_ping=True,
    pool_recycle=1800,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

