"""Điểm khởi chạy sản phẩm cho Hệ thống TAG trên Windows/Linux bằng Waitress (1 cổng duy nhất)."""

import os
import sys
from pathlib import Path

from waitress import serve

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from config.wsgi import application  # noqa: E402


def main():
    host = os.environ.get("TAG_HOST", "127.0.0.1")
    port = int(os.environ.get("TAG_PORT", "4100"))
    threads = int(os.environ.get("TAG_THREADS", "8"))
    print(f"[TAG] Đang chạy Hệ thống Công việc và Báo cáo TAG tại http://{host}:{port} (threads={threads})")
    serve(application, host=host, port=port, threads=threads)


if __name__ == "__main__":
    main()
