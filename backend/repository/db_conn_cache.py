"""Thread-local SQLite 连接缓存的有效性判定 (自 ``db.py`` 拆出的轻量辅助)。

为什么需要: Starlette 同步端点在线程池 worker 线程上执行, ``close_db()`` 只关闭
**调用线程**自己的连接; 被复用的 worker 线程会继续缓存旧库连接。测试用
``temp_db`` 切换 ``config.db_path`` 或库文件被替换后, 该线程必须丢弃旧连接并按
当前路径重开, 否则会读到上一个测试/租户的库。
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any


def file_id(path: Path | str) -> tuple[int, int] | None:
    """返回库文件 (st_dev, st_ino); 文件不存在时返回 None。"""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return (st.st_dev, st.st_ino)


def cached_connection(tls: Any, db_path: Path) -> sqlite3.Connection | None:
    """返回仍指向当前 ``db_path`` 且文件未替换的缓存连接; 过期则关闭并清空。"""
    conn: sqlite3.Connection | None = getattr(tls, "conn", None)
    if conn is None:
        return None
    if getattr(tls, "cache_key", None) == (db_path, file_id(db_path)):
        return conn
    try:
        conn.close()
    except sqlite3.Error:
        pass
    tls.conn = None
    tls.cache_key = None
    return None
