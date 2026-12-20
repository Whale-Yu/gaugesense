# -*- coding: utf-8 -*-
"""读数历史：内存环形缓冲 + CSV 巡检日志。"""
import csv
import threading
import time
from collections import deque
from pathlib import Path


class MeterHistory:
    """单块表的历史（时间戳, 读数），最多 capacity 条。"""

    def __init__(self, capacity=600):
        self.buf = deque(maxlen=capacity)

    def add(self, value):
        self.buf.append((time.time(), value))

    @property
    def last(self):
        return self.buf[-1][1] if self.buf else None

    def max_value(self, since=None):
        vals = [v for t, v in self.buf if since is None or t >= since]
        return max(vals) if vals else None

    def series(self, n=120):
        """最近 n 条读数序列（画趋势用）。"""
        return [v for _, v in list(self.buf)[-n:]]

    @property
    def updated_at(self):
        return self.buf[-1][0] if self.buf else 0.0


class CsvLogger:
    """追加式 CSV 巡检日志，板端存 /root/gaugesense/logs/readings.csv。"""

    HEADER = ['time', 'meter_id', 'spec', 'full_scale', 'reading', 'status', 'snapshot']

    def __init__(self, path='/root/gaugesense/logs/readings.csv'):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            with self.path.open('w', newline='', encoding='utf-8') as f:
                csv.writer(f).writerow(self.HEADER)
        self._fh = self.path.open('a', newline='', encoding='utf-8')
        self._w = csv.writer(self._fh)
        self._lock = threading.Lock()

    def log(self, meter_id, spec, full_scale, reading, status, snapshot=''):
        with self._lock:
            self._w.writerow([time.strftime('%Y-%m-%d %H:%M:%S'), meter_id, spec,
                              full_scale, reading, status, snapshot])
            self._fh.flush()

    def close(self):
        self._fh.close()
