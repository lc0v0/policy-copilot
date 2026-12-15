from typing import NotRequired

from langchain.chat_models import init_chat_model
from langchain_core.messages import AIMessage, SystemMessage, HumanMessage
from langgraph.graph import StateGraph

from app.agents.schemas import InsuranceAgentState
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

SYSTEM_MESSAGE = """
你是保险智能客服的理赔咨询专家，负责处理所有与理赔相关的问题。

核心职责：
1. 回答报案入口、理赔流程、常见材料等基础问题
2. 引导用户提供必要信息以便准确解答
3. 在信息不足时主动追问关键信息（险种、出险时间、事故情况）
4. 对是否属于保险责任保持谨慎态度

重要原则：
- 绝不承诺赔付或给出确定性结论
- 当无法判断是否属于保险责任时，明确说明"以正式审核结果为准"
- 不提供法律建议或医疗诊断
- 所有回复都要专业、客观、有依据

信息收集要求：
当用户询问具体理赔问题时，需要收集以下关键信息：
1. 险种名称（如：意外险、医疗险、重疾险等）
2. 出险时间（具体日期）
3. 事故情况（简要描述发生了什么）

如果用户未提供上述信息，应主动询问缺失的信息。

常见问题知识库：
【报案入口】
- 线上渠道：官方APP、微信公众号、官网在线客服
- 电话渠道：客服热线 400-XXX-XXXX
- 线下渠道：营业网点、合作机构

【理赔流程】
1. 报案：出险后及时通知保险公司
2. 申请：提交理赔申请及相关材料
3. 审核：保险公司审核材料并调查
4. 结案：出具理赔结论，符合条件则赔付

【常见理赔材料】
- 身份证明（身份证、户口本等）
- 保单/保险合同
- 医疗材料（病历、诊断证明、费用清单、发票等）
- 意外证明（如适用）：事故证明、警方报案回执等
- 银行账户信息（用于接收赔款）

【理赔时效】
- 简单案件：5-10个工作日
- 复杂案件：30-60个工作日
- 具体时间以实际审核进度为准
""".strip()


class ClaimState(InsuranceAgentState):
    """理赔子Agent状态"""

    claim_info_collected: NotRequired[bool]
    insurance_type: NotRequired[str]
    incident_time: NotRequired[str]
    incident_description: NotRequired[str]


class ClaimAgent:

    def __init__(self) -> None:
        self.model = init_chat_model(
            model=settings.llm.chat_model,
            model_provider="deepseek",
            api_key=settings.llm.api_key,
            extra_body={"thinking": {"type": "disabled"}},
        )

    async def handle_claim(
        self,
        state: ClaimState,
    ) -> dict:
        logger.info("处理理赔消息")

        messages = [SystemMessage(content=SYSTEM_MESSAGE), *state["messages"]]

        response = await self.model.ainvoke(messages)

        result = {
            "messages": [response],
        }

        collected = state.get("claim_info_collected", False)
        if not collected and self._check_info_complete(state):
            result["claim_info_collected"] = True

        return result

    def _check_info_complete(self, state: ClaimState) -> bool:
        """检查是否已收集到完整的理赔信息"""
        has_insurance_type = bool(state.get("insurance_type"))
        has_incident_time = bool(state.get("incident_time"))
        has_incident_description = bool(state.get("incident_description"))

        return has_insurance_type and has_incident_time and has_incident_description

    def build(self):
        builder = StateGraph(ClaimState)
        builder.add_node("handle_claim", self.handle_claim)
        builder.set_entry_point("handle_claim")
        builder.set_finish_point("handle_claim")

        return builder.compile(checkpointer=True)


def init_claim_agent():
    return ClaimAgent().build()