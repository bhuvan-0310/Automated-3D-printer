import os
import csv

def cleanup_data(csv_path, start_timestamp):
    print(f"Cleaning up data in {csv_path} before {start_timestamp}...")
    
    if not os.path.exists(csv_path):
        print("CSV file not found.")
        return

    rows_to_keep = []
    images_to_delete = []
    header = None
    found_start = False

    with open(csv_path, 'r') as f:
        reader = csv.reader(f)
        header = next(reader)
        for row in reader:
            if not row: continue
            timestamp = row[0]
            img_path = row[2]
            
            if found_start or timestamp == start_timestamp:
                found_start = True
                rows_to_keep.append(row)
            else:
                images_to_delete.append(img_path)

    if not found_start:
        print(f"Error: Could not find the start timestamp {start_timestamp} in the CSV.")
        return

    # Delete images
    print(f"Deleting {len(images_to_delete)} images...")
    for img in images_to_delete:
        full_path = os.path.join(os.path.dirname(csv_path), "..", "..", "..", "..", img) 
        # Wait, the img path in CSV is relative to the project root: "data/object3/defective_prints/print_01/images/..."
        # So we can just use the path as is if it's absolute or relative to Cwd.
        if os.path.exists(img):
            os.remove(img)
        else:
            # Try relative to CSV location
            abs_img = os.path.abspath(os.path.join(os.path.dirname(csv_path), os.path.basename(img)))
            if os.path.exists(abs_img):
                os.remove(abs_img)

    # Rewrite CSV
    with open(csv_path, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows_to_keep)

    print(f"Cleanup complete. Kept {len(rows_to_keep)} rows.")

if __name__ == "__main__":
    CSV_PATH = "data/object3/defective_prints/print_01/telemetry.csv"
    START_TS = "2026-04-27T15:24:20.671304"
    cleanup_data(CSV_PATH, START_TS)
