# -*- coding: utf-8 -*-
"""资源监控：CPU/内存/磁盘/温度/运行时长采集（零外部依赖）。"""
import os
import time


class ResourceMonitor:
    """CPU 占用按 ≥0.5s 窗口差分计算，其余即时读取。"""

    def __init__(self):
        self.prev_idle = None
        self.prev_total = None
        self._snap = None
        self._snap_wall = 0.0

    @staticmethod
    def _cpu_times():
        with open('/proc/stat') as f:
            parts = f.readline().split()[1:]
        vals = [int(x) for x in parts[:8]]
        idle = vals[3] + (vals[4] if len(vals) > 4 else 0)  # idle + iowait
        return idle, sum(vals)

    def snapshot(self, min_interval=2.0):
        """整页资源快照：所有数据统一按 min_interval 节流，期间复用缓存。"""
        now = time.time()
        if self._snap is not None and now - self._snap_wall < min_interval:
            return self._snap
        # CPU：相邻两次快照差分（窗口即快照间隔）
        idle, total = self._cpu_times()
        cpu = None
        if self.prev_idle is not None and self._snap is not None:
            didle, dtot = idle - self.prev_idle, total - self.prev_total
            if dtot > 0:
                cpu = round(max(0.0, min(100.0, (1 - didle / dtot) * 100)), 1)
        self.prev_idle, self.prev_total = idle, total
        mu, mu_mb, mt_mb = self.mem()
        du, du_gb, dt_gb = self.disk()
        self._snap = {'cpu': cpu if cpu is not None else (self._snap['cpu'] if self._snap else None),
                      'npu': self.npu_pct(),
                      'cmm': self.cmm(),
                      'mem': (mu, mu_mb, mt_mb), 'disk': (du, du_gb, dt_gb),
                      'temp': self.temp(), 'csv_kb': self.csv_size_kb()}
        self._snap_wall = now
        return self._snap

    @staticmethod
    def mem():
        total = avail = None
        for line in open('/proc/meminfo'):
            k, v = line.split(':')
            if k == 'MemTotal':
                total = int(v.strip().split()[0])
            elif k == 'MemAvailable':
                avail = int(v.strip().split()[0])
        used_kb = total - avail
        return used_kb * 100 // total, used_kb // 1024, total // 1024

    @staticmethod
    def disk(path='/'):
        st = os.statvfs(path)
        total = st.f_blocks * st.f_frsize
        free = st.f_bavail * st.f_frsize
        return (total - free) * 100 // total, (total - free) // (1024 ** 3), total // (1024 ** 3)

    @staticmethod
    def temp():
        for p in ('/sys/class/thermal/thermal_zone0/temp',
                  '/sys/class/hwmon/hwmon0/temp1_input'):
            try:
                return int(open(p).read().strip()) / 1000
            except Exception:
                continue
        return None

    @staticmethod
    def uptime_parts():
        """返回 (天, 时, 分, 秒)。"""
        with open('/proc/uptime') as f:
            secs = int(float(f.read().split()[0]))
        d, r = divmod(secs, 86400)
        h, r = divmod(r, 3600)
        m, s = divmod(r, 60)
        return d, h, m, s

    @staticmethod
    def npu_pct():
        """NPU 负载：各核 utilization 平均值（%）。未启用则自动启用，首次返回 None。"""
        try:
            with open('/proc/ax_proc/npu/top') as f:
                txt = f.read()
            if 'not enabled' in txt or 'empty' in txt:
                with open('/proc/ax_proc/npu/enable', 'w') as f:
                    f.write('1')
                return None
            import re
            vals = [int(x) for x in re.findall(r'utilization:(\d+)%', txt)]
            return round(sum(vals) / len(vals)) if vals else None
        except Exception:
            return None

    @staticmethod
    def cmm():
        """媒体内存（CMM 首分区）：(占用%, 已用MB, 总MB)。"""
        try:
            import re
            txt = open('/proc/ax_proc/mem_cmm_info').read()
            total = re.search(r'Size=(\d+)KB', txt)
            used = re.search(r'Cur=(\d+)B', txt)
            if not total or not used:
                return None
            total_mb = int(total.group(1)) // 1024
            used_mb = int(used.group(1)) // (1024 * 1024)
            return used_mb * 100 // max(1, total_mb), used_mb, total_mb
        except Exception:
            return None

    @staticmethod
    def csv_size_kb(path='/root/gaugesense/logs/readings.csv'):
        try:
            return os.path.getsize(path) / 1024
        except Exception:
            return 0
