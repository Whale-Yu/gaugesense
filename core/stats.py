# -*- coding: utf-8 -*-
"""数据概览：从 CSV 读指定日期数据，按规格分组统计 + 趋势序列。"""
import time
from collections import defaultdict
from pathlib import Path

CSV = Path('/root/gaugesense/logs/readings.csv')


def load_day(date_str):
    """'2026-12-18' -> [{'t': 秒, 'spec': str, 'reading': float, 'status': str}, ...]"""
    rows = []
    if not CSV.exists():
        return rows
    try:
        for line in CSV.read_text(encoding='utf-8').splitlines()[1:]:
            parts = line.split(',')
            if len(parts) < 6 or not parts[0].startswith(date_str):
                continue
            try:
                hh, mm, ss = parts[0].split(' ')[1].split(':')
                t = int(hh) * 3600 + int(mm) * 60 + int(ss)
                rows.append({'t': t, 'spec': parts[2], 'reading': float(parts[4]), 'status': parts[5]})
            except (ValueError, IndexError):
                continue
    except Exception as e:
        print(f'[stats] 读取CSV失败: {e}')
    return rows


def summarize(rows):
    """按规格分组: {spec: {series, n, max, min, avg, alarms}}。"""
    groups = defaultdict(lambda: {'series': [], 'n': 0, 'max': None, 'min': None,
                                  'sum': 0.0, 'alarms': 0})
    for r in rows:
        g = groups[r['spec']]
        g['series'].append((r['t'], r['reading']))
        g['n'] += 1
        g['sum'] += r['reading']
        g['max'] = r['reading'] if g['max'] is None else max(g['max'], r['reading'])
        g['min'] = r['reading'] if g['min'] is None else min(g['min'], r['reading'])
        if r['status'] in ('高于阈值', '低于阈值'):
            g['alarms'] += 1
    for g in groups.values():
        g['avg'] = g['sum'] / g['n'] if g['n'] else 0
    return dict(groups)


def date_str(d):
    return time.strftime('%Y-%m-%d', d)


def shift_day(d, days):
    return time.localtime(time.mktime(d) + days * 86400)
