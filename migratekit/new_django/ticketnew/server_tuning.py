"""新服务连接策略：HTTP/1.1 keep-alive + 每个请求连接启用 TCP_NODELAY。

- 旧服务（Werkzeug）协议版本是 HTTP/1.0，每个响应后关闭连接。
- 新服务（Django runserver）协议版本是 HTTP/1.1，复用持久连接；响应头与响应体分多次写 socket。
- 未设置 TCP_NODELAY 时，Linux 的 Nagle 算法与对端延迟 ACK 叠加，会让分段写出的响应多等约 40ms。
  在已接受的连接 socket 上设置 TCP_NODELAY，保留 keep-alive，同时消除这段等待。
"""
import socket

from django.core.servers.basehttp import WSGIRequestHandler

_PATCHED_ATTR = "_ticketkit_tcp_nodelay"


def enable_tcp_nodelay():
    """幂等：给 Django runserver 的 WSGIRequestHandler.setup 追加 TCP_NODELAY。"""
    if getattr(WSGIRequestHandler, _PATCHED_ATTR, False):
        return False
    original_setup = WSGIRequestHandler.setup

    def setup(handler_self):
        original_setup(handler_self)
        try:
            handler_self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except (AttributeError, OSError):
            pass

    WSGIRequestHandler.setup = setup
    setattr(WSGIRequestHandler, _PATCHED_ATTR, True)
    return True
