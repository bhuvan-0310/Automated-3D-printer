import os
import torch
import numpy as np
import cv2
import csv
import glob
import pickle
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.svm import SVC
from sklearn.model_selection import train_test_split, cross_val_score
from app.model import PrintComparator
from config import DEVICE


def augment_image(img):
    """Generate 5 augmented variations of a single image."""
    augmented = []
    h, w = img.shape[:2]
    
    # 1. Brightness + Contrast shift
    alpha = np.random.uniform(0.7, 1.3)
    beta = np.random.randint(-30, 30)
    aug = cv2.convertScaleAbs(img, alpha=alpha, beta=beta)
    augmented.append(aug)
    
    # 2. Gaussian Blur (simulates slight focus shift)
    ksize = np.random.choice([3, 5])
    aug = cv2.GaussianBlur(img, (ksize, ksize), 0)
    augmented.append(aug)
    
    # 3. Gaussian Noise
    noise = np.random.normal(0, 12, img.shape).astype(np.int16)
    aug = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    augmented.append(aug)
    
    # 4. Small Perspective Warp (simulates slight camera angle change)
    margin = int(min(h, w) * 0.03)
    pts1 = np.float32([[0, 0], [w, 0], [0, h], [w, h]])
    dx = [np.random.randint(-margin, margin + 1) for _ in range(4)]
    dy = [np.random.randint(-margin, margin + 1) for _ in range(4)]
    pts2 = np.float32([
        [dx[0], dy[0]], [w + dx[1], dy[1]],
        [dx[2], h + dy[2]], [w + dx[3], h + dy[3]]
    ])
    M = cv2.getPerspectiveTransform(pts1, pts2)
    aug = cv2.warpPerspective(img, M, (w, h))
    augmented.append(aug)
    
    # 5. Color Jitter (shift hue/saturation slightly)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.int16)
    hsv[:, :, 0] = np.clip(hsv[:, :, 0] + np.random.randint(-8, 8), 0, 179)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] + np.random.randint(-20, 20), 0, 255)
    aug = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
    augmented.append(aug)
    
    return augmented


def find_print_start(rows):
    """Find the index of the first frame where actual printing starts."""
    for i, row in enumerate(rows):
        z = float(row["z_height"] if row["z_height"] not in ['None', ''] else 0)
        nozzle = float(row["nozzle_temp"] if row["nozzle_temp"] not in ['None', ''] else 0)
        if z > 0.05 and nozzle > 190:
            return i
    return 0


def load_dataset(base_dir, label, subsample_rate=2, augment=True, use_all_prints=True):
    """
    Load frames from print directories and extract DINOv2 features.
    
    Args:
        base_dir: Path like 'data/object1/ideal_prints'
        label: 1 for ideal, 0 for defective
        subsample_rate: Take every Nth frame (lower = more data)
        augment: Whether to generate augmented copies
        use_all_prints: If True, use all available print folders; if False, use only print_01/first
    """
    features = []
    labels = []
    comparator = PrintComparator(device=DEVICE)
    
    if not os.path.exists(base_dir):
        print(f"  Directory not found: {base_dir}")
        return np.array([]), np.array([])
    
    all_prints = sorted([d for d in os.listdir(base_dir) if os.path.isdir(os.path.join(base_dir, d))])
    if not all_prints:
        print(f"  No print folders found in {base_dir}")
        return np.array([]), np.array([])
    
    # Select which prints to use
    if use_all_prints:
        target_prints = all_prints
    else:
        target_prints = ["print_01"] if "print_01" in all_prints else [all_prints[0]]
    
    for print_name in target_prints:
        csv_path = os.path.join(base_dir, print_name, "telemetry.csv")
        if not os.path.exists(csv_path):
            print(f"  Skipping {print_name} (no telemetry.csv)")
            continue
        
        print(f"  Processing {csv_path}...")
        
        with open(csv_path, 'r') as f:
            rows = list(csv.DictReader(f))
        
        # Auto-detect print start
        start_idx = find_print_start(rows)
        active_rows = rows[start_idx:]
        print(f"    Trimmed {start_idx} setup frames. Active frames: {len(active_rows)}")
        
        frame_count = 0
        aug_count = 0
        skipped_count = 0
        
        csv_dir = os.path.dirname(csv_path)
        
        for i, row in enumerate(active_rows):
            if i % subsample_rate != 0:
                continue
            
            orig_img_path = row['image_path']
            img_path = orig_img_path
            
            # Fix path if it doesn't exist (handle moved data folders)
            if not os.path.exists(img_path):
                # Try relative to telemetry.csv location (standard structure)
                # Structure: data/object/type/print_name/telemetry.csv
                # img_path in CSV might be data/type/print_name/images/frame.jpg
                img_filename = os.path.basename(orig_img_path)
                
                # Try 1: check if it's in images/ subfolder relative to CSV
                p1 = os.path.join(csv_dir, "images", img_filename)
                # Try 2: check if it's directly in the same folder as CSV
                p2 = os.path.join(csv_dir, img_filename)
                
                if os.path.exists(p1):
                    img_path = p1
                elif os.path.exists(p2):
                    img_path = p2
                else:
                    skipped_count += 1
                    continue
            
            img = cv2.imread(img_path)
            if img is None:
                skipped_count += 1
                continue
            
            # Original frame
            processed = comparator.preprocess(img)
            feat = comparator.get_features(processed)
            features.append(feat.cpu().numpy().flatten())
            labels.append(label)
            frame_count += 1
            
            # Augmented frames
            if augment:
                for aug_img in augment_image(img):
                    processed_aug = comparator.preprocess(aug_img)
                    feat_aug = comparator.get_features(processed_aug)
                    features.append(feat_aug.cpu().numpy().flatten())
                    labels.append(label)
                    aug_count += 1
        
        print(f"    Added {frame_count} original + {aug_count} augmented. (Skipped {skipped_count} missing images)")
    
    return np.array(features) if features else np.array([]), np.array(labels) if labels else np.array([])


