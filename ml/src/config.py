import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
DB = ROOT.parent / "database" / "homesolar.db"
PROCESSED = ROOT / "data/processed"
MODEL = ROOT / "models/consumption_model.joblib"
REPORTS = ROOT / "reports"
for folder in [DB.parent, PROCESSED, MODEL.parent, REPORTS]:
    folder.mkdir(parents=True, exist_ok=True)
