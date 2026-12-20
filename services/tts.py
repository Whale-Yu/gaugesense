# -*- coding: utf-8 -*-
"""语音播报：VoxCPM2 云端合成 + 音色选择（声音设计）+ 缓存 + 扬声器播放。

约束：
- 设备密钥签名依赖 signal，只能在主线程执行 → 合成必须发生在主线程
  （告警/摘要等事件本身在主循环中触发，天然满足；播放在线程异步进行）
- 播放线程不阻塞主循环（实测 play 释放 GIL）
- 音色 = 声音设计描述（写入目标文本开头），由设置 tts.voice 选择
"""
import hashlib
import io
import sys
import threading
import time
import wave
from pathlib import Path

if '/maixapp/apps/map_vision_cam2' not in sys.path:
    sys.path.insert(0, '/maixapp/apps/map_vision_cam2')

from maix import audio

CACHE_DIR = Path('/root/gaugesense/tts_cache')

# 音色（声音设计）：描述写入目标文本开头
VOICE_DESC = {
    '默认': '',
    '温柔女声': '[年轻女性、温柔清晰的声音]',
    '沉稳男声': '[成年男性、低沉稳重的声音]',
    '清晰播报': '[字正腔圆的播音员声音]',
}

# 预置语（启动后主循环节流合成进缓存）
PRESET_HIGH = '注意，仪表读数高于安全阈值，请立即检查设备'
PRESET_LOW = '注意，仪表读数低于安全阈值，请立即检查设备'
PRESET_ALARM = PRESET_HIGH  # 兼容旧默认
PRESET_RECOVER = '仪表读数已恢复正常'
PRESET_OFFLINE = '设备联网异常，语音服务降级'
PRESETS = [PRESET_HIGH, PRESET_LOW, PRESET_RECOVER, PRESET_OFFLINE]


def _voice_desc():
    """按设置取音色描述前缀。"""
    try:
        from core import settings as st
        return VOICE_DESC.get(st.load()['tts']['voice'], '')
    except Exception:
        return ''


def _cache_path(text, voice_tag=None):
    if voice_tag is None:
        voice_tag = _voice_desc()  # 统一：合成与播放查找都用同一把音色标签键
    key = hashlib.md5((voice_tag + text).encode('utf-8')).hexdigest()[:16]
    return CACHE_DIR / f'{key}.wav'


def synthesize_wav(text):
    """云端合成（仅主线程调用），返回 WAV 字节。音色由设置 tts.voice 决定。"""
    from map_demos.config import credentials
    from map_demos import speech
    cred = credentials()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    desc = _voice_desc()
    cache = _cache_path(text, desc)
    if cache.exists():
        return cache.read_bytes()
    tmp = CACHE_DIR / f'.{cache.stem}.tmp.wav'
    from services.netfix import open_ca
    speech.synthesize_wav(cred.api_key, desc + text, str(tmp), signer=cred.signer, opener=open_ca)
    tmp.rename(cache)
    return cache.read_bytes()


def _wav_to_pcm(wav_bytes):
    with wave.open(io.BytesIO(wav_bytes), 'rb') as w:
        return w.readframes(w.getnframes()), w.getframerate()


class Speaker:
    """异步播报；同一时间只播一条；未缓存文本回退预置语。"""

    PREWARM_INTERVAL = 8.0  # 秒

    GLOBAL_THROTTLE = 8.0  # 任意两次播报的最小间隔（秒），抑制阈值附近波动连发

    def __init__(self):
        self._lock = threading.Lock()
        self._last_try = 0.0
        self._last_play_start = 0.0
        CACHE_DIR.mkdir(parents=True, exist_ok=True)

    @property
    def ready(self):
        return all(_cache_path(t).exists() for t in PRESETS)

    def prewarm_step(self, now):
        """主线程周期调用：补一条未缓存的预置语（音色键随设置自动切换）。"""
        if self.ready or now - self._last_try < self.PREWARM_INTERVAL:
            return
        self._last_try = now
        for t in PRESETS:
            if not _cache_path(t).exists():
                try:
                    synthesize_wav(t)
                    print(f'[tts] 预合成完成: {t[:14]}..')
                except Exception as e:
                    print(f'[tts] 预合成失败(稍后重试): {type(e).__name__} {str(e)[:80]}')
                return

    def _play_cached(self, text, fallback):
        src = _cache_path(text)
        if not src.exists():
            if fallback is None:
                return  # 无兜底语：放弃播放
            src = _cache_path(fallback)
            if not src.exists():
                return
        pcm, sr = _wav_to_pcm(src.read_bytes())
        player = audio.Player(sample_rate=sr)
        try:
            from core import settings as _st
            player.volume(int(_st.load()['tts']['volume']))
        except Exception:
            player.volume(90)
        player.play(pcm)

    def speak(self, text, fallback=PRESET_HIGH):
        """线程播放缓存文本；未命中则播 fallback（预置语必在缓存）。"""
        def _run():
            if not self._lock.acquire(blocking=False):
                return
            try:
                if time.time() - self._last_play_start < self.GLOBAL_THROTTLE:
                    return  # 距上次播报过近，跳过本次（锁在 finally 释放）
                self._last_play_start = time.time()
                self._play_cached(text, fallback)
            except Exception as e:
                print(f'[tts] 播放失败: {type(e).__name__} {e}')
            finally:
                self._lock.release()
        threading.Thread(target=_run, daemon=True).start()

    def speak_now(self, text, fallback=PRESET_HIGH):
        """主线程合成（签名限制）+ 线程播放；失败回退同等级预置语（None=放弃播报）。"""
        try:
            synthesize_wav(text)
        except Exception as e:
            print(f'[tts] 动态合成失败: {type(e).__name__} {e}')
            if fallback is None:
                return
            text = fallback
        self.speak(text, fallback=fallback)


_speaker = None


def get_speaker():
    global _speaker
    if _speaker is None:
        _speaker = Speaker()
    return _speaker
