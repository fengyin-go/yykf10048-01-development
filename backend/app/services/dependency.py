"""依赖检查领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DependencyService(BaseModuleService):
    MODULE = "dependency"
    ENTITY = "依赖检查"
    OPERATION_TERM = "检查确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["检查名称", "前置任务", "超时阈值", "失败处理", "负责人", "附注"]
    REQUIRED_FIELDS = ["检查名称", "前置任务", "超时阈值"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"检查确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
