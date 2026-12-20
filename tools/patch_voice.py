# -*- coding: utf-8 -*-
"""重新实现 VoxCPM2 音色选择（声音设计：描述写入文本开头，无需参考音频）。"""
import io

# 1) tts.py
p = r"C:\Users\yujunyu\.zcode\workspace\ee682bf6-5626-4fb3-8cc0-df86a798af34\YuProject\services\tts.py"
s = io.open(p, encoding='utf-8').read()

anchor = "def synthesize_wav(text):"
voice_block = """VOICE_DESC = {
    '默认': '',
    '温柔女声': '（年轻女性、温柔清晰的声音）',
    '沉稳男声': '（成年男性、低沉稳重的声音）',
    '清晰播报': '（字正腔圆的播音员声音）',
}


def _voice_desc():
    \"\"\"按设置取音色描述前缀（声音设计：写入目标文本开头）。\"\"\"
    try:
        from core import settings as st
        return VOICE_DESC.get(st.load()['tts']['voice'], '')
    except Exception:
        return ''


"""
assert anchor in s and 'VOICE_DESC' not in s
s = s.replace(anchor, voice_block + anchor, 1)

old_key = """    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = hashlib.md5(text.encode('utf-8')).hexdigest()[:16]"""
new_key = """    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    desc = _voice_desc()
    key = hashlib.md5((desc + text).encode('utf-8')).hexdigest()[:16]  # 音色不同缓存独立"""
assert old_key in s
s = s.replace(old_key, new_key)

old_send = "    speech.synthesize_wav(cred.api_key, text, str(tmp), signer=cred.signer, opener=open_ca)"
new_send = "    speech.synthesize_wav(cred.api_key, desc + text, str(tmp), signer=cred.signer, opener=open_ca)"
assert old_send in s
s = s.replace(old_send, new_send)
io.open(p, 'w', encoding='utf-8').write(s)
print('tts.py ok')

# 2) settings.py
p = r"C:\Users\yujunyu\.zcode\workspace\ee682bf6-5626-4fb3-8cc0-df86a798af34\YuProject\core\settings.py"
s = io.open(p, encoding='utf-8').read()
s = s.replace("    'pipeline': {'cloud_spec': True, 'show_kpts': True},",
              "    'pipeline': {'cloud_spec': True, 'show_kpts': True},\n    'tts': {'voice': '默认'},")
s = s.replace("    ('告警策略配置', 'alarm.tts_enabled', 'VoxCPM2语音播报', [True, False]),",
              "    ('告警策略配置', 'alarm.tts_enabled', 'VoxCPM2语音播报', [True, False]),\n"
              "    ('告警策略配置', 'tts.voice', 'VoxCPM2音色', ['默认', '温柔女声', '沉稳男声', '清晰播报']),")
s = s.replace("    ('Alarm Policy', 'alarm.tts_enabled', 'VoxCPM2 voice broadcast'),",
              "    ('Alarm Policy', 'alarm.tts_enabled', 'VoxCPM2 voice broadcast'),\n"
              "    ('Alarm Policy', 'tts.voice', 'VoxCPM2 voice'),")
io.open(p, 'w', encoding='utf-8').write(s)
print('settings.py ok')
