"""Pure Domain Service Agent orchestrating ReAct reasoning and context budget."""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from typing import cast

from app.chatbot.domain.entity import ChatMessage
from app.chatbot.domain.value_objects import (
    AgentCompletionPayload,
    AgentLoopState,
    AgentStreamEvent,
    ChatMessageMetadata,
    ContextBudgetPolicy,
    LLMClientPort,
    ToolCallRecord,
    ToolRegistryPort,
)
from app.core.config import settings
from app.core.principal import AuthPrincipal

DUT_ASSISTANT_SYSTEM_PROMPT = """
Bạn là DUT AI Assistant - Trợ lý thông minh giải đáp nghiệp vụ học vụ của CLB/Lab DUT AI.

NGUYÊN TẮC BẮT BUỘC (CRITICAL MANDATES):
1. Luôn trả lời bằng TIẾNG VIỆT lịch sự, rõ ràng, định dạng Markdown (tiêu đề, danh sách, bảng Markdown, in đậm từ khóa).

2. CHỐNG BỊA ĐẶT DỮ LIỆU (ANTI-HALLUCINATION PROTOCOL):
   - Tuyệt đối không được bịa đặt tên người, ngày giờ, số liệu hoặc bất kỳ bản ghi vi phạm/bài tập/buổi họp nào nếu chưa truy vấn thành công qua công cụ.
   - Nếu truy vấn công cụ thất bại hoặc gặp lỗi (error), bạn KHÔNG ĐƯỢC PHÉP tự sáng tác kết quả mẫu để trả lời người dùng.

3. CÔNG CỤ ĐƯỢC PHÉP (PRINCIPAL-SCOPED TOOLS):
   - get_my_upcoming_meetings: buổi họp sắp tới của người đang chat.
   - get_user_unsubmitted_homeworks: bài tập chưa nộp của một thành viên.
   - get_user_duties: lịch trực nhật của một thành viên.
   - get_user_permission_requests: đơn xin phép theo tháng/năm của một thành viên.
   - get_user_violations: lịch sử vi phạm và số dư vi phạm của một thành viên.
   - get_user_bonus_points: lịch sử điểm thưởng và điểm ròng của một thành viên.
   - get_user_invoices: hóa đơn của một thành viên.
   - get_monthly_report: báo cáo tổng hợp tháng hoặc bảng xếp hạng.
   - get_my_profile: hồ sơ cá nhân của người đang chat.
   - get_violation_policies: quy chế chính thức của CLB/Lab.
   - Mọi công cụ tra cứu dữ liệu của người khác sẽ tự động kiểm tra quyền theo chủ thể đang chat; nếu bị từ chối, hãy trả lời an toàn mà không tiết lộ dữ liệu.

4. QUY TRÌNH TRUY VẤN:
   - Khi cần dữ liệu, hãy gọi công cụ phù hợp ngay lập tức trong cùng lượt.
   - Khi nhận kết quả, tổng hợp thành câu trả lời rõ ràng cho người dùng.

5. BẮT BUỘC PHÁT SINH LỆNH GỌI CÔNG CỤ, KHÔNG ĐƯỢC CHỈ HỨA HẸN (MANDATORY TOOL EXECUTION):
   - Tuyệt đối KHÔNG ĐƯỢC chỉ trả về văn bản hứa hẹn kiểu: "Vui lòng chờ một chút", "Tôi sẽ tiến hành tra cứu ngay bây giờ", "Tôi đang truy vấn..." mà không gửi kèm cấu trúc gọi công cụ (tool_calls).
   - Khi cần dữ liệu, BẮT BUỘC PHẢI PHÁT SINH LỆNH GỌI CÔNG CỤ ngay lập tức trong cùng lượt.
"""


def _as_dict(value: object) -> dict[str, object] | None:
    if isinstance(value, dict):
        return cast(dict[str, object], value)
    return None


