# -*- coding: utf-8 -*-
"""生成演示视频旁白音频：12 段（VoxCPM2 · 当前设置音色）+ 合并全轨。"""
import sys
import time
import wave

sys.path.insert(0, '/root/gaugesense')
from services.tts import synthesize_wav, _wav_to_pcm, PRESET_OFFLINE

OUT = '/root/gaugesense/narration'
NARRATION = [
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

import os
os.makedirs(OUT, exist_ok=True)
frames = []
total = 0.0

for seg_id, text in NARRATION:
    t0 = time.time()
    try:
        wav = synthesize_wav(text)
    except Exception as e:
        print(f'[{seg_id}] 合成失败: {type(e).__name__} {e} —— 用降级语替代')
        wav = synthesize_wav('网络异常，本段旁白请后期补充')
    pcm, sr = _wav_to_pcm(wav)
    out = f'{OUT}/{seg_id}.wav'
    with wave.open(out, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm)
    dur = len(pcm) / (sr * 2)
    total += dur
    frames.append((sr, pcm))
    frames.append((sr, b'\x00\x00' * int(sr * 0.6)))  # 段间 0.6s 静音
    print(f'[{seg_id}] {dur:.1f}s -> {out}')

# 合并全轨
import io
full = wave.open(f'{OUT}/FULL.wav', 'wb')
full.setnchannels(1)
full.setsampwidth(2)
full.setframerate(44100 if False else frames[0][0])
for sr, pcm in frames:
    full.writeframes(pcm)
full.close()
print(f'合并全轨: FULL.wav, 旁白总时长 {total:.1f}s')
