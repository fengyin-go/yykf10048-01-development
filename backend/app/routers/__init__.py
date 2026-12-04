"""业务路由汇总：处置视图等固定路径在前，通用资源路由兜底。"""
from __future__ import annotations

from app.routers import disposal, resource

# disposal 含 /api/disposal/... 固定路径，必须排在 /api/{module} 动态路由之前。
ROUTERS = [disposal, resource]
