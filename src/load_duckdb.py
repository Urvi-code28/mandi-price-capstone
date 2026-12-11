import json
from pathlib import Path
import duckdb

DB_PATH = Path("data/mandi_warehouse.duckdb")
RAW_DIR = Path("data/raw")


def load_raw_to_duckdb() -> int:
    json_files = sorted(RAW_DIR.glob("mandi_prices_*.json"))
    if not json_files:
        raise FileNotFoundError("No mandi_prices_*.json files found in data/raw")

    rows = []
    for fp in json_files:
        payload = json.loads(fp.read_text(encoding="utf-8"))
        run_date = payload.get("run_date", "")
        for rec in payload.get("records", []):
            rows.append((
                run_date,
                rec.get("state", ""),
                rec.get("district", ""),
                rec.get("market", ""),
                rec.get("commodity", ""),
                rec.get("variety", ""),
                rec.get("grade", ""),
                rec.get("arrival_date", ""),
                rec.get("min_price", "0"),
                rec.get("max_price", "0"),
                rec.get("modal_price", "0"),
            ))

    con = duckdb.connect(str(DB_PATH))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw;")
    con.execute("""
        CREATE OR REPLACE TABLE raw.mandi_prices (
            run_date VARCHAR,
            state VARCHAR,
            district VARCHAR,
            market VARCHAR,
            commodity VARCHAR,
            variety VARCHAR,
            grade VARCHAR,
            arrival_date VARCHAR,
            min_price VARCHAR,
            max_price VARCHAR,
            modal_price VARCHAR
        );
    """)
    con.executemany(
        "INSERT INTO raw.mandi_prices VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    count = con.execute("SELECT COUNT(*) FROM raw.mandi_prices").fetchone()[0]
    con.close()
    print(f"Loaded {count} rows into raw.mandi_prices at {DB_PATH}")
    return count


if __name__ == "__main__":
    load_raw_to_duckdb()
