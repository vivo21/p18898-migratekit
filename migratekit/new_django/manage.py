#!/usr/bin/env python
"""Django 管理入口。

runserver 启动前为每个已接受连接启用 TCP_NODELAY；其余管理命令保持原行为。
"""
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ticketnew.settings")
    if "runserver" in sys.argv[1:]:
        from ticketnew.server_tuning import enable_tcp_nodelay
        enable_tcp_nodelay()
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
