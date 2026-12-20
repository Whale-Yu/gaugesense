# -*- coding: utf-8 -*-
"""生成旁白字幕：每段 SRT（对应各自 wav）+ FULL.srt（对应合并全轨）。"""
import wave
import os
import re

OUT = '/root/gaugesense/narration'
SEGS = [
    ('S00', '在工厂、机房、泵房里，大量传统指针仪表仍在依赖人工巡检抄表——读数靠肉眼、误差靠经验、数据无法联网，异常发现总是慢一步。能不能不换表，就让它们智能起来？'),
    ('S01', '这是仪表哨兵——基于松果CAM的指针式仪表智能读数与预警终端。'),
    ('S02', '摄像头对准传统指针仪表，端侧NPU实时检测仪表、定位关键点——无需更换仪表，直接输出数字读数。'),
    ('S03', 'MiniCPM-V大模型自动识别仪表量程与单位——本地类别抖动时由云端接管修正，新表即插即用。'),
    ('S04', '拨动指针，读数越过安全阈值——系统立即告警：屏幕红色预警、语音播报现场情况、快照自动存证，飞书群同步收到告警卡片。'),
    ('S05', '告警记录自动分页保存，点击快照，即可回看告警时刻的现场画面。'),
    ('S06', '一键生成巡检摘要：MiniCPM5按规格总结运行情况、给出维护建议，并自动语音播报。'),
    ('S07', '数据概览统计各规格读数趋势，支持按日期回溯；资源监控显示端侧负载——这一切都运行在3.2TOPS的端侧NPU上。'),
    ('S08', '告警策略、云端模型、音色语言均可配置，支持中英双语，即时保存生效。'),
    ('S09', '仪表哨兵——让每一块传统仪表，都能智能发声。火种计划S2参赛作品，感谢观看。'),
]


def wav_dur(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def split_chunks(text, maxlen=16):
    """按标点切成短语，再合并到 <=maxlen 字的短句。"""
    parts = re.split(r'([，。：——？、])', text)
    phrases = []
    for i in range(0, len(parts), 2):
        seg = parts[i] + (parts[i + 1] if i + 1 < len(parts) else '')
        if seg:
            phrases.append(seg)
    out, cur = [], ''
    for ph in phrases:
        if len(cur) + len(ph) <= maxlen:
            cur += ph
        else:
            if cur:
                out.append(cur)
            cur = ph
    if cur:
        out.append(cur)
    return out


def fmt(t):
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = int(t % 60)
    ms = int(round((t - int(t)) * 1000))
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


def srt_blocks(text, duration, start_offset=0.0):
    chunks = split_chunks(text)
    total_chars = sum(len(c) for c in chunks) or 1
    blocks, idx = [], 1
    t = start_offset
    for c in chunks:
        cd = duration * len(c) / total_chars
        blocks.append(f'{idx}\n{fmt(start_offset + t)} --> {fmt(start_offset + t + cd)}\n{c}\n')
        t += cd
        idx += 1
    return chr(10).join(blocks), t + cd if chunks else start_offset


# 1) 每段独立 SRT（时间轴从 0 开始，对应各自 wav）
for seg_id, text in SEGS:
    wav = f'{OUT}/{seg_id}.wav'
    if not os.path.exists(wav):
        print(f'[skip] {seg_id}.wav 不存在')
        continue
    d = wav_dur(wav)
    content, _ = srt_blocks(text, d)
    with open(f'{OUT}/{seg_id}.srt', 'w', encoding='utf-8') as f:
        f.write(content)
    print(f'{seg_id}.srt ({d:.1f}s) OK')

# 2) FULL.srt（时间轴对应 FULL.wav：S00 起 0，之后每段 +0.6s 间隔）
t_cursor = 0.0
blocks_all = []
for seg_id, text in SEGS:
    wav = f'{OUT}/{seg_id}.wav'
    if not os.path.exists(wav):
        continue
    d = wav_dur(wav)
    content, end_t = srt_blocks(text, d, t_cursor)
    blocks_all.append(content)
    t_cursor = end_t + 0.6
with open(f'{OUT}/FULL.srt', 'w', encoding='utf-8') as f:
    f.write(chr(10).join(blocks_all))
print(f'FULL.srt OK（时间轴至 {t_cursor:.1f}s）')
