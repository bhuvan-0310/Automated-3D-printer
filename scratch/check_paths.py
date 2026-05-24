import os
import csv

csv_path = "/Users/bhuvan_0310/Documents/MTP - Pipeline/data/object1/ideal_prints/my_perfect_reference/telemetry.csv"
with open(csv_path, 'r') as f:
    rows = list(csv.DictReader(f))

found = 0
missing = 0
for row in rows[:10]:
    path = row['image_path']
    if os.path.exists(path):
        found += 1
    else:
        missing += 1
        print(f"Missing: {path}")

print(f"Summary: Found {found}, Missing {missing}")
