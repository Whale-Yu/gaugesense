# -*- coding: utf-8 -*-
"""屏幕叠加层绘制：检测框/关键点/读数/状态色/趋势条。"""
from maix import image

COLOR_OK = image.Color.from_rgb(0, 200, 80)
COLOR_WARN = image.Color.from_rgb(255, 180, 0)
COLOR_ALARM = image.Color.from_rgb(255, 60, 60)
COLOR_KPT = image.Color.from_rgb(255, 0, 255)
COLOR_TEXT = image.Color.from_rgb(255, 255, 255)
COLOR_DIM = image.Color.from_rgb(160, 160, 160)

LEVEL_COLOR = {0: COLOR_OK, 1: COLOR_WARN, 2: COLOR_ALARM}


def draw_meter(img, box, level, reading, unit, kpts=None, spec=''):
    """画一个仪表的框 + 读数/规格 + 关键点。label 形如 1.66/25MPa。"""
    x, y, w, h = (int(v) for v in box)
    c = LEVEL_COLOR.get(level, COLOR_DIM)
    img.draw_rect(x, y, w, h, c, 2 if level == 0 else 3)
    label = f'{reading:.2f}/{spec}' if reading is not None and spec else '--'
    img.draw_string(x, max(0, y - 30), label, c, 1.6)
    if kpts:
        for kx, ky in kpts:
            img.draw_circle(int(kx), int(ky), 3, COLOR_KPT, -1)
        # 中心->针尖的指针线
        if len(kpts) >= 4:
            (cx, cy), (_, _), (_, _), (nx, ny) = kpts[:4]
            img.draw_line(int(cx), int(cy), int(nx), int(ny), COLOR_KPT, 2)


def draw_status_bar(img, fps, level, n_meters, pipeline, net_ok=True):
    """顶部状态栏。n_meters: 跟踪的仪表数量。"""
    c = LEVEL_COLOR.get(level, COLOR_DIM)
    img.draw_rect(0, 0, img.width(), 26, image.Color.from_rgb(0, 0, 0), -1)
    state = {0: 'OK', 1: 'WARN', 2: 'ALARM'}[level]
    unit = 'meter' if n_meters == 1 else 'meters'
    img.draw_string(6, 4, f'{state} {pipeline} {n_meters} {unit} {fps:.1f}fps', c, 1.2)
    if not net_ok:
        img.draw_string(img.width() - 110, 4, 'OFFLINE', COLOR_WARN, 1.2)


def draw_sparkline(img, x, y, w, h, series, full_scale, level=0):
    """底部趋势迷你图。"""
    c = LEVEL_COLOR.get(level, COLOR_DIM)
    img.draw_rect(x, y, w, h, image.Color.from_rgb(20, 20, 20), -1)
    img.draw_rect(x, y, w, h, COLOR_DIM, 1)
    if len(series) < 2:
        return
    n = len(series)
    for i in range(1, n):
        x0 = x + int((i - 1) / (n - 1) * w)
        x1 = x + int(i / (n - 1) * w)
        y0 = y + h - 2 - int(min(1.0, max(0.0, series[i - 1] / full_scale)) * (h - 4))
        y1 = y + h - 2 - int(min(1.0, max(0.0, series[i] / full_scale)) * (h - 4))
        img.draw_line(x0, y0, x1, y1, c, 1)
