"""定时任务领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ScheduleService(BaseModuleService):
    MODULE = "schedule"
    ENTITY = "定时任务"
    OPERATION_TERM = "任务确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["任务名称", "cron表达式", "上次执行", "下次执行", "负责人", "附注"]
    REQUIRED_FIELDS = ["任务名称", "cron表达式", "上次执行"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"任务确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
