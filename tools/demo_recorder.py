# -*- coding: utf-8 -*-
"""演示录制器：双路 mp4（UI 画面 + 摄像头原始画面）。GAUGE_DEMO=1 时由主循环调用。"""
import cv2
import numpy as np
import time


class DemoRecorder:
    def __init__(self, duration=90, ui_fps=10, cam_fps=5):
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        self.ui = cv2.VideoWriter('/root/gaugesense/ui_demo.mp4', fourcc, ui_fps, (640, 480))
        self.cam = cv2.VideoWriter('/root/gaugesense/cam_demo.mp4', fourcc, cam_fps, (640, 480))
        self.duration = duration
        self.t0 = time.time()
        self._last_ui = 0.0
        self._last_cam = 0.0

    @staticmethod
    def _to_bgr(mimg):
        """MaixPy RGB888 Image -> OpenCV BGR ndarray。"""
        h, w = mimg.height(), mimg.width()
        arr = np.frombuffer(mimg.to_bytes(), np.uint8).reshape(h, w, 3)
        return arr[:, :, ::-1]

    def add_ui(self, mimg):
        """UI 叠加后的画面（10fps）。"""
        now = time.time()
        if now - self.t0 >= self.duration:
            return
        if now - self._last_ui >= 0.09:
            self._last_ui = now
            self.ui.write(self._to_bgr(mimg))

    def add_cam(self, mimg):
        """摄像头原始画面（5fps）。"""
        now = time.time()
        if now - self.t0 >= self.duration:
            return
        if now - self._last_cam >= 0.19:
            self._last_cam = now
            self.cam.write(self._to_bgr(mimg))

    def done(self):
        return time.time() - self.t0 >= self.duration

    def finalize(self):
        self.ui.release()
        self.cam.release()
        print(f'[demo] 录制完成: ui_demo.mp4 + cam_demo.mp4 ({self.duration:.0f}s)')
