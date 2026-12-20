# -*- coding: utf-8 -*-
"""飞书推送扫码绑定：notifier 助手 + 设置行动行 + 绑定页 + 主循环接线。"""
import io

# ============ 1) notifier.py: 绑定助手 ============
p = r"C:\Users\yujunyu\.zcode\workspace\ee682bf6-5626-4fb3-8cc0-df86a798af34\YuProject\services\notifier.py"
s = io.open(p, encoding='utf-8').read()
if 'def push_status' not in s:
    s = s.replace("""CONFIG = Path('/root/YuProject/config/notify.json')""",
"""CONFIG = Path('/root/YuProject/config/notify.json')
HOOK_PREFIX = 'https://open.feishu.cn/open-apis/bot/v2/hook/'


def push_status():
    \"\"\"返回 (是否已绑定, webhook URL)。\"\"\"
    if CONFIG.exists():
        try:
            url = json.loads(CONFIG.read_text(encoding='utf-8')).get('feishu_webhook')
            if url:
                return True, url
        except Exception:
            pass
    return False, None


def save_webhook(url):
    \"\"\"校验并保存 webhook（仅接受飞书机器人域名）。\"\"\"
    if not url or not url.startswith(HOOK_PREFIX):
        raise ValueError('仅支持飞书自定义机器人 URL')
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps({'feishu_webhook': url}, ensure_ascii=False), encoding='utf-8')


def clear_webhook():
    \"\"\"解绑：删除配置。\"\"\"
    if CONFIG.exists():
        CONFIG.unlink()


def test_push():
    \"\"\"绑定后发送测试消息。返回是否成功。\"\"\"
    return push_feishu('仪表哨兵', '推送绑定成功，此为测试消息')""")
    io.open(p, 'w', encoding='utf-8').write(s)
    print('notifier ok')

# ============ 2) pages.py: 设置行动行 + 绑定页 ============
p = r"C:\Users\yujunyu\.zcode\workspace\ee682bf6-5626-4fb3-8cc0-df86a798af34\YuProject\ui\pages.py"
s = io.open(p, encoding='utf-8').read()

# 2a) settings_model: ui.autostart 后插入推送绑定行动行
old = """        rows.append({'type': 'item', 'idx': i, 'key': k,
                     'name': n if st.LANG == 'zh' else st.ITEMS_EN[i][2],
                     'val': st.get(cfg, k), 'vals': vals})"""
new = old + """
        if k == 'ui.autostart':  # 系统设置组尾部：推送绑定行动行
            try:
                from services import notifier as _nf
                bound = _nf.push_status()[0]
            except Exception:
                bound = False
            rows.append({'type': 'action', 'key': 'notify.bind',
                         'name': t('推送绑定(飞书)', 'Push binding (Feishu)'),
                         'val': t('已绑定', 'Bound') if bound else t('未绑定', 'Unbound'),
                         'bound': bound})"""
if 'notify.bind' not in s.split('def draw_summary_page')[0]:
    assert old in s, 'model anchor mismatch'
    s = s.replace(old, new)

# 2b) settings_hit: action 行命中
old = """            if r['type'] == 'item':
                return {'type': 'item', 'idx': r['idx'], 'key': r['key'], 'vals': r['vals'], 'name': r['name']}"""
if "r['type'] == 'action'" not in s.split('def draw_summary_page')[0]:
    assert old in s, 'hit anchor mismatch'
    new = old.replace(
        "            if r['type'] == 'item':",
        """            if r['type'] == 'action':
                return {'type': 'action', 'key': r['key']}
            if r['type'] == 'item':""")
    s = s.replace(old, new)

# 2c) 绘制：action 行值绿色高亮
old = """                img.draw_string(min(W - 130, W - 26 - int(tw)), y + 15, full,
                                C_TEXT if r['idx'] == sel else C_DIM, 1.2)"""
if 'vcol = C_OK' not in s.split('def draw_summary_page')[0]:
    assert old in s, 'draw anchor mismatch'
    new = old.replace(
        "img.draw_string(min(W - 130, W - 26 - int(tw)), y + 15, full,\n                                C_TEXT if r['idx'] == sel else C_DIM, 1.2)",
        "vcol = C_OK if (r['type'] == 'action' and r.get('bound')) else (C_TEXT if r['idx'] == sel else C_DIM)\n                img.draw_string(min(W - 130, W - 26 - int(tw)), y + 15, full, vcol, 1.2)")
    s = s.replace(old, new)

