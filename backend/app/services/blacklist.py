"""黑名单领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BlacklistService(BaseModuleService):
    MODULE = "blacklist"
    ENTITY = "黑名单"
    OPERATION_TERM = "名单确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["来源标识", "封禁原因", "封禁时间", "解封策略", "负责人", "附注"]
    REQUIRED_FIELDS = ["来源标识", "封禁原因", "封禁时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"名单确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
