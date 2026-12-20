# -*- coding: utf-8 -*-
"""VoxCPM2 云端 TTS 实测：设备密钥 + 签名。"""
import os
import sys
import time

sys.path.insert(0, '/maixapp/apps/map_vision_cam2')
from map_demos.config import credentials
from map_demos import speech

OUT = '/root/YuProject/tts_cache/test_voxcpm.wav'

cred = credentials()
t0 = time.time()
speech.synthesize_wav(cred.api_key, '注意，压力表读数超限，请立即检查设备', OUT, signer=cred.signer)
size = os.path.getsize(OUT)
print('VoxCPM2 合成 OK:', size, 'bytes,', round(time.time() - t0, 1), 's')
