from pathlib import Path

RECO = Path(__file__).resolve().parents[3]
DATA_ROOT = Path("/data") if RECO == Path("/app") else RECO.parent.parent / "data"
DEFAULT_DATA_DIR = DATA_ROOT / "actual_transaction_price"
MODEL_OUTPUT_DIR = DATA_ROOT / "ML" / "price"
