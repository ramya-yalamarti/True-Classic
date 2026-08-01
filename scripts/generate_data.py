from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.data_generator import generate_sample_data

if __name__ == "__main__":
    paths = generate_sample_data(ROOT / "data")
    for name, path in paths.items():
        print(f"{name}: {path}")