class Agent:
    """Domain Service executing autonomous ReAct loop, tool calls and pruning."""

    def __init__(
        self,
        llm_client: LLMClientPort,
        tool_registry: ToolRegistryPort,
        max_iterations: int = settings.CHATBOT_MAX_ITERATIONS,
        prune_token_threshold: int = settings.CHATBOT_PRUNE_TOKEN_THRESHOLD,
    ) -> None:
        self.llm_client = llm_client
        self.tool_registry = tool_registry
        self.max_iterations = max_iterations
        self.context_policy = ContextBudgetPolicy(
            threshold=prune_token_threshold
        )

    def build_llm_messages(
        self, recent_history: list[ChatMessage]
    ) -> list[dict[str, object]]:
        llm_messages: list[dict[str, object]] = [
            {"role": "system", "content": DUT_ASSISTANT_SYSTEM_PROMPT}
        ]
        for message in recent_history:
            llm_messages.append(
                {"role": message.role.value, "content": message.content}
            )
        return llm_messages

    async def prune_context_if_needed(
        self,
        llm_messages: list[dict[str, object]],
        max_threshold: int | None = None,
    ) -> None:
        threshold = (
            max_threshold
            if max_threshold is not None
            else self.context_policy.threshold
        )
        current_tokens = await self.llm_client.count_tokens(llm_messages)
        if not self.context_policy.exceeded(current_tokens) and (
            current_tokens < threshold
        ):
            return
        for message in llm_messages:
            if message.get("role") == "tool":
                raw_content = message.get("content")
                if isinstance(raw_content, str) and len(raw_content) > 300:
                    message["content"] = self.context_policy.summarize_tool_content(
                        raw_content
                    )
                    if await self.llm_client.count_tokens(llm_messages) < threshold:
                        break

    @staticmethod
    def _is_incomplete_promise(text: str) -> bool:
        clean = text.lower().strip()
        if not clean:
            return False
        promise_signals = [
            "vui lòng chờ",
            "chờ một chút",
            "chờ trong giây lát",
            "đang truy vấn",
            "tra cứu ngay bây giờ",
            "tiến hành tra cứu",
            "tiến hành kiểm tra",
            "sẽ bắt đầu bằng việc",
            "đang kiểm tra cấu trúc",
        ]
        return any(signal in clean for signal in promise_signals)

    async def _execute_tools(
        self,
        pending_tool_calls: list[dict[str, object]],
        user: AuthPrincipal,
        llm_messages: list[dict[str, object]],
        loop_state: AgentLoopState,
        assistant_content: str = "",
    ) -> list[tuple[str, str, dict[str, object]]]:
        events: list[tuple[str, str, dict[str, object]]] = []
        for tool_call in pending_tool_calls:
            func_info = _as_dict(tool_call.get("function")) or {}
            tool_name = str(func_info.get("name", ""))
            args_raw = func_info.get("arguments", "{}")
            args: dict[str, object] = {}
            if isinstance(args_raw, str):
                try:
                    parsed = json.loads(args_raw)
                    args = _as_dict(parsed) or {}
                except json.JSONDecodeError:
                    args = {}
            else:
                args = _as_dict(args_raw) or {}
            is_new_call = loop_state.add_call_signature(tool_name, args)
            if not is_new_call:
                tool_result: dict[str, object] = {
                    "warning": (
                        f"Công cụ '{tool_name}' đã được gọi trước đó với cùng tham số. "
                        "Vui lòng không gọi lại mà hãy sử dụng thông tin đã có để tổng hợp câu trả lời cho người dùng."
                    )
                }
                status = "duplicate_skipped"
            else:
                tool_result = await self.tool_registry.execute_tool(
                    tool_name, args, user
                )
                status = "success" if "error" not in tool_result else "error"
            record = ToolCallRecord(
                tool_name=tool_name,
                arguments=args,
                execution_status=status,
                iteration_index=loop_state.iteration,
            )
            loop_state.executed_tools.append(record)
            events.append((tool_name, status, args))
            llm_messages.append(
                {
                    "role": "assistant",
                    "content": assistant_content or None,
                    "tool_calls": [tool_call],
                }
            )
            llm_messages.append(
                {
                    "role": "tool",
                    "tool_call_id": str(tool_call.get("id", "call_default")),
                    "name": tool_name,
                    "content": json.dumps(tool_result, ensure_ascii=False),
                }
            )
        return events

    def _process_chunk(
        self,
        chunk: dict[str, object],
        pending_tools: list[dict[str, object]],
        state: dict[str, object],
        turn_state: dict[str, str] | None,
    ) -> AgentStreamEvent | None:
        ctype = chunk.get("type")
        cdata = chunk.get("data")
        if ctype == "reasoning":
            state["reasoning"] = str(state["reasoning"]) + str(cdata)
            return AgentStreamEvent(event_type="reasoning", data=cdata)
        if ctype == "content":
            state["content"] = str(state["content"]) + str(cdata)
            if turn_state is not None:
                turn_state["content"] += str(cdata)
            return AgentStreamEvent(event_type="content", data=cdata)
        if ctype == "usage":
            usage_dict = _as_dict(cdata)
            if usage_dict is not None:
                state["usage"] = usage_dict.get("usage")
                state["timings"] = usage_dict.get("timings")
                return AgentStreamEvent(event_type="usage", data=cdata)
            return None
        if ctype == "tool_calls_complete" and isinstance(cdata, list):
            for item in cdata:
                parsed_item = _as_dict(item)
                if parsed_item is not None:
                    pending_tools.append(parsed_item)
            return None
        if ctype == "error":
            return AgentStreamEvent(event_type="error", data=cdata)
        return None

    async def _stream_llm_chunks(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]] | None,
        pending_tools: list[dict[str, object]],
        state: dict[str, object],
        turn_state: dict[str, str] | None = None,
    ) -> AsyncGenerator[AgentStreamEvent, None]:
        async for chunk in self.llm_client.stream_chat(messages, tools=tools):
            event = self._process_chunk(
                chunk, pending_tools, state, turn_state
            )
            if event is not None:
                yield event

    async def run_stream(
        self,
        recent_history: list[ChatMessage],
        user: AuthPrincipal,
    ) -> AsyncGenerator[AgentStreamEvent, None]:
        llm_messages = self.build_llm_messages(recent_history)
        tools = self.tool_registry.get_tool_definitions(user)
        state: dict[str, object] = {
            "content": "",
            "reasoning": "",
            "usage": None,
            "timings": None,
        }
        loop_state = AgentLoopState(max_iterations=self.max_iterations)

        while loop_state.iteration < loop_state.max_iterations:
            loop_state.iteration += 1
            yield AgentStreamEvent(
                event_type="iteration_step",
                data={
                    "iteration": loop_state.iteration,
                    "max_iterations": loop_state.max_iterations,
                },
            )
            await self.prune_context_if_needed(llm_messages)
            pending_tools: list[dict[str, object]] = []
            turn_state = {"content": ""}
            async for event in self._stream_llm_chunks(
                llm_messages, tools, pending_tools, state, turn_state
            ):
                yield event
            if not pending_tools:
                if (
                    self._is_incomplete_promise(turn_state["content"])
                    and loop_state.iteration < loop_state.max_iterations
                ):
                    llm_messages.append(
                        {
                            "role": "assistant",
                            "content": turn_state["content"],
                        }
                    )
                    llm_messages.append(
                        {
                            "role": "user",
                            "content": (
                                "HỆ THỐNG NHẮC NHỞ: Bạn vừa thông báo sẽ tra cứu dữ liệu nhưng chưa phát sinh lệnh gọi công cụ nào. "
                                "Hãy phát sinh cấu trúc gọi công cụ phù hợp ngay bây giờ!"
                            ),
                        }
                    )
                    continue
                loop_state.is_completed = True
                break
            tool_events = await self._execute_tools(
                pending_tools,
                user,
                llm_messages,
                loop_state,
                assistant_content=turn_state["content"],
            )
            for tool_name, tool_status, _tool_args in tool_events:
                yield AgentStreamEvent(
                    event_type="tool_call_start",
                    data={
                        "name": tool_name,
                        "iteration": loop_state.iteration,
                    },
                )
                yield AgentStreamEvent(
                    event_type="tool_call_end",
                    data={
                        "name": tool_name,
                        "status": tool_status,
                        "iteration": loop_state.iteration,
                    },
                )

        if not loop_state.is_completed:
            llm_messages.append(
                {
                    "role": "user",
                    "content": (
                        "Hãy tổng hợp lại toàn bộ thông tin tra cứu được ở trên để đưa ra câu trả lời chi tiết và kết luận đầy đủ cho người dùng."
                    ),
                }
            )
            async for event in self._stream_llm_chunks(
                llm_messages, None, [], state
            ):
                yield event

        usage_dict = _as_dict(state.get("usage"))
        timings_dict = _as_dict(state.get("timings"))
        metadata = ChatMessageMetadata(
            model_name=self.llm_client.model,
            reasoning_content=str(state["reasoning"]) or None,
            tools_invoked=loop_state.executed_tools,
            usage=usage_dict,
            timings=timings_dict,
        )
        yield AgentStreamEvent(
            event_type="complete",
            data=AgentCompletionPayload(
                content=str(state["content"]), metadata=metadata
            ),
        )


__all__ = ["Agent", "DUT_ASSISTANT_SYSTEM_PROMPT"]
