import os
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")


def setup_observability():
    """Enable LangSmith tracing for every LLM call (LangChain AND CrewAI/litellm),
    if LANGCHAIN_API_KEY is configured in the environment. No-ops otherwise so the
    app still runs fine without a LangSmith account.
    """
    api_key = os.getenv("LANGCHAIN_API_KEY")
    if not api_key:
        return False

    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_PROJECT"] = os.getenv("LANGCHAIN_PROJECT", "sentinel")
    os.environ.setdefault("LANGCHAIN_ENDPOINT", "https://api.smith.langchain.com")

    # CrewAI's LLM class runs on litellm, not LangChain, so LANGCHAIN_TRACING_V2
    # alone won't capture those calls — route litellm's own callback to LangSmith too.
    try:
        import litellm

        if "langsmith" not in litellm.success_callback:
            litellm.success_callback.append("langsmith")
    except ImportError:
        pass

    return True