def create_mixup_samples(X_ideal, X_defect, n_samples=100):
    """
    Generate synthetic 'in-between' quality samples by blending ideal and defective features.
    This creates a smooth gradient of quality levels for better scoring.
    """
    mixed_features = []
    mixed_labels = []
    
    for _ in range(n_samples):
        idx_ideal = np.random.randint(len(X_ideal))
        idx_defect = np.random.randint(len(X_defect))
        
        # Random blend ratio (0.3 to 0.7 = moderate quality)
        lam = np.random.uniform(0.2, 0.8)
        mixed_feat = lam * X_ideal[idx_ideal] + (1 - lam) * X_defect[idx_defect]
        mixed_features.append(mixed_feat)
        
        # Label reflects the blend: closer to ideal = higher score
        mixed_labels.append(1 if lam > 0.5 else 0)
    
    return np.array(mixed_features), np.array(mixed_labels)


def train_defect_model(object_name="object1"):
    subsample = 2  # Every 2nd frame (was 5 before)
    
    print(f"\n{'='*60}")
    print(f"Training Defect Model for: {object_name}")
    print(f"{'='*60}")
    
    # Also check near_ideal_prints if available
    ideal_dir = f"data/{object_name}/ideal_prints"
    defective_dir = f"data/{object_name}/defective_prints"
    near_ideal_dir = f"data/{object_name}/near_ideal_prints"
    
    print(f"\nStep 1: Extracting IDEAL features (label=1)...")
    X_ideal, y_ideal = load_dataset(ideal_dir, 1, subsample_rate=subsample, augment=True, use_all_prints=True)
    
    print(f"\nStep 2: Extracting DEFECTIVE features (label=0)...")
    X_defect, y_defect = load_dataset(defective_dir, 0, subsample_rate=subsample, augment=True, use_all_prints=True)
    
    # Also load near-ideal prints as defective (label=0) if they exist
    if os.path.exists(near_ideal_dir):
        print(f"\nStep 2b: Extracting NEAR-IDEAL features (label=0, borderline cases)...")
        X_near, y_near = load_dataset(near_ideal_dir, 0, subsample_rate=subsample, augment=True, use_all_prints=True)
        if len(X_near) > 0:
            X_defect = np.vstack([X_defect, X_near]) if len(X_defect) > 0 else X_near
            y_defect = np.concatenate([y_defect, y_near]) if len(y_defect) > 0 else y_near
    
    if len(X_ideal) == 0 or len(X_defect) == 0:
        print("\nError: Not enough data for both classes.")
        print(f"  Ideal samples: {len(X_ideal)}")
        print(f"  Defective samples: {len(X_defect)}")
        return
    
    print(f"\nStep 3: Generating MixUp synthetic samples...")
    n_mix = min(len(X_ideal), len(X_defect)) // 2
    n_mix = max(n_mix, 50)  # At least 50 mixup samples
    X_mix, y_mix = create_mixup_samples(X_ideal, X_defect, n_samples=n_mix)
    
    # Combine everything
    X = np.vstack([X_ideal, X_defect, X_mix])
    y = np.concatenate([y_ideal, y_defect, y_mix])
    
    print(f"\n{'='*60}")
    print(f"Dataset Summary:")
    print(f"  Ideal samples:     {len(X_ideal)}")
    print(f"  Defective samples: {len(X_defect)}")
    print(f"  MixUp synthetic:   {len(X_mix)}")
    print(f"  TOTAL:             {len(X)}")
    print(f"{'='*60}")
    
    print(f"\nStep 4: Training SVM pipeline...")
    
    clf = Pipeline([
        ('scaler', StandardScaler()),
        ('pca', PCA(n_components=0.95, svd_solver='auto')),
        ('svm', SVC(probability=True, kernel='rbf', C=1.0))
    ])
    
    # Cross-validation to check quality
    if len(X) > 20:
        scores = cross_val_score(clf, X, y, cv=min(5, len(X) // 5), scoring='accuracy')
        print(f"  Cross-validation accuracy: {scores.mean():.2%} (+/- {scores.std():.2%})")
    
    clf.fit(X, y)
    
    # Save the model
    model_path = f"data/{object_name}/defect_classifier.pkl"
    with open(model_path, 'wb') as f:
        pickle.dump(clf, f)
    
    print(f"\nModel saved to {model_path}")
    if hasattr(clf.named_steps['pca'], 'n_components_'):
        print(f"PCA reduced dimensions to: {clf.named_steps['pca'].n_components_}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    import sys
    obj = sys.argv[1] if len(sys.argv) > 1 else "object1"
    train_defect_model(obj)
