"""检查点领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class CheckpointService(BaseModuleService):
    MODULE = "checkpoint"
    ENTITY = "检查点"
    OPERATION_TERM = "恢复确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["检查点名称", "快照时间", "恢复位置", "恢复状态", "负责人", "附注"]
    REQUIRED_FIELDS = ["检查点名称", "快照时间", "恢复位置"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"恢复确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
