

from scripts.database import init_db_and_seed
from main import compare_four_approaches

SAMPLE_QUERIES = [
    ("SS316 hex bolt, 10 mm diameter, 50 mm long, full thread", "MP-10002"),
    ("304 stainless M10 bolt, 50 mm length, half threaded", "MP-10004"),
    ("M10 50 mm steel hex bolt, 8.8 grade, zinc coating", "MP-10008"),
    ("6205 bearing with rubber seals and C3 clearance", "MP-10014"),
    ("Nitrile rubber O-ring, 25 mm inner diameter, 3 mm thick, hardness 90", "MP-10018"),
    ("Stainless steel M10 bolt, 50 mm long", "AMBIGUOUS"),
    ("Hex bolt, M10 × 75 mm", "NO MATCH"),
]


if __name__ == "__main__":
    init_db_and_seed()
    for query, expected in SAMPLE_QUERIES:
        print(f"\nQuery: {query} | Expected: {expected}")
        for res in compare_four_approaches(query):
            print(
                f"  [{res.mode:10s}] -> code={res.part_code} | status={res.match_status:9s} "
                f"| score={res.confidence_score:5.1f} | bucket={res.bucket}"
            )