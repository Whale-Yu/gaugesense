# -*- coding: utf-8 -*-
"""Phase 0 冒烟测试：用板上凭据实测 MAP (MiniCPM-V) 视觉 API。
画一张带文字的图 -> 问 MiniCPM-V 图里写了什么。"""
import sys
sys.path.insert(0, '/maixapp/apps/map_vision_cam2')

import time
import numpy as np
import cv2

from map_demos.config import credentials
from map_demos import vision

img = np.full((240, 320, 3), 255, np.uint8)
cv2.putText(img, '12.5 MPa', (40, 130), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 3)
ok, buf = cv2.imencode('.jpg', img)
jpeg = buf.tobytes()
print(f'测试图 {len(jpeg)} 字节')

cred = credentials()
print(f'account={cred.account} key={cred.api_key[:14]}... signer={"yes" if cred.signer else "no"}')

t0 = time.time()
ans = vision.describe_jpeg(cred.api_key, jpeg, '图中写了什么数字和单位？只回答内容。', signer=cred.signer)
print(f'耗时 {time.time()-t0:.1f}s')
print('MiniCPM-V 回答:', ans)
