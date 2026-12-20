# -*- coding: utf-8 -*-
"""告警外部推送：飞书群机器人 webhook（可选）+ 本地告警快照。

webhook 地址放 /root/gaugesense/config/notify.json:
{"feishu_webhook": "https://open.feishu.cn/open-apis/bot/v2/hook/xxx"}
"""
import json
import time
import urllib.request
from pathlib import Path

CONFIG = Path('/root/gaugesense/config/notify.json')
HOOK_PREFIX = 'https://open.feishu.cn/open-apis/bot/v2/hook/'


def push_status():
    """返回 (是否已绑定, webhook URL)。"""
    if CONFIG.exists():
        try:
            url = json.loads(CONFIG.read_text(encoding='utf-8')).get('feishu_webhook')
            if url:
                return True, url
        except Exception:
            pass
    return False, None


def save_webhook(url):
    """校验并保存 webhook（仅接受飞书机器人域名）。"""
    if not url or not url.startswith(HOOK_PREFIX):
        raise ValueError('仅支持飞书自定义机器人 URL')
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps({'feishu_webhook': url}, ensure_ascii=False), encoding='utf-8')


def clear_webhook():
    """解绑：删除配置。"""
    if CONFIG.exists():
        CONFIG.unlink()


def test_push():
    """绑定后发送测试消息。返回是否成功。"""
    return push_feishu('仪表哨兵', '推送绑定成功，此为测试消息')


def _webhook():
    if CONFIG.exists():
        try:
            return json.loads(CONFIG.read_text(encoding='utf-8')).get('feishu_webhook')
        except Exception:
            pass
    return None


def push_feishu(title, detail):
    """推送文本告警到飞书群。返回是否成功。"""
    hook = _webhook()
    if not hook:
        return False
    payload = json.dumps({
        'msg_type': 'text',
        'content': {'text': f'【{title}】\n{detail}\n{time.strftime("%m-%d %H:%M:%S")}'},
    }).encode('utf-8')
    try:
        req = urllib.request.Request(hook, data=payload,
                                     headers={'Content-Type': 'application/json'})
        from services.netfix import open_ca
        with open_ca(req, timeout=10) as r:
            return r.status == 200
    except Exception as e:
        print(f'[notify] 飞书推送失败: {type(e).__name__} {e}')
        return False


def alert_path(meter_id, level, reading):
    """生成告警截图路径并确保目录存在（MaixPy img.save 直接写入）。"""
    d = Path('/root/gaugesense/alerts')
    d.mkdir(parents=True, exist_ok=True)
    reading = str(reading).replace('.', 'p')
    name = time.strftime(f'%Y%m%d_%H%M%S_m{meter_id}_{level}_{reading}') + '.jpg'
    return str(d / name)


def push_alarm(level, spec_label, reading, unit, threshold, when=None):
    NL2 = chr(10)
    """告警卡片推送：标题颜色区分 高(红)/低(橙) 阈值。

    level: 1=低于阈值 2=高于阈值（与 core.alarm 一致）。
    """
    hook = _webhook()
    if not hook:
        return False
    high = (level == 2)
    title = '🔴 仪表告警 · 高于阈值' if high else '🟠 仪表告警 · 低于阈值'
    template = 'red' if high else 'orange'
    ts = when or time.strftime('%Y-%m-%d %H:%M:%S')
    card = {
        'config': {'wide_screen_mode': True},
        'header': {
            'title': {'tag': 'plain_text', 'content': title},
            'template': template,
        },
        'elements': [
            {'tag': 'div', 'fields': [
                {'is_short': True, 'text': {'tag': 'lark_md',
                 'content': '**仪表规格**' + NL2 + spec_label}},
                {'is_short': True, 'text': {'tag': 'lark_md',
                 'content': '**当前读数**' + NL2 + f'{reading:g} {unit}'}},
            ]},
            {'tag': 'div', 'text': {'tag': 'lark_md',
             'content': f'**触发阈值**　{threshold:g} {unit}'}},
            {'tag': 'hr'},
            {'tag': 'note', 'elements': [
                {'tag': 'plain_text', 'content': f'仪表哨兵 · {ts}'}]},
        ],
    }
    payload = json.dumps({'msg_type': 'interactive', 'card': card}).encode('utf-8')
    try:
        req = urllib.request.Request(hook, data=payload,
                                     headers={'Content-Type': 'application/json'})
        from services.netfix import open_ca
        with open_ca(req, timeout=10) as r:
            return r.status == 200
    except Exception as e:
        print(f'[notify] 飞书卡片推送失败: {type(e).__name__} {e}')
        return False