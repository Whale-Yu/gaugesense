# -*- coding: utf-8 -*-
"""Phase 1 板端整链路验证：NPU 检测(axmodel) + CPU 关键点(onnx) + 读数，对照本机基准。"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, '/root/YuProject')
from core.pipeline import PoseEstimator
from core.reader import compute_gauge_reading

from maix import image, nn

FS = {0: 25.0, 1: 1.6, 2: 10.0}
DET_MUD = '/root/YuProject/models/detect/model_13056.mud'
POSE_ONNX = '/root/YuProject/models/pose_v3_320.onnx'
REF = '/root/YuProject/models/reference_fullscene.json'
IMGS = ['/root/YuProject/tools/JY_Meter_0000007.jpg',
        '/root/YuProject/tools/JY_Meter_0000026.jpg',
        '/root/YuProject/tools/JY_Meter_0000028.jpg']


def img_to_np(mimg):
    """MaixPy RGB888 Image -> numpy (H,W,3) RGB。"""
    h, w = mimg.height(), mimg.width()
    return np.frombuffer(mimg.to_bytes(), np.uint8).reshape(h, w, 3)


def main():
    detector = nn.YOLOv8(DET_MUD)
    poser = PoseEstimator(POSE_ONNX)
    print('模型加载 OK')
    ref = json.loads(Path(REF).read_text())

    for p in IMGS:
        img = image.load(p, image.Format.FMT_RGB888)
        t0 = time.time()
        objs = detector.detect(img, conf_th=0.25, iou_th=0.45)
        print(f'  NPU 检出 {len(objs)} 个目标')
        board = []
        for o in objs:
            d = {'cls': o.class_id, 'conf': round(o.score, 3),
                 'xyxy': [round(o.x, 1), round(o.y, 1), round(o.x + o.w, 1), round(o.y + o.h, 1)]}
            if o.class_id in FS:
                crop = img.crop(int(o.x), int(o.y), int(o.w), int(o.h))
                crop_np = img_to_np(crop)
                import cv2
                cv2.imwrite('/root/YuProject/tools/debug_crop.jpg', crop_np[:, :, ::-1])
                kpts, score = poser.infer(crop_np, is_rgb=True)
                _, score_bgr = poser.infer(crop_np, is_rgb=False)
                print(f'  pose score(rgb)={score:.3f} score(bgr)={score_bgr:.3f} crop={crop_np.shape}')
                if kpts is not None:
                    # 关键点从 ROI 坐标映射回全图
                    kpts = [[round(kx + o.x, 1), round(ky + o.y, 1)] for kx, ky in kpts]
                    d['kpts'] = kpts
                    d['reading'] = compute_gauge_reading(kpts, FS[o.class_id])
            board.append(d)
        dt = (time.time() - t0) * 1000
        name = Path(p).name
        print(f'\n{name}  (整链路 {dt:.0f} ms)')
        for d in board:
            print('  板端:', json.dumps(d, ensure_ascii=False))
        for d in ref.get(name, []):
            print('  基准:', json.dumps({k: d.get(k) for k in ('cls', 'conf', 'reading')}))


if __name__ == '__main__':
    main()
