"""接收端点领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class EndpointService(BaseModuleService):
    MODULE = "endpoint"
    ENTITY = "接收端点"
    OPERATION_TERM = "端点确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["端点地址", "协议类型", "认证方式", "速率上限", "负责人", "附注"]
    REQUIRED_FIELDS = ["端点地址", "协议类型", "认证方式"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"端点确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
