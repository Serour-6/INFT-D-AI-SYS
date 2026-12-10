"""Fail loudly if a training batch violates the application-time schema."""
import csv
import sys
from app.core import Application, FEATURES


def check(path):
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FEATURES:
            raise ValueError(f"schema mismatch: expected {FEATURES}; got {reader.fieldnames}")
        count = 0
        for count, row in enumerate(reader, 1):
            try:
                Application(**row)
            except Exception as e:
                raise ValueError(f"row {count}: {e}") from e
    if not count:
        raise ValueError("empty file")
    print(f"PASS: {count} valid rows")


if __name__ == "__main__":
    try:
        check(sys.argv[1])
    except (ValueError, IndexError) as e:
        print(f"FAIL: {e}", file=sys.stderr)
        sys.exit(1)
