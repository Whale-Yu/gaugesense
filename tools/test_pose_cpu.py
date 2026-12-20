# -*- coding: utf-8 -*-
"""Phase 1: pose 模型板端 CPU (onnxruntime) 速度与功能测试，含 v8-pose 后处理。"""
import time
import numpy as np
import cv2
import onnxruntime as ort

MODEL = '/root/YuProject/models/pose_v3_320.onnx'
IMG = '/root/YuProject/models/test_roi.jpg'
NUM_KPT = 4
CONF_TH = 0.3
NMS_IOU = 0.45


def letterbox(img, sz):
    h, w = img.shape[:2]
    s = max(h, w) / sz
    nh, nw = min(sz, round(h / s)), min(sz, round(w / s))
    r = cv2.resize(img, (nw, nh))
    canvas = np.zeros((sz, sz, 3), np.uint8)
    canvas[:nh, :nw] = r
    return canvas, sz / max(h, w)


def decode(out, sz):
    """v8-pose onnx 输出 (1, 5+3K, N) -> [x1,y1,x2,y2,score,kpts(K*3)]（输入尺度坐标）"""
    o = np.asarray(out)
    while o.ndim > 2:
        o = o[0]  # (5+3K, N)
    print('解码输入形状:', o.shape)
    boxes = o[0:4].T  # cx,cy,w,h
    scores = o[4]
    kpts = o[5:5 + 3 * NUM_KPT]
    idx = scores > CONF_TH
    boxes, scores, kpts = boxes[idx], scores[idx], kpts[:, idx].T
    if not len(boxes):
        return []
    xy = np.empty_like(boxes)
    xy[:, 0] = boxes[:, 0] - boxes[:, 2] / 2
    xy[:, 1] = boxes[:, 1] - boxes[:, 3] / 2
    xy[:, 2] = boxes[:, 0] + boxes[:, 2] / 2
    xy[:, 3] = boxes[:, 1] + boxes[:, 3] / 2
    keep = []
    order = scores.argsort()[::-1]
    areas = (xy[:, 2] - xy[:, 0]) * (xy[:, 3] - xy[:, 1])
    for i in order:
        if all((xy[i, 2] < xy[j, 0]) | (xy[i, 0] > xy[j, 2]) | (xy[i, 3] < xy[j, 1]) | (xy[i, 1] > xy[j, 3]) for j in keep):
            keep.append(i)
    res = []
    for i in keep[:1]:  # ROI 内只取最优
        k = kpts[i].reshape(NUM_KPT, 3)
        res.append(np.concatenate([xy[i] / 1, [scores[i]], k[:, :2].flatten()]))
    return res


def main():
    so = ort.SessionOptions()
    so.intra_op_num_threads = 2
    sess = ort.InferenceSession(MODEL, so, providers=['CPUExecutionProvider'])
    inp = sess.get_inputs()[0]
    print(f'输入: {inp.name} {inp.shape}')
    print(f'输出: {sess.get_outputs()[0].shape}')

    img = cv2.imread(IMG)
    sz = inp.shape[2]
    lb, scale = letterbox(img, sz)
    rgb = cv2.cvtColor(lb, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    blob = rgb.transpose(2, 0, 1)[None]

    # 预热 + 计时
    out = sess.run(None, {inp.name: blob})[0]
    t0 = time.time()
    n = 10
    for _ in range(n):
        out = sess.run(None, {inp.name: blob})
    dt = (time.time() - t0) / n
    print(f'推理耗时: {dt * 1000:.0f} ms/帧 ({1 / dt:.1f} fps)')

    dets = decode(out, sz)
    for d in dets:
        box = (d[:4] * scale).round(1).tolist()
        kpts = (d[5:].reshape(NUM_KPT, 2) * scale).round(1).tolist()
        print(f'框: {box} 置信: {d[4]:.3f}')
        print(f'关键点: {kpts}')

    # 可视化
    for d in dets:
        x1, y1, x2, y2 = (d[:4] * scale).astype(int)
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 255, 0), 2)
        for px, py in d[5:].reshape(NUM_KPT, 2) * scale:
            cv2.circle(img, (int(px), int(py)), 4, (0, 0, 255), -1)
    cv2.imwrite('/root/YuProject/models/test_pose_out.jpg', img)
    print('已保存 /root/YuProject/models/test_pose_out.jpg')


if __name__ == '__main__':
    main()
