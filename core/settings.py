# -*- coding: utf-8 -*-
"""运行配置：加载/保存 settings.json + 设置页元数据（步进取值）。"""
import json
from pathlib import Path

PATH = Path('/root/gaugesense/config/settings.json')

DEFAULTS = {
    'alarm': {'event_interval': 30, 'tts_enabled': True,
              'low_1p6': 0.0, 'high_1p6': 1.45, 'low_10': 0.0, 'high_10': 9.0,
              'low_25': 0.0, 'high_25': 22.5},
    'detect': {'conf_th': 0.45, 'iou_th': 0.45, 'frame_skip': 2, 'lost_seconds': 3.0, 'min_box': 70},
    'pose': {'conf_th': 0.30, 'spread_min': 0.25, 'ratio_max': 1.15, 'median_window': 5},
    'pipeline': {'cloud_spec': True},
    'tts': {'voice': '默认', 'volume': 90},
    'text': {'model': 'MiniCPM5-2B'},
    'ui': {'lang': 'zh', 'autostart': False},
}

# ===== 界面语言 =====
LANG = 'zh'


def set_lang(l):
    global LANG
    LANG = l if l in ('zh', 'en') else 'zh'


def t(zh, en):
    return zh if LANG == 'zh' else en


def load():
    cfg = json.loads(json.dumps(DEFAULTS))  # 深拷贝默认
    try:
        if PATH.exists():
            saved = json.loads(PATH.read_text(encoding='utf-8'))
            for sec, items in saved.items():
                if sec in cfg:
                    cfg[sec].update(items)
    except Exception as e:
        print(f'[settings] 读取失败用默认: {e}')
    return cfg


def save(cfg):
    PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding='utf-8')


def _frange(a, b, step):
    vals, v = [], a
    while v <= b + 1e-9:
        vals.append(round(v, 2))
        v += step
    return vals


# 设置页条目: (分组标题, key路径, 显示名, 可选值列表)
ITEMS = [
    ('告警策略配置', 'alarm.event_interval', '告警重复间隔(秒)', [5, 10, 15, 30, 60, 300]),
    ('告警策略配置', 'alarm.tts_enabled', 'VoxCPM2语音播报', [True, False]),
    ('检测模型配置', 'detect.conf_th', '检测置信度', _frange(0.25, 0.70, 0.05)),
    ('检测模型配置', 'detect.frame_skip', '隔帧检测数', [1, 2, 3, 4]),
    ('检测模型配置', 'detect.min_box', '最小框尺寸(px)', [40, 70, 100, 140]),
    ('关键点模型配置', 'pose.conf_th', '关键点置信度', _frange(0.15, 0.60, 0.05)),
    ('关键点模型配置', 'pose.ratio_max', '读数合法上限', _frange(1.05, 1.30, 0.05)),
    ('云端模型配置', 'pipeline.cloud_spec', 'MiniCPM-V规格接管', [True, False]),
    ('云端模型配置', 'text.model', '文本模型', ['MiniCPM5-2B', 'MiniCPM5-15B-A2.5B', 'MiniCPM-V-4.7-1B']),
    ('云端模型配置', 'tts.voice', 'VoxCPM2音色', ['默认', '温柔女声', '沉稳男声', '清晰播报']),
    ('系统设置', 'tts.volume', '音量', _frange(30, 100, 10)),
    ('系统设置', 'ui.lang', '界面语言', ['zh', 'en']),
    ('系统设置', 'ui.autostart', '开机自启', [True, False]),
]

# 告警阈值合并行: (组, 低键, 高键, 中文名, 英文名, 可选值)
DUAL_ITEMS = [
    ('告警策略配置', 'alarm.low_1p6', 'alarm.high_1p6', '1.6MPa 阈值', '1.6MPa thresholds', _frange(0, 1.6, 0.05)),
    ('告警策略配置', 'alarm.low_10', 'alarm.high_10', '10MPa 阈值', '10MPa thresholds', _frange(0, 10, 0.5)),
    ('告警策略配置', 'alarm.low_25', 'alarm.high_25', '25MPa 阈值', '25MPa thresholds', _frange(0, 25, 0.5)),
]

# 与 ITEMS 对齐的英文文案（组名, 条目名）
ITEMS_EN = [
    ('Alarm Policy', 'alarm.event_interval', 'Alarm repeat interval (s)'),
    ('Alarm Policy', 'alarm.tts_enabled', 'VoxCPM2 voice broadcast'),
    ('Detection Model', 'detect.conf_th', 'Detect confidence'),
    ('Detection Model', 'detect.frame_skip', 'Frame skip'),
    ('Detection Model', 'detect.min_box', 'Min box size (px)'),
    ('Keypoint Model', 'pose.conf_th', 'Keypoint confidence'),
    ('Keypoint Model', 'pose.ratio_max', 'Reading valid max'),
    ('Cloud Models', 'pipeline.cloud_spec', 'MiniCPM-V spec takeover'),
    ('Cloud Models', 'text.model', 'Text model'),
    ('Cloud Models', 'tts.voice', 'VoxCPM2 voice'),
    ('System', 'tts.volume', 'Volume'),
    ('System', 'ui.lang', 'UI language'),
    ('System', 'ui.autostart', 'Auto-start on boot'),
]


def get(cfg, dotted):
    sec, key = dotted.split('.')
    return cfg[sec][key]


def set_value(cfg, dotted, value):
    sec, key = dotted.split('.')
    cfg[sec][key] = value


def step(cfg, dotted):
    """点一下取下一个可选值，循环。返回新值。"""
    for _, key, _, values in ITEMS:
        if key == dotted:
            cur = get(cfg, dotted)
            try:
                idx = values.index(cur)
            except ValueError:
                idx = -1
            new = values[(idx + 1) % len(values)]
            set_value(cfg, dotted, new)
            return new
    return None
