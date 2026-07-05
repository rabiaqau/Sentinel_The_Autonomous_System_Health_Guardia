import os
from dotenv import load_dotenv
from crewai import LLM

load_dotenv()


def get_crewai_llm():
    """LLM instance for CrewAI Agents."""
    api_key = os.getenv("OPENAI_API_KEY")

    return LLM(
        model="gpt-4o-mini",
        temperature=0,
        api_key=api_key
    )