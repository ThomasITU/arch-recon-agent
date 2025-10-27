""""src.agent.git_clone_agent - Agent for cloning git repositories."""
from langchain.agents import create_agent
from src.agent.middleware.messages import clear_message
from src.agent.software_agent_state import SoftwareAgentState
from src.agent.util import prepare_workspace
from src.agent.prompt import clone_system_prompt


def create_git_clone_agent(model_name: str, name="git_clone_agent"):
    """Create a git clone agent."""
    git_clone_agent = create_agent(
        model_name,
        tools=[prepare_workspace],
        system_prompt=clone_system_prompt(prepare_workspace),
        middleware=[clear_message],
        state_schema=SoftwareAgentState,
        name=name,
    )
    return git_clone_agent
