"""队列管理领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class QueueService(BaseModuleService):
    MODULE = "queue"
    ENTITY = "队列"
    OPERATION_TERM = "队列确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["队列名称", "最大长度", "当前积压", "消费速率", "负责人", "附注"]
    REQUIRED_FIELDS = ["队列名称", "最大长度", "当前积压"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"队列确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
