# -*- coding: utf-8 -*-
"""触屏页面绘制：监控 HUD / 告警记录页。屏幕 640x480。"""
from maix import image
import time

from core import settings as st
from core.settings import t

W, H = 640, 480

# 中文字体（思源黑体，板载共享资源）
FONT_NAME = 'yucn'
FONT_PATH = '/maixapp/share/font/SourceHanSansCN-Regular.otf'

C_BG = image.Color.from_rgb(16, 18, 22)
C_PANEL = image.Color.from_rgb(28, 32, 40)
C_TEXT = image.Color.from_rgb(235, 235, 235)
C_DIM = image.Color.from_rgb(150, 155, 165)
C_ACCENT = image.Color.from_rgb(0, 190, 255)
C_OK = image.Color.from_rgb(0, 200, 80)
C_WARN = image.Color.from_rgb(255, 180, 0)
C_ALARM = image.Color.from_rgb(255, 60, 60)

LEVEL_COLOR = {0: C_OK, 1: C_WARN, 2: C_ALARM}

TOP_H = 30
BTN_H, BTN_GAP = 44, 8
BTN_KEYS = ['btn_data', 'btn_summary', 'btn_log', 'btn_res', 'btn_set', 'btn_exit']
BTN_W = (W - 20 - BTN_GAP * (len(BTN_KEYS) - 1)) // len(BTN_KEYS)  # 底部横排自适应


def load_fonts():
    """加载中文字体并设为默认（draw_string 即可写中文）。"""
    try:
        image.load_font(FONT_NAME, FONT_PATH, size=22)
        image.set_default_font(FONT_NAME)
        return True
    except Exception as e:
        print(f'[ui] 中文字体加载失败(回退ASCII): {e}')
        return False


def btn_rect(i):
    """第 i 个底部按钮的 (x, y, w, h)。"""
    x = 10 + i * (BTN_W + BTN_GAP)
    return (x, H - BTN_H - 8, BTN_W, BTN_H)


def _capsule(img, x, y, w, h, r, color):
    """填充胶囊（圆角矩形近似）：直边矩形 + 4 角圆盖。"""
    img.draw_rect(x, y + r, w, h - 2 * r, color, -1)
    img.draw_rect(x + r, y, w - 2 * r, h, color, -1)
    img.draw_circle(x + r, y + r, r, color, -1)
    img.draw_circle(x + w - r - 1, y + r, r, color, -1)
    img.draw_circle(x + r, y + h - r - 1, r, color, -1)
    img.draw_circle(x + w - r - 1, y + h - r - 1, r, color, -1)


