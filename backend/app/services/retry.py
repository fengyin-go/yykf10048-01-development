"""重试策略领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RetryService(BaseModuleService):
    MODULE = "retry"
    ENTITY = "重试策略"
    OPERATION_TERM = "策略确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["策略名称", "最大次数", "退避间隔", "死信去向", "负责人", "附注"]
    REQUIRED_FIELDS = ["策略名称", "最大次数", "退避间隔"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"策略确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
