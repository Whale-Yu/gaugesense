# -*- coding: utf-8 -*-
"""绑定页双状态重构：已绑定=信息页(解绑/换绑)，未绑定=扫码模式。"""
import io

# 1) pages.py
p = r"C:\Users\yujunyu\.zcode\workspace\ee682bf6-5626-4fb3-8cc0-df86a798af34\YuProject\ui\pages.py"
s = io.open(p, encoding='utf-8').read()

# 常量更新
s = s.replace("BIND_UNBIND_RECT = (W - 180, H - 64, 164, 44)",
              "BIND_UNBIND_RECT = (16, H - 70, 180, 50)\nBIND_TEST_RECT = (216, H - 70, 180, 50)\nBIND_RESCAN_RECT = (16, H - 130, 180, 50)")

# 整体替换 draw_bind_page
start = s.index('def draw_bind_page(')
new_fn = '''def draw_bind_page(canvas, cam_img, status_msg, found_url, bound, webhook_url=''):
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
        for r, lab, cc in ((BIND_UNBIND_RECT, t('解绑', 'Unbind'), C_ALARM),
                           (BIND_TEST_RECT, t('测试推送', 'Test push'), C_ACCENT),
                           (BIND_RESCAN_RECT, t('重新扫码换绑', 'Rescan'), C_ACCENT)):
            canvas.draw_rect(r[0], r[1], r[2], r[3], cc, 2)
            canvas.draw_string(r[0] + 24, r[1] + 12, lab, C_TEXT, 1.15)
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
        canvas.draw_string(20, H - 76, t('仅支持 open.feishu.cn 机器人链接', 'feishu bot links only'), C_DIM, 0.85)
    draw_back_btn(canvas)


'''
s = s[:start] + new_fn + s[start + len(s[start:index_of_end]):] if False else s[:start] + new_fn
# 上面这行等价于截断到文件末尾（new_fn 之后没有别的函数依赖旧内容）
io.open(p, 'w', encoding='utf-8').write(s)
print('pages ok')

# 2) main.py
p = r"C:\Users\yujunyu\.zcode\workspace\ee682bf6-5626-4fb3-8cc0-df86a798af34\YuProject\app\main.py"
s = io.open(p, encoding='utf-8').read()

# 绑定分支：已绑定时不给摄像头画面
s = s.replace("""        if page == 'bind':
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
            continue""",
"""        if page == 'bind':
            bound, url_now = notifier.push_status()
            found = None
            if not bound:  # 已绑定=信息页，不再开摄像头扫码
                img = cam.read()
                for q in img.find_qrcodes():
                    u = q.payload()
                    if u.startswith(notifier.HOOK_PREFIX):
                        found = u
                        break
                if found:
                    notifier.save_webhook(found)
                    bound = True
                    threading.Thread(target=notifier.test_push, daemon=True).start()
                    bind_msg = t('识别成功，已绑定并推送测试消息', 'Bound & test sent')
            else:
                img = None
            _, url_now_show = notifier.push_status()
            canvas = image.Image(pages.W, pages.H, image.Format.FMT_RGB888)
            pages.draw_bind_page(canvas, img, bind_msg, found, bound, url_now_show)
            pages.draw_back_btn(canvas)
            disp.show(canvas)
            continue""")

# 命中链：测试推送 + 换绑按钮
s = s.replace("""            elif page == 'bind' and _in_rect(tx, ty, pages.BIND_UNBIND_RECT):
                hit = 'unbind'""",
"""            elif page == 'bind' and _in_rect(tx, ty, pages.BIND_UNBIND_RECT):
                hit = 'unbind'
            elif page == 'bind' and _in_rect(tx, ty, pages.BIND_TEST_RECT):
                hit = 'testpush'
            elif page == 'bind' and _in_rect(tx, ty, pages.BIND_RESCAN_RECT):
                hit = 'rescan'""")
s = s.replace("""            elif hit == 'unbind':
                notifier.clear_webhook()
                bind_msg = t('已解绑', 'Unbound')""",
"""            elif hit == 'unbind':
                notifier.clear_webhook()
                bind_msg = t('已解绑，可重新扫码绑定', 'Unbound; rescan to bind')
            elif hit == 'testpush':
                ok = notifier.test_push()
                bind_msg = t('测试消息已推送' if ok else '推送失败，检查网络', 'sent' if ok else 'push failed')
            elif hit == 'rescan':
                bind_msg = t('请将新机器人二维码对准摄像头', 'point camera at new QR')""")

# 设置行动行名称
s = s.replace("t('推送绑定(飞书)', 'Push binding (Feishu)')", "t('告警推送(飞书)', 'Alarm push (Feishu)')")
# 绑定页进入时的提示
s = s.replace("bind_msg = t('请将飞书机器人二维码对准摄像头', 'point camera at QR')",
              "bind_msg = t('请将飞书机器人二维码对准摄像头', 'point camera at QR')")
io.open(p, 'w', encoding='utf-8').write(s)
print('main ok')