def draw_buttons(img, active=-1):
    """底部横向悬浮按钮栏：圆角胶囊 + 描边 + 选中高亮。"""
    for i, bk in enumerate(BTN_KEYS):
        label = t('数据概览 巡检摘要 告警记录 资源监控 设置 退出'.split()[i],
                  'Data Summary Log Resource Settings Exit'.split()[i])
        x, y, w, h = btn_rect(i)
        sel = (i == active)
        outline = image.Color.from_rgb(0, 130, 190) if sel else image.Color.from_rgb(64, 72, 88)
        fill = image.Color.from_rgb(0, 110, 165) if sel else image.Color.from_rgb(16, 20, 28)
        _capsule(img, x - 2, y - 2, w + 4, h + 4, 12, outline)
        _capsule(img, x, y, w, h, 10, fill)
        tw = int(len(label) * (22 if any(ord(ch) > 127 for ch in label) else 11))
        img.draw_string(x + max(4, (w - tw) // 2), y + (h - 22) // 2, label, C_TEXT, 1.0)





def draw_top_bar(img, level, pipeline):
    """顶部状态栏：状态+链路(左) | 软件名(中) | 数量+帧率(右)。"""
    c = LEVEL_COLOR.get(level, C_DIM)
    img.draw_rect(0, 0, W, TOP_H, image.Color.from_rgb(10, 10, 12), -1)

    def cy(scale, latin=False):
        """按可见字高居中：拉丁/数字字形较矮，需要向下补 3px 才与中文同一中线。"""
        base = max(0, (TOP_H - int(22 * scale)) // 2)
        return base + (3 if latin else 0)

    state = {0: t('正常', 'OK'), 1: t('告警', 'ALARM'), 2: t('告警', 'ALARM')}[level]
    img.draw_circle(12, TOP_H // 2, 6, c, -1)
    img.draw_string(26, cy(1.0), state, c, 1.0)
    img.draw_string(26 + int(sum(22 if ord(ch) > 0x2E80 else 12 for ch in state) * 1.0) + 14, cy(0.9, latin=True), pipeline, C_DIM, 0.9)
    img.draw_string(W // 2 - 48, cy(1.1), t('仪表哨兵', 'GaugeSense'), C_ACCENT, 1.1)
    _dt = time.strftime('%Y-%m-%d %H:%M:%S')
    _dtw = sum(22 if ord(ch) > 0x2E80 else 12 for ch in _dt) * 1.0
    img.draw_string(W - int(_dtw), cy(1.0, latin=True), _dt, C_DIM, 1.0)


BACK_RECT = (W - 100, 8, 92, 38)


def draw_back_btn(img):
    """右上返回按钮（子页面用），避开左上标题。"""
    x, y, w, h = BACK_RECT
    img.draw_rect(x, y, w, h, C_PANEL, 1)
    img.draw_rect(x + 1, y + 1, w - 2, h - 2, image.Color.from_rgb(10, 10, 12), -1)
    img.draw_rect(x + 1, y + 1, w - 2, h - 2, C_ACCENT, 1)
    img.draw_string(x + 12, y + 8, t('< 返回', '< Back'), C_TEXT, 1.0)


LOG_ROWS_PAGE = 10
LOG_PREV_RECT = (40, H - 42, 130, 36)
LOG_NEXT_RECT = (W - 170, H - 42, 130, 36)


LOG_SNAP_CHIP = (540, 0, 84, 30)  # x 固定，y 随行

# 摘要页：范围 chip / 重新生成按钮 / 技术栈行
TECH_Y = 52
SCOPE_RECT = (138, H - 64, 170, 44)  # 与重新生成同行居中
REGEN_RECT = (332, H - 64, 170, 44)


def draw_log_page(img, rows, page, total, n_total):
    """告警记录页：全量分页 + 每行快照按钮。返回 [(rect, snap_path)]。"""
    img.draw_rect(0, 0, W, H, C_BG, -1)
    img.draw_string(20, 12, t('告警记录', 'Alarm Log'), C_TEXT, 1.6)
    img.draw_string(24, 48, t('共', 'Total') + f' {n_total} ' + t('条', '') + f'  ·  {page + 1}/{total}', C_DIM, 0.9)
    y = 76
    snap_rects = []
    if not rows:
        img.draw_string(20, y, t('暂无告警', 'No alarms'), C_DIM, 1.2)
    for ts_, spec, reading, status, snap in rows:
        c = C_ALARM if status == '高于阈值' else C_WARN
        img.draw_string(20, y, ts_, C_DIM, 1.0)
        img.draw_string(180, y, str(spec), C_TEXT, 1.0)
        img.draw_string(310, y, str(reading), C_TEXT, 1.0)
        img.draw_string(430, y, str(status), c, 1.0)
        # 快照列：有快照画青色按钮（可点），无快照显示 -
        if snap:
            rect = (LOG_SNAP_CHIP[0], y - 4, LOG_SNAP_CHIP[2], LOG_SNAP_CHIP[3])
            img.draw_rect(rect[0], rect[1], rect[2], rect[3], C_PANEL, 1)
            img.draw_string(rect[0] + 14, y, t('快照', 'Snap'), C_ACCENT, 1.0)
            snap_rects.append((rect, snap))
        else:
            img.draw_string(LOG_SNAP_CHIP[0] + 14, y, '-', C_DIM, 1.0)
        y += 34
        if y < H - 50:
            img.draw_line(16, y - 8, W - 16, y - 8, C_PANEL, 1)
    # 分页栏
    img.draw_rect(0, H - 50, W, 50, image.Color.from_rgb(10, 10, 12), -1)
    for r, lab, en in ((LOG_PREV_RECT, '< 上一页', '< Prev'), (LOG_NEXT_RECT, '下一页 >', 'Next >')):
        img.draw_rect(r[0], r[1], r[2], r[3], C_PANEL, 1)
        img.draw_string(r[0] + 14, r[1] + 8, t(lab, en), C_TEXT, 1.1)
    return snap_rects


def draw_summary_page(img, title, lines, busy=False, scope_label='', gen_time='', anim=0, tech_label=''):
    """巡检摘要页：范围切换 + 文本卡 + 重新生成按钮。"""
    img.draw_rect(0, 0, W, H, C_BG, -1)
    img.draw_string(20, 10, title, C_TEXT, 1.5)
    # 顶部：技术栈说明
    if tech_label:
        img.draw_string(20, TECH_Y, tech_label, C_DIM, 0.9)
    if gen_time:
        img.draw_string(W - 250, 54, t('生成于 ', 'Gen ') + gen_time, C_DIM, 0.9)
    # 摘要文本卡
    card_y, card_h = 92, H - 92 - 70
    img.draw_rect(16, card_y, W - 32, card_h, C_PANEL, 1)
    img.draw_rect(17, card_y + 1, W - 34, card_h - 2, image.Color.from_rgb(12, 14, 18), -1)
    img.draw_rect(17, card_y + 1, W - 34, card_h - 2, C_PANEL, 1)
    if busy:
        dots = '●' * (1 + anim % 3)
        img.draw_string(W // 2 - 120, card_y + card_h // 2 - 44,
                        t('正在生成巡检摘要 ', 'Generating ') + dots, C_ACCENT, 1.3)
        img.draw_string(W // 2 - 140, card_y + card_h // 2 + 10,
                        t('基于所选范围的数据，请稍候', 'based on the selected scope'), C_DIM, 0.95)
    else:
        y = card_y + 14
        if not lines:
            img.draw_string(24, y, t('暂无摘要，点击下方重新生成', 'No summary yet, tap regenerate'), C_DIM, 1.05)
        first = True
        for line in lines[:14]:
            if line.startswith('【') and not first:
                y += 12  # 分节空隙
            img.draw_string(24, y, line, C_ACCENT if line.startswith('【') else C_TEXT, 0.95)
            y += 24
            first = False
    # 底部操作栏：范围(左) + 重新生成(右)
    img.draw_rect(0, H - 64, W, 64, image.Color.from_rgb(10, 10, 12), -1)
    img.draw_rect(SCOPE_RECT[0], SCOPE_RECT[1], SCOPE_RECT[2], SCOPE_RECT[3], C_PANEL, 1)
    _sl = t('调整范围', 'Adjust Scope')
    _sw = sum(22 if ord(ch) > 0x2E80 else 12 for ch in _sl) * 1.1
    img.draw_string(SCOPE_RECT[0] + int((SCOPE_RECT[2] - _sw) // 2), SCOPE_RECT[1] + 11, _sl, C_TEXT, 1.1)
    img.draw_rect(REGEN_RECT[0], REGEN_RECT[1], REGEN_RECT[2], REGEN_RECT[3],
                  C_PANEL if busy else C_OK, 2)
    _rt = t('重新生成', 'Regenerate') + ('...' if busy else '')
    _rw = sum(22 if ord(ch) > 0x2E80 else 12 for ch in _rt) * 1.2
    img.draw_string(REGEN_RECT[0] + int((REGEN_RECT[2] - _rw) // 2), REGEN_RECT[1] + 10, _rt, C_DIM if busy else C_TEXT, 1.2)


SET_ROW_H = 52
SET_GROUP_H = 30
PICK_ROW_H = 44
CHIP_W = 104


def settings_model(cfg):
    """设置页行模型: group / item / dual（告警阈值合并行）。"""
    rows = []
    last = None
    for i, (g, k, n, vals) in enumerate(st.ITEMS):
        if g != last:
            rows.append({'type': 'group', 'name': g if st.LANG == 'zh' else st.ITEMS_EN[i][0]})
            last = g
        if k == 'alarm.event_interval':  # 告警策略配置组：规格阈值行在最前
            for dg, k1, k2, zn, en, dvals in st.DUAL_ITEMS:
                rows.append({'type': 'dual', 'k1': k1, 'k2': k2,
                             'name': zn if st.LANG == 'zh' else en,
                             'v1': st.get(cfg, k1), 'v2': st.get(cfg, k2), 'vals': dvals})
        rows.append({'type': 'item', 'idx': i, 'key': k,
                     'name': n if st.LANG == 'zh' else st.ITEMS_EN[i][2],
                     'val': st.get(cfg, k), 'vals': vals})
        if k == 'alarm.tts_enabled':  # 告警策略配置组尾部：推送绑定行动行
            try:
                from services import notifier as _nf
                bound = _nf.push_status()[0]
            except Exception:
                bound = False
            rows.append({'type': 'action', 'key': 'notify.bind',
                         'name': t('推送绑定(飞书)', 'Push binding (Feishu)'),
                         'val': t('已绑定', 'Bound') if bound else t('未绑定', 'Unbound'),
                         'bound': bound})
    return rows


def _fmt_val(v):
    if isinstance(v, bool):  # 严格类型判断：1.0/0.0 是数值不是布尔
        return t('开', 'On') if v is True else t('关', 'Off')
    if isinstance(v, str):  # 字符串值（如界面语言 zh/en）：选项文案跟随当前界面语言
        return {'zh': t('中文', 'Chinese'), 'en': t('英文', 'English')}.get(v, v)
    if v == 0:
        return t('关闭', 'Off')
    return f'{v:g}'


def draw_settings_page(img, cfg, sel, dirty, offset=0):
    """设置页：普通条目行 + 告警阈值合并行（低/高两枚值片）。"""
    img.draw_rect(0, 0, W, H, C_BG, -1)
    img.draw_string(20, 12, t('设置', 'Settings'), C_TEXT, 1.5)
    if dirty:
        img.draw_string(90, 18, t('* 未保存', '* unsaved'), C_WARN, 0.9)
    img.draw_string(W - 210, 18, t('上下滑动翻页', 'swipe to scroll'), C_DIM, 0.8)
    y = 56 - offset
    first_group = True
    for r in settings_model(cfg):
        if r['type'] == 'group':
            if not first_group:
                y += 14  # 分组与分组之间的空隙
            if 30 <= y <= H - 40:
                img.draw_rect(18, y + 2, 4, 26, C_ACCENT, -1)
                img.draw_string(30, y, '[' + r['name'] + ']', C_ACCENT, 1.4)
            y += SET_GROUP_H + 6
            first_group = False
            continue
        if 40 <= y <= H - 20:
            if r['type'] in ('item', 'action'):
                c = image.Color.from_rgb(0, 130, 210) if r.get('idx', -1) == sel else C_PANEL
                img.draw_rect(16, y, W - 32, SET_ROW_H, c, 1)
                img.draw_rect(17, y + 1, W - 34, SET_ROW_H - 2, image.Color.from_rgb(12, 14, 18), -1)
                img.draw_rect(17, y + 1, W - 34, SET_ROW_H - 2, c, 1)
                img.draw_string(30, y + 15, r['name'], C_TEXT, 1.2)
                # 值+箭头：按估宽右对齐，长值（如 VoxCPM2音色）不越界
                full = _fmt_val(r['val']) + ' >'
                tw = sum(22 if ord(ch) > 0x2E80 else 12 for ch in full) * 1.2
                vcol = C_OK if (r['type'] == 'action' and r.get('bound')) else (C_TEXT if r.get('idx', -1) == sel else C_DIM)
                img.draw_string(min(W - 130, W - 26 - int(tw)), y + 15, full, vcol, 1.2)
            else:  # dual：一行 = 名称 + 低/高两枚值片（点左片调低、右片调高）
                img.draw_rect(16, y, W - 32, SET_ROW_H, C_PANEL, 1)
                img.draw_rect(17, y + 1, W - 34, SET_ROW_H - 2, image.Color.from_rgb(12, 14, 18), -1)
                img.draw_rect(17, y + 1, W - 34, SET_ROW_H - 2, C_PANEL, 1)
                img.draw_string(30, y + 15, r['name'], C_TEXT, 1.2)
                for kx, lab, v, cc in ((W - 232, t('低', 'L'), r['v1'], C_OK),
                                       (W - 122, t('高', 'H'), r['v2'], C_ALARM)):
                    bg = image.Color.from_rgb(20, 34, 24) if cc is C_OK else image.Color.from_rgb(40, 22, 22)
                    img.draw_rect(kx, y + 9, CHIP_W, SET_ROW_H - 18, bg, -1)
                    img.draw_rect(kx, y + 9, CHIP_W, SET_ROW_H - 18, cc, 1)
                    img.draw_string(kx + 8, y + 15, f'{lab} {_fmt_val(v)}', C_TEXT, 1.0)
        y += SET_ROW_H + 6
    img.draw_rect(0, H - 46, W, 46, image.Color.from_rgb(8, 10, 14), -1)
    img.draw_string(20, H - 34, t('点条目修改数值，即时保存生效', 'Tap to edit, saved instantly'), C_DIM, 0.9)
    return y + offset


def settings_hit(tx, ty, offset):
    """设置页命中：返回 {'type':'item',...} 或 {'type':'dual',...} 或 None。"""
    y = 56 - offset
    first_group = True
    for r in settings_model(st.load()):
        if r['type'] == 'group':
            if not first_group:
                y += 14
            y += SET_GROUP_H + 6
            first_group = False
            continue
        if 40 <= y <= H - 20 and 16 <= tx <= W - 16 and y <= ty <= y + SET_ROW_H:
            if r['type'] == 'action':
                return {'type': 'action', 'key': r['key']}
            if r['type'] == 'item':
                return {'type': 'item', 'idx': r['idx'], 'key': r['key'], 'vals': r['vals'], 'name': r['name']}
            # dual：仅点击 低/高 值片才弹配置，行内其他区域无操作
            low_chip = (W - 232, tx) and (W - 232 <= tx < W - 122)
            high_chip = W - 122 <= tx <= W - 18
            if low_chip:
                return {'type': 'dual', 'key': r['k1'], 'vals': r['vals'],
                        'name': r['name'] + ' ' + t('低于', 'low')}
            if high_chip:
                return {'type': 'dual', 'key': r['k2'], 'vals': r['vals'],
                        'name': r['name'] + ' ' + t('高于', 'high')}
            return None
        y += SET_ROW_H + 6
    return None


def settings_rows():
    """返回 [(group, key, name), ...]，供命中测试。"""
    from core import settings as st
    return [(g, k, n) for g, k, n, _ in st.ITEMS]


def draw_value_picker(img, name, values, idx, offset):
    """全屏数值滚轮弹窗（类闹钟选时间）：中间高亮，拖动滚动，底部取消/保存。"""
    img.draw_rect(0, 0, W, H, image.Color.from_rgb(8, 10, 14), -1)
    img.draw_string(24, 14, t('调整: ', 'Adjust: ') + name, C_TEXT, 1.3)
    # 范围说明（布尔项不显示）
    nums = [v for v in values if isinstance(v, (int, float))]
    if nums:
        rng = f'{min(nums):g} ~ {max(nums):g}' + (t('（0=关闭）', ' (0=off)') if 0 in nums else '')
        img.draw_string(24, 44, t('上下拖动数值', 'Drag to scroll') + '  |  ' + t('范围', 'Range') + ': ' + rng, C_DIM, 0.85)
    else:
        img.draw_string(24, 44, t('上下拖动数值', 'Drag to scroll'), C_DIM, 0.85)
    # 滚轮区（拉伸到按钮上方，充分利用空间）
    top, wheel_h = 62, H - 62 - 66 - 6
    cy = top + wheel_h // 2
    img.draw_rect(20, top, W - 40, wheel_h, C_PANEL, 1)
    img.draw_rect(20, cy - PICK_ROW_H // 2, W - 40, PICK_ROW_H, image.Color.from_rgb(0, 130, 210), 2)
    y = cy - offset
    for i, v in enumerate(values):
        if top <= y <= top + wheel_h - PICK_ROW_H:  # 整行文字严格落在轮盘框内，不越界压标题
            in_mid = abs(y - cy) < PICK_ROW_H // 2
            if isinstance(v, bool):
                vs = '开' if v is True else '关'
            elif isinstance(v, str):
                vs = {'zh': t('中文', 'Chinese'), 'en': t('英文', 'English')}.get(v, v)
            else:
                vs = t('关闭', 'Off') if v == 0 else str(v)
            img.draw_string(W // 2 - 30, y - 14, vs, C_TEXT if in_mid else C_DIM, 1.4 if in_mid else 1.1)
        y += PICK_ROW_H
    # 按钮
    bw, bh = 150, 52
    yb = H - bh - 14
    img.draw_rect(W // 2 - bw - 10, yb, bw, bh, C_DIM, 2)
    img.draw_string(W // 2 - bw - 10 + 40, yb + 14, t('取消', 'Cancel'), C_TEXT, 1.3)
    img.draw_rect(W // 2 + 10, yb, bw, bh, C_OK, 2)
    img.draw_string(W // 2 + 10 + 40, yb + 14, t('保存', 'Save'), C_TEXT, 1.3)
    return {'cancel': (W // 2 - bw - 10, yb, bw, bh), 'ok': (W // 2 + 10, yb, bw, bh),
            'wheel_top': top, 'wheel_h': wheel_h, 'center_y': cy}


SPEC_COLORS = [image.Color.from_rgb(255, 90, 90), image.Color.from_rgb(80, 180, 255),
               image.Color.from_rgb(255, 190, 60), image.Color.from_rgb(160, 120, 255),
               image.Color.from_rgb(90, 220, 140)]


def _fmt_t(sec):
    return f'{sec // 3600:02d}:{sec % 3600 // 60:02d}'


def draw_chart(img, x, y, w, h, groups, t0, t1, title, big=False, zoom_icon=False):
    """多规格趋势图。groups: {spec: {'series': [(t, v)]}}。zoom_icon: 右上角放大镜提示。"""
    img.draw_rect(x, y, w, h, C_PANEL, 1)
    if title:
        img.draw_string(x + 6, y + 4, title, C_DIM, 1.0 if big else 0.8)
    if zoom_icon:
        # 放大镜图标（圆 + 柄），点击作用域仍是整个图表
        icx, icy, r = x + w - 26, y + 16, 8
        img.draw_circle(icx, icy, r, C_TEXT, 2)
        img.draw_line(icx + r - 3, icy + r - 3, icx + r + 5, icy + r + 5, C_TEXT, 2)
    if t1 <= t0 or not any(g['series'] for g in groups.values()):
        img.draw_string(x + w // 2 - 40, y + h // 2 - 10, t('暂无数据', 'No data'), C_DIM, 1.0)
        return
    all_v = [v for g in groups.values() for _, v in g['series']]
    vmax = max(all_v) if all_v else 1.0
    vmax = vmax * 1.1 or 1.0
    pad_l, pad_b, pad_t = (56, 30, 26) if big else (6, 14, 18)
    cx0, cy0 = x + pad_l, y + pad_t
    cw, ch = w - pad_l - 8, h - pad_t - pad_b
    if cw < 20 or ch < 20:
        return
    # y 轴刻度
    ticks = 4 if big else 2
    for i in range(ticks + 1):
        v = vmax * i / ticks
        yy = cy0 + ch - int(i / ticks * ch)
        img.draw_line(cx0, yy, cx0 + cw, yy, image.Color.from_rgb(45, 50, 60), 1)
        if big:
            img.draw_string(x + 4, yy - 8, f'{v:.1f}', C_DIM, 0.8)
    # x 轴刻度
    for i in range(5):
        tt = t0 + (t1 - t0) * i / 4
        xx = cx0 + int(i / 4 * cw)
        if big:
            img.draw_string(xx - 22, y + h - 22, _fmt_t(int(tt)), C_DIM, 0.8)
    # 各规格曲线
    for gi, (spec, g) in enumerate(groups.items()):
        c = SPEC_COLORS[gi % len(SPEC_COLORS)]
        pts = g['series']
        for i in range(1, len(pts)):
            px0 = cx0 + int((pts[i - 1][0] - t0) / (t1 - t0) * cw)
            py0 = cy0 + ch - int(pts[i - 1][1] / vmax * ch)
            px1 = cx0 + int((pts[i][0] - t0) / (t1 - t0) * cw)
            py1 = cy0 + ch - int(pts[i][1] / vmax * ch)
            img.draw_line(px0, py0, px1, py1, c, 2 if big else 1)
        if big and pts:
            lx = cx0 + 8 + gi * 130
            img.draw_string(lx, y + 26, '- ' + spec, c, 0.9)


def draw_data_page(img, date_label, groups, n_rows, t0, t1):
    """数据概览页：4 张汇总卡 + 大趋势图。返回 (图表区rect, ◀rect, ▶rect)。"""
    img.draw_rect(0, 0, W, H, C_BG, -1)
    img.draw_string(20, 12, t('数据概览', 'Data Overview'), C_TEXT, 1.4)
    # 日期导航（避开左侧标题）
    nav_l, nav_r = (200, 10, 46, 36), (406, 10, 46, 36)
    for r in (nav_l, nav_r):
        img.draw_rect(r[0], r[1], r[2], r[3], C_PANEL, 1)
        img.draw_rect(r[0] + 1, r[1] + 1, r[2] - 2, r[3] - 2, image.Color.from_rgb(12, 14, 18), -1)
        img.draw_rect(r[0] + 1, r[1] + 1, r[2] - 2, r[3] - 2, C_ACCENT, 1)
    img.draw_line(222, 18, 214, 28, C_TEXT, 2)
    img.draw_line(214, 28, 222, 38, C_TEXT, 2)
    img.draw_line(430, 18, 438, 28, C_TEXT, 2)
    img.draw_line(438, 28, 430, 38, C_TEXT, 2)
    img.draw_string(256, 18, date_label, C_ACCENT, 1.1)

    # 顶部 4 张汇总卡：仪表规格 / 记录总数 / 告警次数 / 最新读数
    alarms_total = sum(g['alarms'] for g in groups.values())
    latest = None
    for g in groups.values():
        if g['series']:
            v = g['series'][-1][1]
            latest = v if latest is None else max(latest, v)
    cards = [(t('仪表规格', 'Gauges'), str(len(groups))),
             (t('记录总数', 'Records'), str(n_rows)),
             (t('告警次数', 'Alarms'), str(alarms_total)),
             (t('最新读数', 'Latest'), f'{latest:.2f}' if latest is not None else '--')]
    y0, cw, chh, gap = 54, 146, 84, 8
    for i, (cap, val) in enumerate(cards):
        x = 16 + i * (cw + gap)
        img.draw_rect(x, y0, cw, chh, C_PANEL, 1)
        img.draw_rect(x + 1, y0 + 1, cw - 2, chh - 2, image.Color.from_rgb(14, 16, 22), -1)
        img.draw_rect(x + 1, y0 + 1, cw - 2, chh - 2, C_PANEL, 1)
        img.draw_string(x + 12, y0 + 10, cap, C_DIM, 0.95)
        img.draw_string(x + 12, y0 + 36, val, C_TEXT, 2.2)

    # 大趋势图（占满剩余区域）
    chart_y = y0 + chh + 12
    chart = (16, chart_y, W - 32, H - chart_y - 10)
    gs = sorted(groups.items(), key=lambda kv: -kv[1]['n'])[:5]
    draw_chart(img, *chart, dict(gs), t0, t1, '', zoom_icon=True)
    return chart, nav_l, nav_r


def draw_res_page(img, bars, infos):
    """资源监控页：bars = [(名称, 百分比或None, 详情文本)]，infos = [(名称, 值)]。"""
    img.draw_rect(0, 0, W, H, C_BG, -1)
    img.draw_string(20, 12, t('资源监控', 'Resources'), C_TEXT, 1.5)
    y = 58
    for name, pct, txt in bars:
        img.draw_string(24, y, name, C_TEXT, 1.1)
        img.draw_string(W - 170, y + 1, txt, C_DIM, 0.95)
        img.draw_rect(24, y + 26, W - 48, 18, C_PANEL, 1)
        if pct:
            c = C_OK if pct < 60 else (C_WARN if pct < 85 else C_ALARM)
            img.draw_rect(25, y + 27, int((W - 50) * pct / 100), 16, c, -1)
        y += 62
    # 信息卡片：两列网格
    img.draw_rect(16, y, W - 32, 150, C_PANEL, 1)
    img.draw_rect(17, y + 1, W - 34, 148, image.Color.from_rgb(12, 14, 18), -1)
    img.draw_rect(17, y + 1, W - 34, 148, C_PANEL, 1)
    img.draw_line(W // 2, y + 8, W // 2, y + 140, image.Color.from_rgb(40, 46, 56), 1)
    img.draw_line(17, y + 74, W - 17, y + 74, image.Color.from_rgb(40, 46, 56), 1)
    img.draw_line(W // 2, y + 82, W // 2, y + 148, image.Color.from_rgb(40, 46, 56), 1)
    cells = [(24, y + 14), (W // 2 + 16, y + 14), (24, y + 88), (W // 2 + 16, y + 88)]
    for (cx, cy_), (k, v) in zip(cells, infos):
        img.draw_string(cx, cy_, k, C_DIM, 0.95)
        img.draw_string(cx, cy_ + 26, v, C_TEXT, 1.2)


BIND_UNBIND_RECT = (16, H - 70, 190, 50)
BIND_TEST_RECT = (222, H - 70, 190, 50)
BIND_RESCAN_RECT = (428, H - 70, 190, 50)


def draw_bind_page(canvas, cam_img, status_msg, found_url, bound, webhook_url=''):
    """告警推送绑定页：未绑定=扫码模式；已绑定=信息页(解绑/换绑)。"""
    canvas.draw_rect(0, 0, W, H, C_BG, -1)
    canvas.draw_string(20, 10, t('告警推送(飞书)', 'Alarm Push (Feishu)'), C_TEXT, 1.5)
    if bound:
        canvas.draw_string(20, 60, t('已绑定', 'Bound'), C_OK, 1.3)
        u = webhook_url or ''
        if len(u) > 52:
            u = u[:52] + '...'
        canvas.draw_string(20, 110, u, C_DIM, 0.9)
        canvas.draw_string(20, 140, t('告警触发时将自动推送到该群', 'alarms will be pushed to this group'), C_DIM, 0.9)
        if status_msg:
            rcol = C_ALARM if '失败' in status_msg else C_OK
            canvas.draw_string(20, 185, status_msg, rcol, 1.1)
        for r, lab, cc in ((BIND_UNBIND_RECT, t('解绑', 'Unbind'), C_ALARM),
                           (BIND_TEST_RECT, t('测试推送', 'Test push'), C_ACCENT),
                           (BIND_RESCAN_RECT, t('重新扫码换绑', 'Rescan'), C_ACCENT)):
            canvas.draw_rect(r[0], r[1], r[2], r[3], cc, 2)
            tw = sum(22 if ord(ch) > 0x2E80 else 12 for ch in lab) * 1.15
            canvas.draw_string(r[0] + int((r[2] - tw) // 2), r[1] + 12, lab, C_TEXT, 1.15)
    else:
        # 扫码模式：摄像头画面（等比缩放居中）+ 上下信息带
        if cam_img is not None:
            sc = min(640 / cam_img.width(), 274 / cam_img.height())
            nw, nh = int(cam_img.width() * sc) // 2 * 2, int(cam_img.height() * sc) // 2 * 2
            canvas.draw_image((W - nw) // 2, 56, cam_img.resize(nw, nh))
        canvas.draw_rect(0, 0, W, 56, image.Color.from_rgb(10, 10, 12), -1)
        canvas.draw_string(20, 12, t('告警推送(飞书)', 'Alarm Push (Feishu)'), C_TEXT, 1.5)
        canvas.draw_rect(0, H - 150, W, 150, image.Color.from_rgb(10, 10, 12), -1)
        canvas.draw_string(20, H - 140, t('请将飞书机器人二维码对准摄像头', 'Point camera at the QR code'), C_ACCENT, 1.1)
        canvas.draw_string(20, H - 108, status_msg, C_TEXT, 1.0)
        if status_msg and ('失败' in status_msg or '已解绑' in status_msg or '识别成功' in status_msg):
            rcol2 = C_ALARM if '失败' in status_msg else C_OK
            canvas.draw_string(20, H - 76, status_msg, rcol2, 1.0)
        canvas.draw_string(20, H - 76, t('仅支持 open.feishu.cn 机器人链接', 'feishu bot links only'), C_DIM, 0.85)
    draw_back_btn(canvas)


