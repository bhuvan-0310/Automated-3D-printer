import os
import subprocess
import sys

def main():
    object_name = "object3"
    print_name = "print_01"
    print_type = "defective"
    
    cmd = [
        sys.executable, "run.py", "record",
        "--object", object_name,
        "--type", print_type,
        "--name", print_name
    ]
    
    print(f"Starting recording for {object_name} ({print_type}) as '{print_name}'...")
    print(f"Executing: {' '.join(cmd)}")
    
    try:
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        print("\nRecording stopped by user.")
    except Exception as e:
        print(f"Error during recording: {e}")

if __name__ == "__main__":
    main()