# 2d) 绑定页绘制函数（追加到文件末尾）
if 'def draw_bind_page' not in s:
    s += '''

BIND_UNBIND_RECT = (W - 180, H - 64, 164, 44)


def draw_bind_page(canvas, cam_img, status_msg, found_url, bound):
    """推送绑定页：摄像头取流 + 二维码识别 + 解绑。"""
    canvas.draw_rect(0, 0, W, H, C_BG, -1)
    if cam_img is not None:
        canvas.draw_image(0, 56, cam_img.resize(640, 424))
    canvas.draw_rect(0, 0, W, 56, image.Color.from_rgb(10, 10, 12), -1)
    canvas.draw_string(20, 12, t('推送绑定(飞书)', 'Push Binding'), C_TEXT, 1.5)
    ok_c = C_OK if bound else C_DIM
    canvas.draw_string(200, 14, t('已绑定', 'Bound') if bound else t('未绑定', 'Unbound'), ok_c, 1.2)
    canvas.draw_string(20, H - 96, status_msg, C_TEXT, 1.05)
    canvas.draw_string(20, H - 130, t('请将飞书机器人二维码对准摄像头', 'Point camera at the QR code'), C_DIM, 1.0)
    if bound:
        canvas.draw_rect(BIND_UNBIND_RECT[0], BIND_UNBIND_RECT[1], BIND_UNBIND_RECT[2], BIND_UNBIND_RECT[3], C_ALARM, 2)
        canvas.draw_string(BIND_UNBIND_RECT[0] + 30, BIND_UNBIND_RECT[1] + 11, t('解绑', 'Unbind'), C_ALARM, 1.2)
    draw_back_btn(canvas)


'''
    io.open(p, 'w', encoding='utf-8').write(s)
    print('pages ok')

# ============ 3) main.py: 接线 ============
p = r"C:\Users\yujunyu\.zcode\workspace\ee682bf6-5626-4fb3-8cc0-df86a798af34\YuProject\app\main.py"
s = io.open(p, encoding='utf-8').read()

if "bind_msg = " not in s:
    s = s.replace("""    log_rows = []
    log_page = 0""",
"""    log_rows = []
    log_page = 0
    bind_msg = t('请将飞书机器人二维码对准摄像头', 'point camera at QR')""")

if "elif page == 'bind' and _in_rect" not in s:
    s = s.replace("""            elif page == 'summary' and _in_rect(tx, ty, pages.SCOPE_RECT):
                hit = 'scope'""",
"""            elif page == 'summary' and _in_rect(tx, ty, pages.SCOPE_RECT):
                hit = 'scope'
            elif page == 'bind' and _in_rect(tx, ty, pages.BIND_UNBIND_RECT):
                hit = 'unbind'""")

if "elif hit == 'unbind':" not in s:
    s = s.replace("""            elif hit == 'regen':""",
"""            elif hit == 'unbind':
                notifier.clear_webhook()
                bind_msg = t('已解绑', 'Unbound')
            elif hit == 'regen':""")

if "page = 'bind'" not in s:
    s = s.replace("""                            if hit['type'] == 'item':
                                set_sel = hit['idx']""",
"""                            if hit['type'] == 'action' and hit['key'] == 'notify.bind':
                                page = 'bind'
                                bind_msg = t('请将飞书机器人二维码对准摄像头', 'point camera at QR')
                                set_sel = -1
                            elif hit['type'] == 'item':
                                set_sel = hit['idx']""")

if "        if page == 'bind':" not in s:
    anchor = "        if page == 'settings':"
    bind_block = """        if page == 'bind':
            img = cam.read()
            qrs = img.find_qrcodes()
            bound, _ = notifier.push_status()
            found = None
            for q in qrs:
                u = q.payload()
                if u.startswith(notifier.HOOK_PREFIX):
                    found = u
                    break
            if found and not bound:
                notifier.save_webhook(found)
                bound = True
                threading.Thread(target=notifier.test_push, daemon=True).start()
                bind_msg = t('识别成功，已绑定并推送测试消息', 'Bound & test sent')
            elif found:
                bind_msg = t('该机器人已绑定过，如需换绑请先解绑', 'already bound; unbind first')
            canvas = image.Image(pages.W, pages.H, image.Format.FMT_RGB888)
            pages.draw_bind_page(canvas, img, bind_msg, found, bound)
            pages.draw_back_btn(canvas)
            disp.show(canvas)
            continue

""" + anchor
    assert anchor in s
    s = s.replace(anchor, bind_block, 1)

io.open(p, 'w', encoding='utf-8').write(s)
print('main ok')
