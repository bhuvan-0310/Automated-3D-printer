import time
import logging
try:
    import vlc
except ImportError:
    vlc = None
import numpy as np
import cv2
import threading

logger = logging.getLogger(__name__)

class RTSPStreamer:
    def __init__(self, url):
        self.url = url
        self.frame = None
        self.stopped = False
        self.lock = threading.Lock()
        
        logger.info(f"Attempting to connect to RTSP stream: {url}")
        import os
        os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"
        self.cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        
        if not self.cap.isOpened():
            logger.error(f"Failed to open stream: {url}")
        else:
            logger.info("Successfully connected to stream!")
        
    def start(self):
        threading.Thread(target=self._update, daemon=True).start()
        return self

    def _update(self):
        while not self.stopped:
            ret, frame = self.cap.read()
            if not ret:
                logger.warning(f"Failed to retrieve frame from {self.url}. Reconnecting...")
                self.cap.release()
                time.sleep(2)
                self.cap = cv2.VideoCapture(self.url)
                continue
                
            with self.lock:
                self.frame = frame

    def get_frame(self):
        with self.lock:
            if self.frame is None:
                return None
            return self.frame.copy()

    def stop(self):
        self.stopped = True
        self.cap.release()

class VLCStreamer:
    def __init__(self, url):
        self.url = url
        self.instance = vlc.Instance('--no-audio', '--network-caching=300')
        self.player = self.instance.media_player_new()
        self.media = self.instance.media_new(url)
        self.player.set_media(self.media)
        
        self.frame = None
        self.stopped = False
        
    def start(self):
        self.player.play()
        return self

    def get_frame(self):
        """
        VLC doesn't directly return numpy arrays easily without a callback.
        This is a placeholder for the logic to extract frames from VLC.
        For RTSP, OpenCV is often simpler, but VLC provides better timestamps.
        """
        # Note: In a production environment, one would register a video lock/unlock/display callback
        # to get raw pixel data into a numpy array.
        return None

    def get_time(self):
        """Returns the current timestamp in the stream."""
        return self.player.get_time()

    def stop(self):
        self.player.stop()

if __name__ == "__main__":
    # Example usage
    stream = RTSPStreamer("rtsp://demo_link").start()
    while True:
        frame = stream.get_frame()
        if frame is not None:
            cv2.imshow("Stream", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    stream.stop()
    cv2.destroyAllWindows()
