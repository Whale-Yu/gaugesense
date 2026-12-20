# -*- coding: utf-8 -*-
"""Phase 1 板端验证：detect+pose axmodel 精度与速度。
用法: python3 tools/test_npu.py <detect.mud> <pose.mud> [测试图.jpg ...]
输出每张图的 boxes/关键点/读数，并与 reference_*.json（若有）对比。"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.reader import compute_gauge_reading

from maix import image, nn

FS = {0: 25.0, 1: 1.6, 2: 10.0}


def main():
    det_mud, pose_mud = sys.argv[1], sys.argv[2]
    imgs = sys.argv[3:] or ['/root/YuProject/tools/test1.jpg']

    detector = nn.YOLO11(det_mud)
    poser = nn.YOLO11(pose_mud)
    print(f'模型加载 OK: {det_mud} + {pose_mud}')

    ref_path = Path('/root/YuProject/models/reference_detect640_pose320.json')
    ref = json.loads(ref_path.read_text()) if ref_path.exists() else {}

    for p in imgs:
        img = image.load(p, image.Format.FMT_RGB888)
        objs = detector.detect(img, conf_th=0.4, iou_th=0.45)
        out = []
        for o in objs:
            d = {'cls': o.class_id, 'conf': round(o.score, 3),
                 'xyxy': [round(o.x, 1), round(o.y, 1), round(o.x + o.w, 1), round(o.y + o.h, 1)]}
            if o.class_id in FS:
                crop = img.crop(int(o.x), int(o.y), int(o.w), int(o.h))
                pobjs = poser.detect(crop, conf_th=0.3, keypoint_th=0.3)
                if len(pobjs):
                    po = pobjs[0]
                    # 关键点从 ROI 坐标映射回全图
                    kpts = [[round(px + o.x, 1), round(py + o.y, 1)] for px, py in po.points]
                    d['kpts'] = kpts
                    d['reading'] = compute_gauge_reading(kpts, FS[o.class_id])
            out.append(d)
        print(p)
        for d in out:
            print('  ', json.dumps(d, ensure_ascii=False))
        if ref:
            base = Path(p).name
            if base in ref:
                rvals = [x.get('reading') for x in ref[base] if 'reading' in x]
                bvals = [x.get('reading') for x in out if 'reading' in x]
                print(f'  对照: 本机={rvals} 板端={bvals}')

    # 速度：相机 30 帧全链路
    from maix import camera
    cam = camera.Camera(640, 480)
    t0 = time.time()
    n = 0
    while time.time() - t0 < 6:
        f = cam.read()
        for o in detector.detect(f, conf_th=0.4):
            if o.class_id in FS:
                poser.detect(f.crop(int(o.x), int(o.y), int(o.w), int(o.h)), conf_th=0.3, keypoint_th=0.3)
        n += 1
    print(f'全链路速度: {n / (time.time() - t0):.1f} fps')


if __name__ == '__main__':
    main()
