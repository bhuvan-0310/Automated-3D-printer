import os
import csv

CSV_PATH = "data/object2/defective_prints/print_01/telemetry.csv"
THRESHOLD = 199.0

print(f"Cleaning up rows with nozzle_temp < {THRESHOLD} in {CSV_PATH}...")

rows_to_keep = []
images_to_delete = []
header = None
deleted = 0

with open(CSV_PATH, 'r') as f:
    reader = csv.reader(f)
    header = next(reader)
    for row in reader:
        if not row:
            continue
        try:
            nozzle_temp = float(row[3])  # nozzle_temp is column index 3
        except (ValueError, IndexError):
            rows_to_keep.append(row)
            continue

        if nozzle_temp < THRESHOLD:
            images_to_delete.append(row[2])  # image_path is column index 2
            deleted += 1
        else:
            rows_to_keep.append(row)

# Delete images
print(f"Deleting {len(images_to_delete)} images...")
for img_path in images_to_delete:
    if os.path.exists(img_path):
        os.remove(img_path)

# Rewrite CSV
with open(CSV_PATH, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(header)
    writer.writerows(rows_to_keep)

print(f"Done. Removed {deleted} rows with nozzle_temp < {THRESHOLD}. Kept {len(rows_to_keep)} rows.")
