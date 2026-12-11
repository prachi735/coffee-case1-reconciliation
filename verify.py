"""Check the rendered analyst files independently. Usage: python verify.py case1-output"""
import argparse
import csv
import hashlib
import json
import sqlite3
from pathlib import Path


def check_manifest(root: Path, manifest_path: Path) -> None:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_hashes = manifest.get("identical_exports_sha256", {})
    if not expected_hashes:
        raise ValueError(f"Manifest missing identical_exports_sha256: {manifest_path}")

    analyst_a = root / "analyst" / "A"
    analyst_b = root / "analyst" / "B"
    actual_a = {p.name for p in analyst_a.glob("*.csv")}
    if actual_a != set(expected_hashes):
        raise ValueError(
            f"Analyst A CSV set {sorted(actual_a)} does not match manifest {sorted(expected_hashes)}"
        )

    for filename, expected_sha in expected_hashes.items():
        data_a = (analyst_a / filename).read_bytes()
        actual_sha = hashlib.sha256(data_a).hexdigest()
        if actual_sha != expected_sha:
            raise ValueError(
                f"SHA-256 mismatch for analyst/A/{filename}: expected {expected_sha}, got {actual_sha}"
            )
        if analyst_b.is_dir():
            file_b = analyst_b / filename
            if not file_b.is_file() or file_b.read_bytes() != data_a:
                raise ValueError(f"Run B export mismatch for {filename}")


def verify(root: Path, manifest_path: Path | None = None) -> None:
    analyst_a = root / "analyst" / "A"
    key_a_truth = root / "answer_keys" / "A" / "truth.json"
    if not analyst_a.is_dir() or not key_a_truth.is_file():
        raise FileNotFoundError(
            f"Expected generated run layout with analyst/A and answer_keys/A/truth.json under '{root}'. "
            "Run 'python generate.py --out case1-output --seed 202511' first and pass that output directory."
        )

    if manifest_path is not None:
        check_manifest(root, manifest_path)

    db = sqlite3.connect(":memory:")
    reports = {
        "orders": ("shopify_orders.csv", ["Id", "Created at", "Test", "Paid at", "Cancelled at", "Fulfilled at"]),
        "google": ("google_ads.csv", ["Day", "Conversions", "Conversions (by conv. time)"]),
        "impressions": ("meta_impression.csv", ["date_start", "action_type", "value"]),
        "conversions": ("meta_conversion.csv", ["date_start", "action_type", "value"]),
    }
    for table, (filename, fields) in reports.items():
        with (analyst_a / filename).open(encoding="utf-8", newline="") as f:
            names = ", ".join(f'"{name}"' for name in fields)
            db.execute(f"create table {table} ({names})")
            values = ", ".join("?" for _ in fields)
            db.executemany(
                f"insert into {table} values ({values})",
                ([row[name] for name in fields] for row in csv.DictReader(f)),
            )
    sql_dir = Path(__file__).resolve().parent / "sql"
    db.executescript((sql_dir / "order_classification.sql").read_text(encoding="utf-8"))
    sql = (sql_dir / "reconciliation.sql").read_text(encoding="utf-8")
    recorded, booked, raw, aligned, x, y, lower, upper = db.execute(sql).fetchone()
    db.close()
    if raw + x + y != aligned:
        raise ValueError("Signed adjustments do not reconcile")
    overlaps = []
    for label in ("A", "B"):
        key_dir = root / "answer_keys" / label
        key = json.loads((key_dir / "truth.json").read_text(encoding="utf-8"))
        fields = ("recorded", "booked", "date_adjustment", "eligibility_adjustment", "lower", "upper")
        if (recorded, booked, x, y, lower, upper) != tuple(key[f] for f in fields):
            raise ValueError("SQL results disagree with hidden key")
        ids = {"Google": set(), "Meta": set()}
        with (key_dir / "platform_claims.csv").open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if row["conversion_at"].startswith("2025-11-"):
                    ids[row["platform"]].add(row["order_id"])
        overlap = len(ids["Google"] & ids["Meta"])
        if overlap != key["overlap"] or not lower <= overlap <= upper:
            raise ValueError("Claim IDs disagree with the overlap result")
        overlaps.append(overlap)
    if lower < upper and overlaps[0] == overlaps[1]:
        raise ValueError("Hidden overlaps coincide")
    print("CSV-to-SQL reconciliation and both hidden set checks passed.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path, help="Generated run directory containing analyst/ and answer_keys/")
    parser.add_argument("--manifest", type=Path, default=None, help="Optional verification.json manifest to check CSV SHA-256 hashes")
    args = parser.parse_args()
    verify(args.output_dir, manifest_path=args.manifest)


if __name__ == "__main__":
    main()
