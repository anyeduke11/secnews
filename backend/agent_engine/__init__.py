"""agent_engine — Pi 引擎受管子进程控制面 (v0.8.10 P0-b B2)。

与 ``agent-engine/`` (TS 侧 HTTP 服务, B1 交付) 对接, 本包只做进程与协议适配:

- :mod:`config`      端口 / token / 会话落盘目录派生 (与 ``src/config.ts`` 对齐)
- :mod:`supervisor`  复用 ``process_supervisor.ProcessSupervisor`` 启停 + 意外退出重启
- :mod:`client`      控制面 HTTP 客户端 (B1 六端点 + Bearer token)

不含业务逻辑: 模型调用仍由 ``ai_hub`` 单出口承载, 引擎经
``POST /api/agent-engine/v1/chat/completions`` 出站网关回调 (D1=a)。
"""
__all__: list[str] = []
