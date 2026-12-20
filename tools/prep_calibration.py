# -*- coding: utf-8 -*-
"""Phase 1 本机准备：抽样校准图集 + 基准推理（板端精度对照的 ground truth）。"""
import json
import random
import shutil
import sys
from pathlib import Path

SRC = Path(r"D:\Junyu_DataStorage\01_Workspace\Grad_20250212-基于深度学习的指针式仪表智能读数与预警系统")
OUT = Path(__file__).resolve().parents[1] / "models_src"

random.seed(42)


def sample_folder(src: Path, n: int, out_name: str):
    dst = OUT / out_name
    dst.mkdir(parents=True, exist_ok=True)
    imgs = sorted(p for p in src.iterdir() if p.suffix.lower() in {'.jpg', '.jpeg', '.png'})
    picked = random.sample(imgs, min(n, len(imgs)))
    for p in picked:
        shutil.copy2(p, dst / p.name)
    print(f'{out_name}: {len(picked)} 张 <- {src}')
    return dst


def reference_inference(imgs: list, tag: str):
    """用 onnx 模型跑基准推理，保存 boxes/keypoints/读数 JSON。"""
    from ultralytics import YOLO
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from core.reader import compute_gauge_reading

    FS = {0: 25.0, 1: 1.6, 2: 10.0}
    det = YOLO(str(OUT / 'detect_v2_640.onnx'), task='detect')
    pose = YOLO(str(OUT / 'pose_v3_320.onnx'), task='pose')
    results_out = {}
    for img_path in imgs:
        r = det(str(img_path), verbose=False)[0]
        dets = []
        for b in r.boxes:
            c = int(b.cls.item())
            x1, y1, x2, y2 = (round(v, 1) for v in b.xyxy[0].tolist())
            det_dict = {'cls': c, 'conf': round(float(b.conf), 3), 'xyxy': [x1, y1, x2, y2]}
            if c in FS:
                crop_path = img_path
                import cv2
                im = cv2.imread(str(img_path))
                crop = im[int(y1):int(y2), int(x1):int(x2)]
                pr = pose(crop, verbose=False)[0]
                if len(pr.keypoints):
                    kpts = pr.keypoints.data[0][:, :2].round(1).tolist()
                    det_dict['kpts'] = kpts
                    det_dict['reading'] = compute_gauge_reading(kpts, FS[c])
            dets.append(det_dict)
        results_out[img_path.name] = dets
    out_file = OUT / f'reference_{tag}.json'
    out_file.write_text(json.dumps(results_out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'基准推理 -> {out_file}')
    for k, v in list(results_out.items()):
        print(' ', k, json.dumps(v, ensure_ascii=False)[:180])


if __name__ == '__main__':
    det_dir = sample_folder(SRC / 'MeterDet/datasets/label_images/images', 60, 'calib_detect')
    pose_dir = sample_folder(SRC / 'MeterPose/datasets/meters_images', 60, 'calib_pose')
    # 基准推理用固定 3 张测试图
    test_dir = SRC / 'MeterReader/TestPart/test/images'
    tests = sorted(p for p in test_dir.iterdir() if p.suffix.lower() == '.jpg')[:3]
    reference_inference(tests, 'detect640_pose320')
