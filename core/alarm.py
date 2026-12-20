# -*- coding: utf-8 -*-
"""按规格阈值告警：正常/低于阈值/高于阈值，带迟滞与节流。"""
import time

NORMAL, LOW, HIGH = 0, 1, 2
LEVEL_NAME = {NORMAL: '正常', LOW: '低于阈值', HIGH: '高于阈值'}

EVENT_THROTTLE = 1.0   # 同一设备事件最小间隔（秒）
RELEASE_MARGIN = 0.02  # 解除迟滞（满量程比例）


class AlarmChecker:
    """单块表状态判断。low/high 为绝对值，0 表示该方向不启用。"""

    def __init__(self, low=0.0, high=0.0, repeat_interval=30):
        self.low = low
        self.high = high
        self.repeat_interval = repeat_interval
        self.state = NORMAL
        self._last_event_t = 0.0

    def update(self, value, full_scale):
        margin = RELEASE_MARGIN * (full_scale or 1.0)
        prev = self.state
        if self.high > 0 and value > self.high:
            self.state = HIGH
        elif self.low > 0 and value < self.low:
            self.state = LOW
        elif self.state == HIGH and value <= self.high - margin:
            self.state = NORMAL
        elif self.state == LOW and value >= self.low + margin:
            self.state = NORMAL
        # 其余情况保持原状态（阈值附近防抖动）

        now = time.time()
        event = False
        if self.state != NORMAL:
            if self.state != prev:  # 新告警立即播报
                self._last_event_t = now
                event = True
            elif now - self._last_event_t >= min(self.repeat_interval, 9999) and now - self._last_event_t >= EVENT_THROTTLE:
                self._last_event_t = now
                event = True
        return self.state, event


def thresholds_for(cfg, full_scale):
    """按有效满量程取规格的 (低于阈值, 高于阈值)。"""
    a = cfg['alarm']
    key = {1.6: '1p6', 10.0: '10', 25.0: '25'}.get(float(full_scale),
                                                   str(full_scale).replace('.', 'p'))
    return float(a.get(f'low_{key}', 0.0)), float(a.get(f'high_{key}', 0.0))
