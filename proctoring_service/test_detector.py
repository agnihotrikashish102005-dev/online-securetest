import unittest
import numpy as np
import cv2
import base64
from detector import FaceBehaviorDetector

class TestProctoringDetector(unittest.TestCase):
    def setUp(self):
        self.detector = FaceBehaviorDetector()

    def test_empty_frame(self):
        # Black image has 0 faces
        blank = np.zeros((300, 300, 3), dtype=np.uint8)
        result = self.detector.analyze_frame(blank)
        self.assertEqual(result["face_count"], 0)
        self.assertEqual(result["violation_type"], "FACE_ABSENT")

    def test_base64_decode(self):
        # Create a simple test image
        img = np.ones((100, 100, 3), dtype=np.uint8) * 128
        _, buffer = cv2.imencode('.jpg', img)
        b64_str = "data:image/jpeg;base64," + base64.b64encode(buffer).decode('utf-8')
        decoded = self.detector.decode_base64_image(b64_str)
        self.assertIsNotNone(decoded)
        self.assertEqual(decoded.shape, (100, 100, 3))

if __name__ == '__main__':
    unittest.main()
