import sys
import os
import argparse

# Add current directory to path so imports work correctly
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def main():
    parser = argparse.ArgumentParser(description="3D Print Monitor Pipeline")
    parser.add_argument("mode", choices=["record", "monitor", "web", "train"], help="Operation mode")
    parser.add_argument("--object", default="object1", help="Object category folder (e.g. object1, object2)")
    parser.add_argument("--name", help="Name for the recording (used in 'record' mode)")
    parser.add_argument("--ref", help="Path to reference telemetry.csv (used in 'monitor' mode)")
    parser.add_argument("--type", choices=["ideal", "defective"], default="ideal", help="Type of print being recorded")
    
    args = parser.parse_args()
    
    if args.mode == "record":
        from app.recorder import IdealPrintRecorder
        base_dir = f"{args.object}/ideal_prints" if args.type == "ideal" else f"{args.object}/defective_prints"
        recorder = IdealPrintRecorder(args.name, base_dir_name=base_dir)
        recorder.record(interval=2)
    elif args.mode == "monitor":
        from app.monitor import PrintMonitor
        monitor = PrintMonitor(args.ref, object_name=args.object)
        monitor.start_monitoring()
    elif args.mode == "train":
        from app.train import train_defect_model
        train_defect_model(args.object)
    elif args.mode == "web":
        import uvicorn
        from web.main import app
        uvicorn.run(app, host="0.0.0.0", port=8000)

if __name__ == "__main__":
    main()
