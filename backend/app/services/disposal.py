"""处置领域服务：把同一轮租约分配的延期、停机通知与回收汇聚成处置凭证。

处置事件只追加、不改写，并按「租约编号 + 轮次」归并。处置凭证是只读视图：
凭证里只允许出现同一轮分配产生的事件，跨轮事件（例如再派后的新分配）不得串入。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.store import store

# 处置时间线上允许出现的事件类型，顺序仅用于展示，不影响按办理时间排序。
EVENT_ALLOCATE = "租约分配"
EVENT_EXTEND = "延期确认"
EVENT_SHUTDOWN_NOTICE = "停机通知"
EVENT_SHUTDOWN_ACK = "停机回写"
EVENT_RECLAIM = "回收确认"
EVENT_REDISPATCH = "再派分配"

DISPOSAL_FIELDS = [
    "处置编号", "租约编号", "轮次", "办理序号", "事件类型", "办理时间", "负责人", "来源模块", "来源记录", "附注",
]


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def voucher_number(lease_no: str, round_no: int) -> str:
    """处置编号由租约编号与轮次确定性派生，重复提交据此收敛为同一份凭证。"""
    return f"DISP-{lease_no}-R{round_no}"


class DisposalService:
    MODULE = "disposal"
    ENTITY = "处置凭证"
    LIST_FIELDS = DISPOSAL_FIELDS
    REQUIRED_FIELDS = ["租约编号", "轮次", "事件类型", "办理时间"]

    # 与基类保持一致的状态元数据，便于纳入统一资源路由与概览统计。
    STATUS_ORDER = ["草稿", "待确认", "已确认"]

    def record_event(
        self,
        *,
        lease_no: str,
        round_no: int,
        event_type: str,
        owner: str = "",
        source_module: str = "",
        source_record: Any = None,
        note: str = "",
        at: str | None = None,
    ) -> dict[str, Any]:
        """追加一条同轮处置事件；相同来源的重复事件只保留一份。"""
        with store.edit(self.MODULE):
            rows = store.rows(self.MODULE)
            for existing in rows:
                if (
                    existing.get("租约编号") == lease_no
                    and existing.get("轮次") == round_no
                    and existing.get("事件类型") == event_type
                    and existing.get("来源模块") == source_module
                    and existing.get("来源记录") == source_record
                ):
                    return existing
            event = {
                "id": max((int(row.get("id", 0)) for row in rows), default=0) + 1,
                # 同轮事件按真实办理先后赋予单调序号，缺失明确办理时间时仍能正确排列。
                "办理序号": max(
                    (int(r.get("办理序号", 0)) for r in rows
                     if r.get("租约编号") == lease_no and r.get("轮次") == round_no),
                    default=0,
                ) + 1,
                "处置编号": voucher_number(lease_no, round_no),
                "租约编号": lease_no,
                "轮次": round_no,
                "事件类型": event_type,
                "办理时间": at or now_text(),
                "负责人": owner,
                "来源模块": source_module,
                "来源记录": source_record,
                "附注": note,
                "status": "已确认",
                "pending": False,
                "abnormal": False,
            }
            rows.append(event)
            return event

    @staticmethod
    def _time_key(text: str):
        """把办理时间解析成可比较的时间；无法解析时退化为字符串序，保证排序稳定。"""
        text = str(text or "")
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                continue
        return datetime.max

    def round_events(self, lease_no: str, round_no: int) -> list[dict[str, Any]]:
        """只取同一轮的事件，按办理时间排列；办理先后由同轮单调序号兜底。

        优先按解析后的办理时间排序；当调用方未提供明确业务时间（落入墙上时间）时，
        同轮单调序号能保证「先登记、后确认、再停机」的真实办理顺序不被打乱。
        """
        rows = [
            row for row in store.rows(self.MODULE)
            if row.get("租约编号") == lease_no and row.get("轮次") == round_no
        ]
        return sorted(
            rows,
            key=lambda row: (
                int(row.get("办理序号", 0)) or int(row.get("id", 0)),
            ),
        )

    def current_round(self, lease_no: str) -> int:
        """租约当前轮次：同一编号的最大轮次，从未出现过则视为第 1 轮。"""
        rounds = [
            int(row.get("轮次", 1))
            for row in store.rows("lease")
            if row.get("租约编号") == lease_no
        ]
        return max(rounds, default=1)

    def find_timeout_row(self, lease_no: str, round_no: int) -> dict[str, Any] | None:
        for row in store.rows("timeout"):
            if row.get("租约编号") == lease_no and int(row.get("轮次", 1)) == round_no:
                return row
        return None

    def find_voucher_row(self, number: str) -> dict[str, Any] | None:
        return next(
            (row for row in store.rows("timeout") if row.get("处置编号") == number),
            None,
        )

    def build_voucher(self, timeout_row: dict[str, Any]) -> dict[str, Any]:
        lease_no = str(timeout_row.get("租约编号", ""))
        round_no = int(timeout_row.get("轮次", 1))
        executor_confirmed = bool(timeout_row.get("执行器确认", False))
        reclaim_confirmed = timeout_row.get("status") == "已确认"
        redispatch_used = bool(timeout_row.get("再派占用", False))
        can_redispatch = executor_confirmed and reclaim_confirmed and not redispatch_used
        available_actions = self._available_actions(
            timeout_row, executor_confirmed, reclaim_confirmed
        )
        return {
            "处置编号": timeout_row.get("处置编号", voucher_number(lease_no, round_no)),
            "租约编号": lease_no,
            "轮次": round_no,
            "凭证状态": timeout_row.get("status", "草稿"),
            "停机结果": timeout_row.get("停机结果", "待回执"),
            "执行器确认": executor_confirmed,
            "再派占用": redispatch_used,
            "可再派": can_redispatch,
            "可办理动作": available_actions,
            "回收记录id": timeout_row.get("id"),
            "事件": self.round_events(lease_no, round_no),
        }

    @staticmethod
    def _available_actions(timeout_row, executor_confirmed: bool, reclaim_confirmed: bool) -> list[str]:
        actions: list[str] = []
        if not executor_confirmed:
            # 执行器可能已释放槽位也可能尚未收到通知，回执未到前只能等待停机回写。
            actions.append("停机回写")
        if executor_confirmed and not reclaim_confirmed:
            actions.append("回收确认")
        if executor_confirmed and reclaim_confirmed and not timeout_row.get("再派占用", False):
            actions.append("再派分配")
        return actions

    def voucher_by_number(self, number: str) -> dict[str, Any] | None:
        row = self.find_voucher_row(number)
        return self.build_voucher(row) if row else None

    def disposal_view(self, lease_no: str | None = None) -> list[dict[str, Any]]:
        """按办理时间排列的处置视图：每个租约每一轮一张凭证，事件严格限定同轮。"""
        timeout_rows = [
            row for row in store.rows("timeout")
            if lease_no is None or row.get("租约编号") == lease_no
        ]
        vouchers = [self.build_voucher(row) for row in timeout_rows]
        vouchers.sort(
            key=lambda item: (
                str(item["租约编号"]),
                int(item["轮次"]),
                self._time_key(item["事件"][0]["办理时间"]) if item["事件"] else datetime.max,
            )
        )
        return vouchers

    def list_entries(
        self,
        *,
        filters: dict[str, str] | None = None,
        keyword: str | None = None,
        status: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        """处置事件的通用分页读取，供统一资源路由复用；视图聚合走 disposal_view。"""
        rows = list(store.rows(self.MODULE))
        for field, expected in (filters or {}).items():
            if field in self.LIST_FIELDS:
                rows = [
                    row for row in rows
                    if expected.casefold() in str(row.get(field, "")).casefold()
                ]
        if keyword:
            rows = [
                row for row in rows
                if keyword.casefold() in str(row.get("租约编号", "")).casefold()
            ]
        if status:
            rows = [row for row in rows if row.get("status") == status]
        total = len(rows)
        start = (page - 1) * size
        return rows[start:start + size], total

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        return store.find(self.MODULE, entry_id)

    def redispatch(self, number: str, values: dict[str, Any] | None = None) -> tuple[dict[str, Any] | None, str]:
        """凭已确认的处置凭证再派一次资源；同一凭证只允许一次新分配。"""
        from app.services import SERVICES

        values = values or {}
        timeout_row = self.find_voucher_row(number)
        if timeout_row is None:
            return None, f"处置凭证 {number} 不存在，无法再派"
        if not timeout_row.get("执行器确认", False):
            return None, "执行器尚未确认停机，租约不能视为释放，暂不能再派资源"
        if timeout_row.get("status") != "已确认":
            return None, "处置凭证尚未完成回收确认，暂不能再派资源"
        if timeout_row.get("再派占用", False):
            return None, "该处置凭证已用于一次新分配，不能重复再派"

        lease_no = str(timeout_row["租约编号"])
        next_round = int(timeout_row.get("轮次", 1)) + 1
        with store.edit("timeout"):
            # 在同一事务里先占住再派名额，避免同编号并发提交放出两份分配。
            row = self.find_voucher_row(number)
            if row is None or row.get("再派占用", False):
                return None, "该处置凭证已用于一次新分配，不能重复再派"
            row["再派占用"] = True

        lease_service = SERVICES["lease"]
        prior = next(
            (r for r in store.rows("lease") if r.get("租约编号") == lease_no),
            {},
        )
        payload = {
            "租约编号": lease_no,
            "任务类型": values.get("任务类型") or prior.get("任务类型", ""),
            "分配时间": values.get("分配时间") or now_text(),
            "过期时间": values.get("过期时间") or prior.get("过期时间", ""),
            "负责人": values.get("负责人") or prior.get("负责人", ""),
            "附注": values.get("附注", ""),
            "轮次": next_round,
        }
        entry, missing = lease_service.create_entry(payload, at=values.get("办理时间"))
        if entry is None:
            # 分配未落地，回滚占用标记，保持凭证仍可再派。
            with store.edit("timeout"):
                row = self.find_voucher_row(number)
                if row is not None:
                    row["再派占用"] = False
            return None, f"再派登记缺少必填字段：{'、'.join(missing)}"
        self.record_event(
            lease_no=lease_no,
            round_no=next_round,
            event_type=EVENT_REDISPATCH,
            owner=payload["负责人"],
            source_module="lease",
            source_record=entry.get("id"),
            note=f"依据凭证 {number} 再派",
            at=values.get("办理时间"),
        )
        return entry, f"凭证 {number} 已允许一次新分配，租约 {lease_no} 进入第 {next_round} 轮"

    def domain_snapshot(self) -> dict[str, Any]:
        rows = store.rows(self.MODULE)
        return {
            "module": self.MODULE,
            "entity": self.ENTITY,
            "artifact": "处置凭证事件记录",
            "count": len(rows),
            "by_status": {status: sum(1 for r in rows if r.get("status") == status)
                          for status in self.STATUS_ORDER},
            "abnormal": sum(1 for r in rows if r.get("abnormal")),
        }
