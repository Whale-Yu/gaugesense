# -*- coding: utf-8 -*-
"""旁白合成闭环：合成 → 本地 ASR 验证内容完整性 → 不合格自动重试（最多3次）。"""
import sys
import time
import wave
import os
import re
import shutil
import hashlib

sys.path.insert(0, '/root/gaugesense')
sys.path.insert(0, '/root/models/sensevoice-maixcam2')
import numpy as np
from services.tts import synthesize_wav, _voice_desc, PRESETS
from SenseVoiceAx import SenseVoiceAx

OUT = '/root/gaugesense/narration'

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

asr = SenseVoiceAx('/root/models/sensevoice-maixcam2/sensevoice.axmodel')


def wav_dur(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def transcribe(path):
    with wave.open(path) as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
    res = asr.infer_waveform(pcm, language='zh')
    text = ''.join(res)
    for tag in ('<|zh|>', '<|en|>', '<|yue|>', '<|endoftext|>', '<|neu|>'):
        text = text.replace(tag, '')
    return text.strip()


def clean(text):
    return re.sub(r'[，。：——？！、；\s（）()【】\[\]\-—]', '', text)


def verify(wav_path, text):
    """ASR 转写长度 ≥ 原文 55% 视为完整。"""
    try:
        tr = transcribe(wav_path)
    except Exception as e:
        return False, f'ASR失败 {e}'
    ratio = len(clean(tr)) / max(1, len(clean(text)))
    return ratio >= 0.55, f'转写比 {ratio:.2f}'


def synth_and_install(seg_id, text):
    """合成（带音色描述）→ 从 TTS 缓存取出 wav 安装到 narration 目录。"""
    wav = synthesize_wav(text)  # 已含音色描述，缓存键一致
    desc = _voice_desc()
    key = hashlib.md5((desc + text).encode('utf-8')).hexdigest()[:16]
    src = f'/root/gaugesense/tts_cache/{key}.wav'
    dst = f'{OUT}/{seg_id}.wav'
    shutil.copy(src, dst)
    return dst


def main():
    os.makedirs(OUT, exist_ok=True)
    ok_all = True
    for seg_id, text in NARRATION:
        done = False
        for attempt in range(1, 4):
            try:
                synth_and_install(seg_id, text)
            except Exception as e:
                print(f'[{seg_id}] 第{attempt}次合成异常: {type(e).__name__} {str(e)[:60]}，10s后重试')
                time.sleep(10)
                continue
            ok, info = verify(f'{OUT}/{seg_id}.wav', text)
            print(f'[{seg_id}] 第{attempt}次: {info}')
            if ok:
                done = True
                break
            time.sleep(5)
        if not done:
            print(f'[{seg_id}] ⚠️ 3次尝试均未通过验证，保留最后一次结果')
            ok_all = False
    print('=== 旁白闭环完成 ===' if ok_all else '=== 存在未通过段落 ===')


if __name__ == '__main__':
    main()
