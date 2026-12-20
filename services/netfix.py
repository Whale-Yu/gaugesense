# -*- coding: utf-8 -*-
"""SSL 修复：import maix 后默认信任库加载失效，显式指定 CA 文件的 opener。

与 map_demos.map_http.open_no_redirect 行为一致（不跟随重定向），
仅把 SSL 上下文改为显式 cafile。
"""
import ssl
import urllib.request

_CA_FILE = '/etc/ssl/certs/ca-certificates.crt'
_CTX = ssl.create_default_context(cafile=_CA_FILE)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # 3xx 作为 HTTPError 返回，避免 Authorization 被转发


_OPENER = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_CTX), _NoRedirect)


TIMEOUT_CAP = 6  # 秒：云端调用卡主线程的上限，网络抖动时最多冻屏 ~12s(含重试)


def open_ca(request, timeout=15):
    """主线程路径：超时收紧防卡死。"""
    return _OPENER.open(request, timeout=min(timeout, TIMEOUT_CAP))


_LONG_OPENER = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_CTX), _NoRedirect)


def open_ca_long(request, timeout=60):
    """工作线程路径：无 6s 帽（线程阻塞不影响 UI）。"""
    return _LONG_OPENER.open(request, timeout=timeout)
