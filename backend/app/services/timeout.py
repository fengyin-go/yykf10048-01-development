"""超时回收领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TimeoutService(BaseModuleService):
    MODULE = "timeout"
    ENTITY = "超时回收"
    OPERATION_TERM = "回收确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["租约编号", "超时时长", "回收时间", "回收原因", "负责人", "附注"]
    REQUIRED_FIELDS = ["租约编号", "超时时长", "回收时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"回收确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
