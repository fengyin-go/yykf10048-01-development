"""配额配置领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class QuotaService(BaseModuleService):
    MODULE = "quota"
    ENTITY = "配额"
    OPERATION_TERM = "配额确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["配额名称", "周期类型", "最大调用", "剩余额度", "负责人", "附注"]
    REQUIRED_FIELDS = ["配额名称", "周期类型", "最大调用"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"配额确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
