import os
from typing import TypedDict, Annotated, Sequence
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from langchain_ollama import ChatOllama
from langgraph.prebuilt import create_react_agent
from langchain_core.tools import tool
from tavily import TavilyClient

# Define State
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]

# Define Tools
@tool
def web_search(query: str) -> str:
    """Search the web for real-time information to answer the user's question."""
    try:
        tavily = TavilyClient(api_key=os.environ.get("TAVILY_API_KEY", ""))
        response = tavily.search(query=query, search_depth="basic", max_results=3)
        results = response.get("results", [])
        if not results:
            return "No relevant results found."
        
        formatted_results = "\n\n".join(
            [f"Title: {r.get('title')}\nURL: {r.get('url')}\nContent: {r.get('content')}" for r in results]
        )
        return formatted_results
    except Exception as e:
        return f"Error executing web search: {e}"

tools = [web_search]

# Define LLM
ollama_model = os.getenv("OLLAMA_MODEL", "qwen3:30b")
llm = ChatOllama(model=ollama_model, temperature=0.0)

from langgraph.checkpoint.memory import MemorySaver

memory = MemorySaver()

# Create Agent Graph
# We use the prebuilt ReAct agent for simplicity and robust tool looping
agent_executor = create_react_agent(llm, tools, checkpointer=memory)

async def run_agent_stream(prompt: str, session_id: str):
    """
    Run the agent and yield events asynchronously.
    """
    config = {"configurable": {"thread_id": session_id}}
    async for event in agent_executor.astream_events(
        {"messages": [{"role": "user", "content": prompt}]}, 
        config=config,
        version="v2"
    ):
        yield event
