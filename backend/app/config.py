from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

DATA_DIR = ROOT_DIR / "data"
FRONTEND_DIR = ROOT_DIR / "frontend"
DB_PATH = ROOT_DIR / "trueclassic_demo.db"
MODEL_DIR = ROOT_DIR / "models"
MODEL_DIR.mkdir(exist_ok=True)

APP_NAME = "True Classic Paid Media Intelligence"
DEFAULT_TARGET_ROAS = 4.0
DEFAULT_MAX_NC_CPA = 55.0
DEFAULT_MAX_CHANGE_PCT = 0.25
DEFAULT_MIN_PROSPECTING_SHARE = 0.35
