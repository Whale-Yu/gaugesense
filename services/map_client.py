# -*- coding: utf-8 -*-
"""MAP (modelbest.cn) 云端模型客户端：MiniCPM-V 视觉问答 / MiniCPM-OCR。

凭据与签名复用板上预装的 map_demos 包（/maixapp/apps/map_vision_cam2），
断网或无凭据时抛异常，调用方需降级处理。
"""
import sys

_MAPDEMOS = '/maixapp/apps/map_vision_cam2'
if _MAPDEMOS not in sys.path:
    sys.path.insert(0, _MAPDEMOS)

MODEL_V = 'MiniCPM-V-4.7-1B'
MODEL_TEXT_DEFAULT = 'MiniCPM5-2B'  # 文本系列轻量款，实测 10s 内出 120 字摘要


def text_model():
    """当前文本模型：设置 tts.voice 同级的 text.model，异常回退默认。"""
    try:
        from core import settings as st
        return st.load()['text']['model'] or MODEL_TEXT_DEFAULT
    except Exception:
        return MODEL_TEXT_DEFAULT
MODEL_OCR = 'MiniCPM-OCR-1.0'

_cred = None


def _credentials():
    global _cred
    if _cred is None:
        from map_demos.config import credentials
        _cred = credentials()
    return _cred


def ask_image(jpeg_bytes, prompt, model=MODEL_V, timeout=60):
    """JPEG 字节 -> 文本回答。失败抛异常。（导入 maix 后默认 SSL 失效，用显式 CA opener）"""
    from map_demos import vision
    from services.netfix import open_ca
    cred = _credentials()
    return vision.describe_jpeg(cred.api_key, jpeg_bytes, prompt,
                                signer=cred.signer, model=model, opener=open_ca)


def make_text_request(prompt, model=MODEL_V):
    """主线程调用：构造+签名 chat 请求（设备签名依赖 signal）。
    返回 urllib Request，可在任意线程发送。"""
    import json as _json
    import urllib.request
    from map_demos import devsig
    from map_demos.vision import chat_url
    cred = _credentials()
    payload = {'model': model, 'messages': [{'role': 'user', 'content': prompt}], 'stream': False}
    if cred.signer is not None:
        signed = devsig.build(cred.signer, 'POST', chat_url(), payload=payload, api_key=cred.api_key)
        return urllib.request.Request(signed.url, data=signed.body, method='POST', headers=signed.headers)
    return urllib.request.Request(chat_url(), data=_json.dumps(payload).encode(),
                                  method='POST', headers={'Authorization': 'Bearer ' + cred.api_key,
                                                          'Content-Type': 'application/json'})


def send_text_request(request, timeout=60):
    """可在工作线程调用：发送已签名请求并返回文本回答（长超时，线程阻塞不影响 UI）。"""
    import json as _json
    from services.netfix import open_ca_long
    with open_ca_long(request, timeout=timeout) as r:
        data = _json.load(r)
    return data['choices'][0]['message']['content']


def ask_text(prompt, model=MODEL_V):
    """纯文本问答（同步一步式，主线程用）。"""
    return send_text_request(make_text_request(prompt, model))


def ocr_image(jpeg_bytes, timeout=60):
    """JPEG 字节 -> OCR 文本（保持排版）。"""
    return ask_image(jpeg_bytes, '请识别并输出图片中的所有文字，保持原有排版。',
                     model=MODEL_OCR)


def recognize_meter_spec(jpeg_bytes):
    """新表盘泛化：识别量程/单位/型号，返回 dict。"""
    prompt = ('这是一块工业指针式压力表的特写照片。系统只支持三种量程规格，'
              'max_scale 必须从 [25, 10, 1.6] 中选择与表盘满刻度最接近的一个。'
              '请只输出 JSON（不要其他文字），字段：'
              '{"unit": "MPa", '
              '"max_scale": 25 或 10 或 1.6, "min_scale": 起始刻度数值, '
              '"type": "仪表类型(压力表/温度表/真空表/电流表等)", '
              '"condition": "外观状态(正常/破损/起雾/模糊)"}')
    ans = ask_image(jpeg_bytes, prompt)
    # 剥掉可能的 markdown 代码块包裹
    ans = ans.strip().removeprefix('```json').removeprefix('```').removesuffix('```').strip()
    import json
    spec = json.loads(ans)
    # 单位规范化常见误读
    fix = {'psi': 'MPa', 'PGA': 'MPa', 'Pa': 'MPa', 'MPA': 'MPa', 'mpa': 'MPa', 'KPA': 'kPa'}
    u = (spec.get('unit') or '').strip()
    u = fix.get(u, u)
    if '/' in u:  # "MPa/kPa" 这类二选一取第一个
        u = u.split('/')[0]
    spec['unit'] = u or 'MPa'
    return spec
