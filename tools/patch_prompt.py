# -*- coding: utf-8 -*-
"""修复 app/main.py 里 prompt 构建的 chr() 转义残留。"""
import io
import sys

PATH = r"C:\Users\yujunyu\.zcode\workspace\ee682bf6-5626-4fb3-8cc0-df86a798af34\YuProject\app\main.py"
s = io.open(PATH, encoding='utf-8').read()

old = """        stat_lines = []
        for spec, a in agg.items():
            avg = a['sm'] / a['n']
            stat_lines.append(f'{spec}: 记录{a[chr(110)]}条, 平均{avg:.2f}, 最高{a[chr(109)+chr(120)]:.2f}, '
                              f'最低{a[chr(109)+chr(110)]:.2f}, 告警{a[chr(97)+chr(108)]}次')"""
new = """        stat_lines = []
        for spec, a in agg.items():
            avg = a['sm'] / a['n']
            stat_lines.append(f"{spec}: 记录{a['n']}条, 平均{avg:.2f}, 最高{a['mx']:.2f}, "
                              f"最低{a['mn']:.2f}, 告警{a['al']}次")"""
assert old in s, 'stat_lines block mismatch'
s = s.replace(old, new)

io.open(PATH, 'w', encoding='utf-8').write(s)
print('patched clean')
