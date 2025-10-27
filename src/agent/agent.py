"""
Orchestrates the two-stage software reconstruction agent pipeline.
"""
import os
import sys

from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain.agents import create_agent
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver


# NECESSARY: In order to enable imports from local modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
# pylint: disable=wrong-import-position
from src.agent.git_clone_agent import create_git_clone_agent
from src.agent.prompt import arch_recon_system_prompt
from src.agent.software_agent_state import SoftwareAgentState
from src.agent.middleware.planning import PersistentPlanningMiddleware
from src.agent.middleware.messages import clear_message

from src.agent.tools.drawing import get_drawing_tools
from src.agent.tools.git.github import load_extracted_repository
from src.agent.tools.human_in_the_loop.config import DefaultInterruptConfig
from src.agent.tools.human_in_the_loop.human_in_the_loop import (
    create_human_in_the_loop_configuration,
    apply_interrupt_config_or_default,
)
from src.agent.tools.navigation import (
    get_navigation_tools,
    get_file_management_tools
)


navigation_tools = get_navigation_tools()
file_management_tools = get_file_management_tools()
drawing_tools = get_drawing_tools()
tools = (
    [load_extracted_repository]
    + drawing_tools
    + file_management_tools
)


MODEL = "openai:gpt-5-nano"
git_clone_agent = create_git_clone_agent(MODEL)
apply_interrupt_config_or_default(tools, DefaultInterruptConfig)
tool_interrupt_configuration = create_human_in_the_loop_configuration(tools)

arch_recon_agent = create_agent(
    MODEL,
    tools=tools,
    system_prompt=arch_recon_system_prompt(load_extracted_repository),
    middleware=[HumanInTheLoopMiddleware(interrupt_on=tool_interrupt_configuration),
                PersistentPlanningMiddleware(), clear_message]
)

graph_builder = StateGraph(SoftwareAgentState)
graph_builder.add_node("git_clone_agent", git_clone_agent)
graph_builder.add_node("arch_recon_agent", arch_recon_agent)

graph_builder.add_edge(START, "git_clone_agent")

graph_builder.add_conditional_edges(
    "git_clone_agent",
    lambda state: "arch_recon_agent" if state.get("has_extracted_repo") else END,
    {
        "arch_recon_agent": "arch_recon_agent",
        END: END
    }
)
graph_builder.add_edge("arch_recon_agent", END)

# Use AsyncSqliteSaver for async-safe checkpoint persistence
# This avoids blocking file I/O operations that cause errors in LangGraph
memory = AsyncSqliteSaver.from_conn_string(".langgraph_api/checkpoints.db")
agent = graph_builder.compile(checkpointer=memory)
