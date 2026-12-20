# -*- coding: utf-8 -*-
"""重生成全部旁白：合成 + SRT + FULL（对齐 docs/demo_script.md 详细版编号）。"""
import sys
import time
import wave
import os

sys.path.insert(0, '/root/gaugesense')
from services.tts import synthesize_wav, _wav_to_pcm

OUT = '/root/gaugesense/narration'

# 与 docs/demo_script.md 详细版分镜一一对应
NARRATION = [
    ('S00', '在工厂、机房、泵房里，大量传统指针仪表仍在依赖人工巡检抄表——读数靠肉眼、误差靠经验、数据无法联网，异常发现总是慢一步。能不能不换表，就让它们智能起来？'),
    ('S01', '仪表哨兵——基于松果CAM的一体化解决方案。点击图标，即刻进入值守状态：实时时钟、运行状态、六宫格功能入口，一目了然。'),
    ('S02', '摄像头对准传统指针仪表：端侧NPU实时检测仪表轮廓，关键点模型精确定位表盘中心、刻度起止与指针尖端——几何算法直接解算读数，全程无需更换仪表、无需人工参与。'),
    ('S03', 'MiniCPM-V大模型自动识别仪表的量程与单位——本地轻量模型类别抖动时，由云端接管修正；更换不同量程的新表，即插即用，无需重新训练。'),
    ('S04', '拨动指针——读数越过安全阈值！系统在半秒内完成判定：屏幕立即告警，语音播报现场情况，告警快照自动存证；飞书群同步收到告警卡片——从异常发生到推送抵达，全程秒级。'),
    ('S05', '所有告警事件自动分页归档——每条记录都关联着告警时刻的现场快照，点击即可回看大图。事后可查、过程可溯、责任可定。'),
    ('S06', '巡检摘要一键生成：MiniCPM5模型按规格总结运行情况——每个量程的平均读数、极值、告警次数逐项说明，最后给出总体评价与维护建议。数据范围可自由选择：最近三十条、一小时或当天，生成后自动语音播报。'),
    ('S07', '数据概览实时汇总：仪表规格数、记录总数、告警次数、最新读数，四项指标一目了然；多规格趋势图支持日期回溯与一键放大——每一块表的运行状态，尽在掌握。'),
    ('S08', '资源监控实时显示端侧负载——这一切，都运行在3.2TOPS的端侧NPU与447MB内存上，无需昂贵算力平台。'),
    ('S09', '全参数可视化配置：告警策略、检测与关键点模型参数、云端文本模型、VoxCPM2音色、音量与界面语言——支持中英双语，即改即生效；开机自启、扫码解绑，一键完成。'),
    ('S10', '仪表哨兵——让每一块传统仪表，都能智能发声。松果CAM×火种计划S2，感谢观看。'),
]


def wav_dur(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def split_chunks(text, maxlen=16):
    import re
    parts = re.split(r'([，。：——？、！])', text)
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
    return chr(10).join(blocks), (t + cd if chunks else start_offset)


os.makedirs(OUT, exist_ok=True)
durs = {}
for seg_id, text in NARRATION:
    t0 = time.time()
    wav = synthesize_wav(text)
    pcm, sr = _wav_to_pcm(wav)
    out = f'{OUT}/{seg_id}.wav'
    with wave.open(out, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm)
    d = len(pcm) / (sr * 2)
    durs[seg_id] = d
    print(f'[{seg_id}] {d:.1f}s OK')

# 清理不在清单内的旧分段
valid = {f'{sid}.wav' for sid, _ in NARRATION}
for f in os.listdir(OUT):
    if f.startswith('S') and f.endswith('.wav') and f not in valid:
        os.remove(f'{OUT}/{f}')
        print(f'清理旧文件: {f}')

# 每段 SRT
for seg_id, text in NARRATION:
    content, _ = srt_blocks(text, durs[seg_id])
    with open(f'{OUT}/{seg_id}.srt', 'w', encoding='utf-8') as f:
        f.write(content)
    print(f'[{seg_id}].srt OK')

# FULL：S00 起 0，段间 0.6s
t_cursor = 0.0
blocks_all = []
for seg_id, text in NARRATION:
    blocks, end_t = srt_blocks(text, durs[seg_id], t_cursor)
    blocks_all.append(blocks)
    t_cursor = end_t + 0.6
with open(f'{OUT}/FULL.srt', 'w', encoding='utf-8') as f:
    f.write(chr(10).join(blocks_all))
print(f'FULL.srt 时间轴至 {t_cursor:.1f}s')
print('全部完成')
