# -*- coding: utf-8 -*-
"""板上 tts.py 结构检查。"""
import ast

src = open('/root/YuProject/services/tts.py', encoding='utf-8').read()
tree = ast.parse(src)
funcs = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
assigns = [t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets
           if isinstance(t, ast.Name)]
print('顶层函数:', funcs)
print('顶层赋值:', assigns)
print('含 VOICE_DESC:', 'VOICE_DESC' in src)
print('含 _voice_desc:', '_voice_desc' in src)
