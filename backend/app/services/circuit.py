"""熔断规则领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class CircuitService(BaseModuleService):
    MODULE = "circuit"
    ENTITY = "熔断规则"
    OPERATION_TERM = "熔断确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["规则名称", "失败阈值", "半开探测", "恢复窗口", "负责人", "附注"]
    REQUIRED_FIELDS = ["规则名称", "失败阈值", "半开探测"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"熔断确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
