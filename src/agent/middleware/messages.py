"""src.agent.middleware.messages - middleware for message handling in the software agent."""
from langgraph.runtime import Runtime
from langchain.agents.middleware import after_agent
from langchain.messages import RemoveMessage

from src.agent.software_agent_state import SoftwareAgentState

@after_agent
def clear_message(state: SoftwareAgentState, _: Runtime):
    """Method for cleaning messages before passing to other agent."""
    messages = state["messages"]
    if messages and messages[-1].type == "tool":
        return {"messages": [RemoveMessage(id=m.id) for m in messages[:1] if m.id is not None]}
    return None
