# -*- coding: utf-8 -*-
"""端到端关键点位置验证：与应用完全相同的路径，画点存图检查。"""
import sys
import time

sys.path.insert(0, '/root/YuProject')
import numpy as np

from maix import camera, image, nn

from core.pipeline import PoseEstimator

DET = '/root/YuProject/models/detect640m/model_13060.mud'
POSE = '/root/YuProject/models/pose_v3_224.onnx'


def even_crop(img, x, y, w, h):
    W, H = img.width(), img.height()
    x, y = max(0, int(x)), max(0, int(y))
    w, h = min(int(w), W - x), min(int(h), H - y)
    if w < 2 or h < 2:
        return None
    return img.crop(x & ~1, y & ~1, w & ~1, h & ~1)


cam = None
if len(sys.argv) > 1:
    img = image.load(sys.argv[1], image.Format.FMT_RGB888)
    print('静态图:', sys.argv[1], img.width(), 'x', img.height())
else:
    cam = camera.Camera(640, 480)
det = nn.YOLOv8(DET)
poser = PoseEstimator(POSE)
# 预热：ORT 加载后首次 NPU 推理静默失败
for _ in range(2):
    det.detect(img, conf_th=0.5)
if cam is not None:
    time.sleep(1.0)
    for _ in range(15):
        img = cam.read()
        time.sleep(0.05)

objs = det.detect(img, conf_th=0.3)
print('检出', len(objs))
best = max(objs, key=lambda o: o.score) if objs else None
if best:
    print(f'box=({best.x:.0f},{best.y:.0f},{best.w:.0f},{best.h:.0f}) cls={best.class_id} conf={best.score:.2f}')
    # 原始框红
    img.draw_rect(int(best.x), int(best.y), int(best.w), int(best.h), image.Color.from_rgb(255, 0, 0), 2)
    crop = even_crop(img, best.x, best.y, best.w, best.h)
    arr = np.frombuffer(crop.to_bytes(), np.uint8).reshape(crop.height(), crop.width(), 3)
    kpts, score = poser.infer(arr, is_rgb=True)
    print('pose score:', round(score, 3))
    if kpts is not None:
        ox, oy = int(best.x) & ~1, int(best.y) & ~1
        names = ['中心', '起点', '终点', '针尖']
        for i, (kx, ky) in enumerate(kpts):
            fx, fy = kx + ox, ky + oy
            print(f'  {names[i]}: crop=({kx:.0f},{ky:.0f}) 全图=({fx:.0f},{fy:.0f})')
            img.draw_circle(int(fx), int(fy), 5, image.Color.from_rgb(255, 255, 0), -1)
            img.draw_string(int(fx) + 8, int(fy) - 8, names[i], image.Color.from_rgb(255, 255, 0), 1.2)
    # 同时保存裸裁剪图，供人眼比对关键点是否真的在表盘特征上
    crop.save('/root/YuProject/tools/kpt_crop.jpg')
    print('裁剪图已存 /root/YuProject/tools/kpt_crop.jpg')

img.save('/root/YuProject/tools/kpt_full.jpg')
print('全图已存 /root/YuProject/tools/kpt_full.jpg')
