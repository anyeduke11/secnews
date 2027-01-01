"""Thread-local SQLite 连接缓存的有效性判定 (自 ``db.py`` 拆出的轻量辅助)。

为什么需要: Starlette 同步端点在线程池 worker 线程上执行, ``close_db()`` 只关闭
**调用线程**自己的连接; 被复用的 worker 线程会继续缓存旧库连接。测试用
``temp_db`` 切换 ``config.db_path`` 或库文件被替换后, 该线程必须丢弃旧连接并按
当前路径重开, 否则会读到上一个测试/租户的库。

缓存键不变量 = (主库路径, 主库 inode, warm 路径, warm inode, cold 路径, cold inode):
连接打开时会把存在的 warm/cold 库 ATTACH 进来, 附着目标变化同样使连接失效,
否则复用线程会继续读写旧的附着库 (或缺少后来才出现的附着库)。

注意: 缓存里落的是「连接打开**之后**」重算的键 — 首连前主库文件可能尚不存在
(``file_id`` 为 None), 建库后 inode 才稳定; 若把打开前的键写回缓存, 下一次调用
会因 inode 从 None 变为真实值而误判失效并关闭刚建好的连接。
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


def connection_cache_key(
    db_path: Path,
    warm_path: Path | None = None,
    cold_path: Path | None = None,
) -> tuple[object, ...]:
    """构造连接缓存键: 主库与附着库的路径 + (st_dev, st_ino) 任一变化即失效。"""
    return (
        db_path,
        file_id(db_path),
        warm_path,
        file_id(warm_path) if warm_path is not None else None,
        cold_path,
        file_id(cold_path) if cold_path is not None else None,
    )


def cached_connection(tls: Any, cache_key: tuple[object, ...]) -> sqlite3.Connection | None:
    """返回缓存键仍匹配的线程本地连接; 过期则关闭并清空。"""
    conn: sqlite3.Connection | None = getattr(tls, "conn", None)
    if conn is None:
        return None
    if getattr(tls, "cache_key", None) == cache_key:
        return conn
    try:
        conn.close()
    except sqlite3.Error:
        pass
    tls.conn = None
    tls.cache_key = None
    return None
