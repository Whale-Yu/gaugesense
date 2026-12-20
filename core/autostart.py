# -*- coding: utf-8 -*-
"""开机自启：systemd 服务管理。

开关直接增删 multi-user.target.wants 里的软链（等效 systemctl enable/disable，
但无子进程调用、毫秒级返回）；仅首次写入服务文件时才 daemon-reload。
退出 App 自动回桌面（服务脚本内置）。
"""
import os
from pathlib import Path

SERVICE_NAME = 'gauge-sense'
SERVICE_FILE = Path(f'/etc/systemd/system/{SERVICE_NAME}.service')
WANTS_LINK = Path(f'/etc/systemd/system/multi-user.target.wants/{SERVICE_NAME}.service')

SERVICE_CONTENT = """[Unit]
Description=GaugeSense meter reading app autostart
After=multi-user.target graphical.target

[Service]
Type=simple
WorkingDirectory=/root/gaugesense
# 启动前停掉桌面 launcher，App 退出后自动恢复桌面
ExecStart=/bin/sh -c 'systemctl stop launcher; /usr/local/bin/python3 /maixapp/apps/yu_meter/main.py; systemctl start launcher'
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
"""


def _run(*args):
    try:
        return subprocess_run(args)
    except Exception as e:
        print(f'[autostart] {args}: {e}')
        return False


def subprocess_run(args):
    import subprocess
    return subprocess.run(args, capture_output=True, text=True, timeout=15).returncode == 0


def apply(enabled):
    """开启: 写服务文件+建软链；关闭: 删软链。瞬时完成。返回是否成功。"""
    try:
        if enabled:
            first = not SERVICE_FILE.exists()
            SERVICE_FILE.write_text(SERVICE_CONTENT)
            WANTS_LINK.parent.mkdir(parents=True, exist_ok=True)
            if not WANTS_LINK.is_symlink() and not WANTS_LINK.exists():
                os.symlink(str(SERVICE_FILE), str(WANTS_LINK))
            if first:
                _run('systemctl', 'daemon-reload')  # 仅首次注册新单元文件时需要
            print('[autostart] 开机自启已开启')
        else:
            if WANTS_LINK.is_symlink() or WANTS_LINK.exists():
                WANTS_LINK.unlink()
            print('[autostart] 开机自启已关闭')
        return True
    except Exception as e:
        print(f'[autostart] 切换失败: {type(e).__name__} {e}')
        return False


def is_enabled():
    return WANTS_LINK.is_symlink() or WANTS_LINK.exists()
