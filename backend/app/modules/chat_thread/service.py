from uuid import UUID

from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from .exceptions import ChatThreadNotFoundError
from .repository import ChatThreadRepository
from .models import ChatThread
from .schemas import ChatMessageResponse, ChatHistoryResponse


class ChatThreadService:

    def __init__(self, session: AsyncSession, agent: CompiledStateGraph):
        self.session = session
        self.agent = agent
        self.repository = ChatThreadRepository(session)

    async def add(self, user_id: int , title: str):
        async with self.session.begin():
            chat_thread = ChatThread(user_id = user_id, title = title)
            await self.repository.add(chat_thread)
            return chat_thread

    async def list_by_user(self, user_id: int) -> list[ChatThread]:
        return await self.repository.list_by_user(user_id)

    async def rename(
            self,
            thread_id: UUID,
            user_id: int,
            title: str
    ) -> ChatThread:
        async with self.session.begin():
            thread = await self.repository.find_owned(thread_id, user_id)
            if thread is None:
                raise ChatThreadNotFoundError

            thread.title = title
            await self.session.flush()
            await self.session.refresh(thread)

        return thread

    async def delete(
            self,
            thread_id: UUID,
            user_id: int,
    ) -> None:
        async with self.session.begin():
            thread = await self.repository.find_owned(thread_id, user_id)
            if thread is None:
                raise ChatThreadNotFoundError

            # 2.删除Checkpointer中的会话状态
            await self.agent.checkpointer.adelete_thread(str(thread_id))

            await self.repository.delete(thread)

    async def get_messages(
            self,
            thread_id: UUID,
            user_id: int,
    ) -> ChatHistoryResponse:
        thread = await self.repository.find_owned(thread_id, user_id)
        if thread is None:
            raise ChatThreadNotFoundError

        config = {"configurable": {"thread_id": str(thread_id)}}
        state = await self.agent.aget_state(config)

        messages = []
        if state and hasattr(state, 'values') and 'messages' in state.values:
            raw_messages = state.values['messages']

            has_user_message = any(
                msg.type == 'human'
                for msg in raw_messages
            )

            if has_user_message:
                for msg in raw_messages:
                    role = 'user' if msg.type == 'human' else 'assistant'
                    if isinstance(msg.content, str):
                        content = msg.content
                    elif isinstance(msg.content, list):
                        parts = []
                        for block in msg.content:
                            if isinstance(block, dict) and block.get('type') == 'text':
                                parts.append(block.get('text', ''))
                        content = ''.join(parts) if parts else ''
                    else:
                        content = str(msg.content)
                    messages.append(ChatMessageResponse(
                        role=role,
                        content=content,
                    ))

        return ChatHistoryResponse(
            thread_id=thread_id,
            messages=messages,
        )