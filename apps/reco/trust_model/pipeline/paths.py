from pathlib import Path

RECO = Path(__file__).resolve().parents[2]
DATA_DIR = Path("/data") if RECO == Path("/app") else RECO.parent.parent / "data"
MODEL_DIR = DATA_DIR / "ML" / "trust"
MODEL_TEMP_PATH = MODEL_DIR / "temp_trained_models.pkl"
