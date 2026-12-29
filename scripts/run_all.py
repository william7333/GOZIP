"""Run the local listing pipeline against the mounted data directory."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def run(script, *args):
    print(f"Running {script} {' '.join(args)}", flush=True)
    subprocess.run([sys.executable, str(ROOT / script), *args], check=True)


def main():
    if os.getenv("ENABLE_CRAWLING", "").lower() == "true":
        run("01_crawling/peterpan/crawl_seoul.py")
        run("01_crawling/peterpan/geocode_addresses.py")
    if os.getenv("ENABLE_PREPROCESSING", "").lower() == "true":
        run("02_preprocessing/generate_search_text_parallel.py")

    data = ROOT.parent / "data"
    if not any(next((data / folder).glob("*.json"), None)
               for folder in ("RDB/land", "zigbangland")):
        sys.exit("No listing JSON files in data/RDB/land or data/zigbangland.")

    run("03_import/import_all.py")
    run("03_import/import_all.py", "--only", "trust")
    run("03_import/import_all.py", "--only", "price")


if __name__ == "__main__":
    main()
