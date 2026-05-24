import os
import torch
import torch.nn.functional as F
from torchvision import transforms
from PIL import Image
import numpy as np
import cv2
from config import DEVICE, MODEL_NAME

class PrintComparator:
    def __init__(self, model_name=MODEL_NAME, device=DEVICE, object_name="object1"):
        self.device = device
        self.object_name = object_name
        print(f"Loading model {model_name} on {device}...")
        # Load DINOv2 model
        self.model = torch.hub.load('facebookresearch/dinov2', model_name).to(device)
        self.model.eval()
        
        self.transform = transforms.Compose([
            transforms.Resize(224),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])
        
        # Background subtractor to isolate the print
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(history=500, varThreshold=50, detectShadows=False)
        
        # Load custom classifier if it exists
        self.classifier = None
        import pickle
        clf_path = f"data/{object_name}/defect_classifier.pkl"
        if os.path.exists(clf_path):
            with open(clf_path, 'rb') as f:
                self.classifier = pickle.load(f)
            print(f"Hybrid Mode: Custom Defect Classifier Loaded for {object_name}.")

    def classify(self, cv2_frame):
        """Returns the probability of a defect (0 to 1) using the trained classifier."""
        if self.classifier is None:
            return 0.5 # Unknown
        
        feat = self.get_features(self.preprocess(cv2_frame)).cpu().numpy().flatten().reshape(1, -1)
        prob = self.classifier.predict_proba(feat)[0][1] # Probability of class 1 (Defective)
        return prob

    def preprocess(self, cv2_frame, use_mask=True):
        """
        Processes the frame to focus tightly on the printing area.
        1. ROI Crop: Focuses on the center 60% (tighter focus).
        2. Masking: Advanced morphological operations to remove noise.
        """
        h, w = cv2_frame.shape[:2]
        
        # Define Tighter Region of Interest (ROI) - Center 60%
        roi_h, roi_w = int(h * 0.6), int(w * 0.6)
        start_y, start_x = (h - roi_h) // 2, (w - roi_w) // 2
        roi_frame = cv2_frame[start_y:start_y+roi_h, start_x:start_x+roi_w]

        if use_mask:
            # 1. Generate motion mask
            mask = self.bg_subtractor.apply(roi_frame)
            
            # 2. Identify and Suppress the Extruder (largest moving blob)
            # We assume the largest moving object that takes up significant space is the extruder.
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if contours:
                largest_cnt = max(contours, key=cv2.contourArea)
                # If it's more than 5% of the frame area, suppress it
                if cv2.contourArea(largest_cnt) > (roi_h * roi_w * 0.05):
                    cv2.drawContours(mask, [largest_cnt], -1, 0, -1)

            # 3. Tighter noise removal for remaining mask (the print)
            kernel = np.ones((3,3), np.uint8)
            mask = cv2.erode(mask, kernel, iterations=1)
            mask = cv2.dilate(mask, kernel, iterations=2)
            
            # 4. Apply mask to isolate the print
            masked_roi = cv2.bitwise_and(roi_frame, roi_frame, mask=mask)
            
            # Save for dashboard debug view
            if not os.path.exists("web/static"):
                os.makedirs("web/static", exist_ok=True)
            cv2.imwrite("web/static/debug_view.jpg", masked_roi)
            return masked_roi
            
        return roi_frame

    def get_features(self, cv2_frame):
        """Converts OpenCV frame to features using DINOv2."""
        # Convert BGR to RGB
        image = cv2_frame[:, :, ::-1]
        pil_image = Image.fromarray(image)
        
        input_tensor = self.transform(pil_image).unsqueeze(0).to(self.device)
        
        with torch.no_grad():
            features = self.model(input_tensor)
        return features

    def compare(self, frame_ref, frame_live, focus_print=True):
        """Compares two frames and returns a similarity score (0 to 1)."""
        if focus_print:
            frame_ref = self.preprocess(frame_ref)
            frame_live = self.preprocess(frame_live)
            
        feat_ref = self.get_features(frame_ref)
        feat_live = self.get_features(frame_live)
        
        # Cosine similarity
        similarity = F.cosine_similarity(feat_ref, feat_live)
        return similarity.item()

if __name__ == "__main__":
    import cv2
    # Simple test logic
    comparator = PrintComparator(device='cpu')
    # Use same image to test
    img = np.zeros((300, 300, 3), dtype=np.uint8)
    score = comparator.compare(img, img)
    print(f"Self-similarity score: {score}")
