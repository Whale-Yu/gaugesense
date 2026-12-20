# -*- coding: utf-8 -*-
"""指针式仪表读数核心算法（从 PC 端 gauge_service.py:87-111 移植，零第三方依赖）。

关键点约定（与训练标注一致，共 4 个）：
  0: 表盘中心
  1: 刻度起点（量程零位）
  2: 刻度终点（满量程位）
  3: 指针尖端
"""
import math


def _angle_deg(x1: float, y1: float, x2: float, y2: float) -> float:
    """向量 (x1,y1)->(x2,y2) 相对 x 轴正方向的夹角，顺时针系下 atan2 直接可用，归一到 [0,360)。"""
    deg = math.degrees(math.atan2(y2 - y1, x2 - x1))
    return (deg + 360.0) % 360.0


def compute_gauge_reading(kpts, full_scale: float) -> float:
    """由 4 个关键点与满量程计算读数。

    :param kpts: 形如 [[cx,cy],[sx,sy],[ex,ey],[nx,ny]]（图像像素坐标，y 向下）
    :param full_scale: 该表满量程数值
    :return: 读数（保留两位小数）
    """
    pts = [(float(p[0]), float(p[1])) for p in kpts[:4]]
    (c_x, c_y), (s_x, s_y), (e_x, e_y), (n_x, n_y) = pts

    theta_start = _angle_deg(c_x, c_y, s_x, s_y)
    theta_end = _angle_deg(c_x, c_y, e_x, e_y)
    theta_needle = _angle_deg(c_x, c_y, n_x, n_y)

    if theta_end < theta_start:
        theta_end += 360.0
    if theta_needle < theta_start:
        theta_needle += 360.0

    angle_range = theta_end - theta_start
    needle_offset = theta_needle - theta_start
    ratio = needle_offset / angle_range if angle_range != 0 else 0.0
    return round(ratio * full_scale, 2)
