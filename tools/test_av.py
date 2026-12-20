# -*- coding: utf-8 -*-
"""Phase 0 冒烟测试：摄像头采集 + 屏幕显示 + 扬声器播放。运行约 4 秒自动退出。"""
import numpy as np
from maix import camera, display, image, audio

# --- 摄像头 ---
cam = camera.Camera(640, 480)
img = cam.read()
print(f'摄像头 OK: {img.width()}x{img.height()}')
img.save('/root/YuProject/tools/cam_test.jpg')
print('已保存 /root/YuProject/tools/cam_test.jpg')

# --- 屏幕：显示 3 秒并叠加文字 ---
disp = display.Display()
for i in range(3):
    f = cam.read()
    f.draw_string(10, 10, 'YuProject screen OK', image.Color.from_rgb(0, 255, 0), 2)
    disp.show(f)
print('屏幕 OK')

# --- 扬声器：生成 1 秒 440Hz 正弦波播放 ---
sr = 16000
t = np.linspace(0, 1, sr, False)
tone = (np.sin(2 * np.pi * 440 * t) * 20000).astype(np.int16)
player = audio.Player(sample_rate=sr)
player.play(tone.tobytes())
print('音频 OK')
