import argparse
import csv
import json
import logging
import os
import sys
import time
from datetime import date
from pathlib import Path
import requests

RESOURCE_ID = "9ef84268-d588-465a-a308-a864a43d0070"
BASE_URL = f"https://api.data.gov.in/resource/{RESOURCE_ID}"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


def fetch_page_with_backoff(
    session: requests.Session,
    params: dict,
    max_retries: int = 5,
    base_delay: float = 1.0,
) -> dict:
    for attempt in range(1, max_retries + 1):
        try:
            resp = session.get(BASE_URL, params=params, timeout=30)
            if resp.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {resp.status_code}", response=resp)
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError) as exc:
            if attempt == max_retries:
                logger.error("Max retries reached at offset=%s: %s", params.get("offset"), exc)
                raise
            sleep_sec = base_delay * (2 ** (attempt - 1))
            logger.warning(
                "Attempt %d/%d failed (%s). Retrying in %.1fs...",
                attempt,
                max_retries,
                exc,
                sleep_sec,
            )
            time.sleep(sleep_sec)
    return {}


def load_local_seed_records(seed_dir: Path, run_date: str) -> list[dict]:
    records: list[dict] = []
    for csv_path in sorted(seed_dir.rglob("*.csv")):
        with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                records.append({
                    "state": (row.get("state") or row.get("State") or "").strip(),
                    "district": (row.get("district") or row.get("District") or "").strip(),
                    "market": (row.get("market") or row.get("Market") or "").strip(),
                    "commodity": (row.get("commodity") or row.get("Commodity") or "").strip(),
                    "variety": (row.get("variety") or row.get("Variety") or "").strip(),
                    "grade": (row.get("grade") or row.get("Grade") or "").strip(),
                    "arrival_date": (row.get("arrival_date") or row.get("Arrival_Date") or run_date).strip(),
                    "min_price": str(row.get("min_price") or row.get("Min_Price") or row.get("Min_x0020_Price") or "0").strip(),
                    "max_price": str(row.get("max_price") or row.get("Max_Price") or row.get("Max_x0020_Price") or "0").strip(),
                    "modal_price": str(row.get("modal_price") or row.get("Modal_Price") or row.get("Modal_x0020_Price") or "0").strip(),
                })
    return records


def ingest_mandi_prices(
    run_date: str,
    page_size: int = 500,
    max_records: int | None = None,
    seed_dir: str | None = None,
) -> Path:
    api_key = os.getenv("DATA_GOV_API_KEY", "").strip()
    if not api_key and not seed_dir:
        logger.error("DATA_GOV_API_KEY environment variable is missing or empty.")
        sys.exit(1)

    out_dir = Path("data/raw")
    out_dir.mkdir(parents=True, exist_ok=True)
    target_file = out_dir / f"mandi_prices_{run_date}.json"
    temp_file = out_dir / f".tmp_mandi_prices_{run_date}.json"

    all_records: list[dict] = []
    offset = 0

    if seed_dir:
        seed_records = load_local_seed_records(Path(seed_dir), run_date)
        total_available = len(seed_records)
        while offset < total_available:
            batch = seed_records[offset : offset + page_size]
            if not batch:
                break
            all_records.extend(batch)
            logger.info(
                "Paginated local snapshot: %d records (offset=%d, collected=%d / %d)",
                len(batch),
                offset,
                len(all_records),
                total_available,
            )
            if max_records and len(all_records) >= max_records:
                all_records = all_records[:max_records]
                break
            offset += page_size
    else:
        session = requests.Session()
        while True:
            params = {
                "api-key": api_key,
                "format": "json",
                "limit": page_size,
                "offset": offset,
            }
            payload = fetch_page_with_backoff(session, params)
            records = payload.get("records", [])
            total_available = int(payload.get("total", 0))

            if not records:
                break

            all_records.extend(records)
            logger.info(
                "Fetched %d records (offset=%d, total_collected=%d / %d)",
                len(records),
                offset,
                len(all_records),
                total_available,
            )

            if max_records and len(all_records) >= max_records:
                all_records = all_records[:max_records]
                break

            if len(records) < page_size or len(all_records) >= total_available:
                break

            offset += page_size

    output_payload = {
        "run_date": run_date,
        "resource_id": RESOURCE_ID,
        "record_count": len(all_records),
        "records": all_records,
    }

    with temp_file.open("w", encoding="utf-8") as fh:
        json.dump(output_payload, fh, ensure_ascii=False, indent=2)
    temp_file.replace(target_file)

    logger.info("Saved %d records to %s (idempotent overwrite complete).", len(all_records), target_file)
    return target_file


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Idempotent data.gov.in mandi price ingestion")
    parser.add_argument("--run-date", default=date.today().isoformat(), help="Partition date (YYYY-MM-DD)")
    parser.add_argument("--page-size", type=int, default=500, help="Records per API page")
    parser.add_argument("--max-records", type=int, default=None, help="Optional cap for local testing")
    parser.add_argument("--seed-dir", default=None, help="Optional local Agmarknet folder when API times out")
    args = parser.parse_args()
    ingest_mandi_prices(
        run_date=args.run_date,
        page_size=args.page_size,
        max_records=args.max_records,
        seed_dir=args.seed_dir,
    )


