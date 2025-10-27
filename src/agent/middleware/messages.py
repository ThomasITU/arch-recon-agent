"""src.agent.middleware.messages - middleware for message handling in the software agent."""
from langgraph.runtime import Runtime
from langchain.agents.middleware import after_agent
from langchain_core.messages import RemoveMessage, AIMessage

from src.agent.software_agent_state import SoftwareAgentState

@after_agent
async def clear_message(state: SoftwareAgentState, _: Runtime):
    """
    Clean old messages while preserving AI/Tool call pairs.

    Keeps the last complete conversation turn (AI message + any tool responses).
    """
    messages = state["messages"]

    # Need at least 3 messages to have something to remove
    if len(messages) < 3:
        return None

    # Find the last AI message with tool_calls
    last_ai_with_tools_idx = None
    for i in range(len(messages) - 1, -1, -1):
        if isinstance(messages[i], AIMessage) and messages[i].tool_calls:
            last_ai_with_tools_idx = i
            break

    # If we found one, keep everything from that point forward
    if last_ai_with_tools_idx is not None:
        to_remove = messages[:last_ai_with_tools_idx]
    else:
        # No tool calls in conversation, just keep last 2 messages
        to_remove = messages[:-2]

    if to_remove:
        return {"messages": [RemoveMessage(id=m.id) for m in to_remove if m.id is not None]}

    return None
