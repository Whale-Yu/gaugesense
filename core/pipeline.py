# -*- coding: utf-8 -*-
"""视觉管线：NPU 目标检测（MaixPy）+ CPU 关键点（onnxruntime）+ 读数。"""
import numpy as np

from core.reader import compute_gauge_reading


def letterbox(img, sz):
    """BGR uint8 -> (letterbox 正方形图, 还原比例)。"""
    import cv2
    h, w = img.shape[:2]
    s = max(h, w) / sz
    nh, nw = min(sz, round(h / s)) or 1, min(sz, round(w / s)) or 1
    r = cv2.resize(img, (nw, nh))
    canvas = np.zeros((sz, sz, 3), np.uint8)
    canvas[:nh, :nw] = r
    return canvas, sz / max(h, w)


class PoseEstimator:
    """板端 CPU 跑 yolov8-pose ONNX（4 关键点）。线程安全：单线程主循环调用。"""

    def __init__(self, onnx_path, num_kpt=4, conf_th=0.15, threads=2):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        self.sess = ort.InferenceSession(onnx_path, so, providers=['CPUExecutionProvider'])
        self.inp = self.sess.get_inputs()[0]
        self.sz = int(self.inp.shape[2])
        self.num_kpt = num_kpt
        self.conf_th = conf_th
        self.name = self.inp.name

    def infer(self, img_np, is_rgb=False):
        """输入 uint8 裁剪图（默认 BGR，MaixPy 传 is_rgb=True），返回 (kpts Nx2 原图坐标, score) 或 (None, 0)。"""
        lb, scale = letterbox(img_np, self.sz)
        rgb = lb if is_rgb else lb[:, :, ::-1]
        blob = rgb.astype(np.float32).transpose(2, 0, 1)[None] / 255.0
        out = np.asarray(self.sess.run(None, {self.name: blob})[0])
        while out.ndim > 2:
            out = out[0]
        # (5+3K, N)
        boxes, scores, kpts = out[0:4].T, out[4], out[5:5 + 3 * self.num_kpt]
        best_all = float(scores.max()) if scores.size else 0.0
        idx = scores > self.conf_th
        if not idx.any():
            return None, best_all
        boxes, scores, kpts = boxes[idx], scores[idx], kpts[:, idx].T
        best = scores.argmax()
        k = kpts[best].reshape(self.num_kpt, 3)
        return (k[:, :2] * scale).astype(float), float(scores[best])


def crop_np(img, x, y, w, h):
    """MaixPy Image 裁剪转 numpy（BGR 由调用方处理格式）。"""
    c = img.crop(int(x), int(y), int(w), int(h))
    return c
