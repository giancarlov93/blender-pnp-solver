import os
import sys
import subprocess
import ensurepip

def install_opencv():

    ensurepip.bootstrap()
    print("OpenCV not found. Installing opencv-python...")

    try:
        environ_copy = dict(os.environ)
        environ_copy["PYTHONNOUSERSITE"] = "1"

        subprocess.run([sys.executable, "-m", "pip", "install", "opencv-python"], check=True, env=environ_copy)
        
        import cv2
        import numpy
        
        return True
    except subprocess.CalledProcessError as e:
        print(f"Failed to install opencv-python: {e}")
        return False
    except ImportError as e:
        print(f"Failed to import opencv-python after installation: {e}")

def uninstall_opencv():
    try:
        subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "opencv-python"], check=True)
        print("Uninstalled opencv-python successfully.")
    except subprocess.CalledProcessError as e:
        print(f"Failed to uninstall opencv-python: {e}")

def is_opencv_installed():
    try:
        import cv2
        import numpy
        return True
    except ImportError:
        return False