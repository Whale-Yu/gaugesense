# -*- coding: utf-8 -*-
"""系统全功能自检：渲染马拉松 + 逻辑单测 + 数据管道。"""
import sys
import time
import traceback

sys.path.insert(0, '/root/YuProject')

PASS, FAIL = '[PASS]', '[FAIL]'
results = []


def check(name, fn):
    try:
        fn()
        results.append((name, True, ''))
    except Exception as e:
        results.append((name, False, f'{type(e).__name__}: {e}'))
        traceback.print_exc()


# ===== 1) 全页面渲染马拉松 =====
def t_renders():
    from core import settings as st
    from ui import pages
    from maix import image
    pages.load_fonts()
    cfg = st.load()

    def new():
        return image.Image(640, 480, image.Format.FMT_RGB888)

    # 顶栏：两链路 + 三状态
    for lvl in (0, 1, 2):
        pages.draw_top_bar(new(), lvl, 'YOLO+POSE')
        pages.draw_top_bar(new(), lvl, 'MiniCPM-V+POSE')
    # 按钮列
    pages.draw_buttons(new())
    # 监控页叠层（overlay）：三状态 + 关键点两种画法
    from ui import overlay
    base = new()
    overlay.draw_meter(base, (100, 100, 200, 200), 0, 1.23, 'MPa',
                       [[120, 150], [80, 220], [260, 230], [250, 120]], spec='25MPa')
    overlay.draw_meter(base, (100, 100, 200, 200), 1, 1.23, 'MPa', spec='1.6MPa')
    overlay.draw_meter(base, (100, 100, 200, 200), 2, 1.23, 'MPa',
                       kpts=[[120, 150], [80, 220], [260, 230], [250, 120]])
    # 设置页：全偏移步进扫过所有行 + 选中态
    for off in range(0, 1200, 100):
        pages.draw_settings_page(new(), cfg, 0, False, off)
    pages.draw_settings_page(new(), cfg, 3, True, 400)
    # 值滚轮：数值/布尔/字符串
    geo = pages.draw_value_picker(new(), '数值', [0, 0.5, 1.45, 22.5], 2, 88)
    assert 'ok' in geo and 'cancel' in geo
    pages.draw_value_picker(new(), '开关', [True, False], 0, 0)
    pages.draw_value_picker(new(), '语言', ['zh', 'en'], 1, 44)
    # 数据概览 + 放大 + 空数据
    from core import stats
    rows = stats.load_day('2026-12-20')
    g = stats.summarize(rows)
    canvas = new()
    pages.draw_data_page(canvas, '2026-12-20', g, len(rows), 0, 86400)
    pages.draw_chart(canvas, 8, 44, 624, 380, g, 0, 86400, '', big=True)
    pages.draw_data_page(new(), '2020-01-01', {}, 0, 0, 86400)
    # 告警记录：有快照/无快照混合 + 多页
    rows_mix = [(f'12-20 11:{i:02d}:00', '1.6MPa', '1.8', '高于阈值', f'/root/{i}.jpg') for i in range(6)]
    rows_mix += [(f'12-20 12:{i:02d}:00', '25MPa(AI)', '2.0', '低于阈值', '') for i in range(15)]
    pages.draw_log_page(new(), rows_mix, 0, 3, 21)
    pages.draw_log_page(new(), rows_mix, 2, 3, 21)
    # 摘要页：忙碌/空闲
    pages.draw_summary_page(new(), '巡检摘要', [], busy=True, scope_label='最近30条', anim=0)
    pages.draw_summary_page(new(), '巡检摘要', ['【1.6MPa】', '记录23条。', '【总体】', '正常。'],
                            scope_label='最近1小时', gen_time='12-20 14:32')
    # 资源页
    pages.draw_res_page(new(),
                        [('CPU', 76.6, '76.6%'), ('NPU', 1, '1%'), ('内存', 44, '44% 199/447M')],
                        [('SoC 温度', '38.4 ℃'), ('运行时长', '0天3小时'), ('巡检日志', '58 KB')])
    # 绑定页：未绑定/已绑定
    pages.draw_bind_page(new(), None, '', None, False, '')
    pages.draw_bind_page(new(), None, '识别成功，已绑定并推送测试消息', None, True,
                         'https://open.feishu.cn/open-apis/bot/v2/hook/x')


check('全页面渲染马拉松', t_renders)

# ===== 2) 告警状态机 =====
def t_alarm():
    from core.alarm import AlarmChecker
    c = AlarmChecker(4.5, 22.5, 300)
    seq = [(12.0, 0), (23.0, 2), (22.1, 2), (21.9, 0),
           (4.4, 1), (4.3, 1), (5.1, 0), (12.0, 0)]
    for v, expect in seq:
        lv, ev = c.update(v, 25.0)
        assert lv == expect, f'{v} -> {lv} != {expect}'
    from core import settings as st
    cfg = st.load()
    from core.alarm import thresholds_for
    lo, hi = thresholds_for(cfg, 25.0)
    assert (lo, hi) == (cfg['alarm']['low_25'], cfg['alarm']['high_25'])
    lo2, hi2 = thresholds_for(cfg, 1.6)
    assert lo2 == cfg['alarm']['low_1p6']


check('告警状态机+阈值解析', t_alarm)

# ===== 3) 设置行模型 =====
def t_settings_model():
    from ui import pages
    from core import settings as st
    rows = pages.settings_model(st.load())
    types = [r['type'] for r in rows]
    assert 'item' in types and 'dual' in types and 'action' in types
    for r in rows:
        if r['type'] == 'item':
            assert 'idx' in r and 'key' in r and 'val' in r
        elif r['type'] == 'dual':
            assert 'v1' in r and 'v2' in r
        elif r['type'] == 'action':
            assert 'name' in r and 'bound' in r


check('设置行模型', t_settings_model)

# ===== 4) 数据管道 =====
def t_stats():
    from core import stats
    import time as _t
    rows = stats.load_day('2026-12-20')
    g = stats.summarize(rows)
    for spec, d in g.items():
        assert d['n'] > 0 and d['max'] is not None and d['avg'] is not None
    assert stats.date_str(_t.localtime(0)) is not None


check('数据管道', t_stats)

# ===== 5) 资源监控 =====
def t_resource():
    from core.resource import ResourceMonitor
    m = ResourceMonitor()
    m.snapshot(0)
    time.sleep(1.1)
    snap = m.snapshot(0)
    assert 'cpu' in snap and 'mem' in snap and 'temp' in snap
    mu, mu_mb, mt_mb = snap['mem']
    assert 0 < mu <= 100 and mt_mb > 400


check('资源监控采集', t_resource)

# ===== 汇总 =====
fails = [r for r in results if not r[1]]
print(f'\n===== 自检汇总: {len(results) - len(fails)}/{len(results)} 通过 =====')
for name, ok, err in results:
    print(f'{PASS if ok else FAIL} {name}' + (f'  | {err}' if err else ''))
sys.exit(1 if fails else 0)
