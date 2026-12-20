# -*- coding: utf-8 -*-
"""板上实测：新 prompt（按规格统计+告警明细）生成摘要。"""
import sys
import time

sys.path.insert(0, '/root/YuProject')
from services.map_client import make_text_request, send_text_request, MODEL_TEXT

lines = open('/root/YuProject/logs/readings.csv', encoding='utf-8').read().splitlines()[1:][-30:]
agg = {}
details = []
for l in lines:
    p = l.split(',')
    if len(p) < 6:
        continue
    try:
        r = float(p[4])
    except ValueError:
        continue
    a = agg.setdefault(p[2], {'n': 0, 'mx': None, 'mn': None, 'sm': 0.0, 'al': 0})
    a['n'] += 1
    a['sm'] += r
    a['mx'] = r if a['mx'] is None else max(a['mx'], r)
    a['mn'] = r if a['mn'] is None else min(a['mn'], r)
    if p[5] in ('高于阈值', '低于阈值'):
        a['al'] += 1
        if len(details) < 8:
            hm = p[0].split(' ')[1] if ' ' in p[0] else p[0]
            details.append(f'{hm} {p[2]} 读数{r:g} {p[5]}')

NL = chr(10)
stat = []
for k, v in agg.items():
    avg = v['sm'] / v['n']
    stat.append(f"{k}: 记录{v['n']}条, 平均{avg:.2f}, 最高{v['mx']:.2f}, 最低{v['mn']:.2f}, 告警{v['al']}次")
prompt = ('以下是指针仪表巡检数据的统计与告警明细：' + NL + NL.join(stat) + NL
          + (NL.join(details) if details else '近期无告警。') + NL
          + '请按规格分别说明其情况，最后给出总体状态与建议，'
            '不要提及表编号或仪表编号，不超过120字。')
print('=== PROMPT ===')
print(prompt)
print('=== 生成 ===')
t0 = time.time()
req = make_text_request(prompt, model=MODEL_TEXT)
ans = send_text_request(req, timeout=60)
print(f'({round(time.time() - t0, 1)}s)')
print(ans.strip())
