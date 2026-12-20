# -*- coding: utf-8 -*-
"""launcher 入口：仪表读数 App。代码主体在 /root/gaugesense。"""
import sys

sys.path.insert(0, '/root/gaugesense')

from app.main import main

if __name__ == '__main__':
    main()
