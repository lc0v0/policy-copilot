from dataclasses import dataclass
from typing import Literal

from langgraph.graph import MessagesState
from pydantic import BaseModel, Field

# 类型别名。路由意图常量，使用这个类型的只能有下面的5个值。咱们目前只有这5个分支
Intent = Literal[
    "chitchat",
    "recommendation_plan",
    "claim",
    "human_handoff",
    "fallback",
]

# 结构化模型输出，限定意图识别结果格式
class RouteResult(BaseModel):
    """意图识别结果"""

    intent: Intent = Field(description="本轮消息应该进入的工作流")
    reason: str = Field(description="判断该意图的理由")


@dataclass
class InsuranceAgentContext:
    """保险顾问Agent上下文"""
    user_id: int


class InsuranceAgentState(MessagesState):
    """保险顾问主Graph状态"""

    previous_workflow: Intent
    active_workflow: Intent
