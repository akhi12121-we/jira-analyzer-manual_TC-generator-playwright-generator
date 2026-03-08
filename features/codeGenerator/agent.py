"""
Code Generation Agents
----------------------
Creates CrewAI agents for framework analysis and Playwright JS code generation.
No recording dependency.  JavaScript only.  Framework-aware.
"""
import os
import yaml


def _create_llm_instance(model: str, provider: str = None):
    """Create LLM instance from model string and provider."""
    if provider:
        provider = provider.lower()

    if not provider:
        if os.getenv("OPENAI_API_KEY"):
            provider = "openai"
        elif os.getenv("ANTHROPIC_API_KEY"):
            provider = "anthropic"
        elif os.getenv("OPENROUTER_API_KEY"):
            provider = "openrouter"
        elif "gpt" in model.lower() or "openai" in model.lower():
            provider = "openai"
        elif "claude" in model.lower() or "anthropic" in model.lower():
            provider = "anthropic"
        elif "openrouter" in model.lower():
            provider = "openrouter"

    try:
        if provider == "openai":
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(model=model, temperature=0)
        elif provider == "anthropic":
            from langchain_anthropic import ChatAnthropic
            return ChatAnthropic(model=model, temperature=0)
        elif provider == "openrouter":
            from langchain_openai import ChatOpenAI
            openrouter_key = os.getenv("OPENROUTER_API_KEY")
            if not openrouter_key:
                raise ValueError("OPENROUTER_API_KEY not found in environment")
            return ChatOpenAI(
                model=model,
                base_url="https://openrouter.ai/api/v1",
                api_key=openrouter_key,
                temperature=0,
            )
    except ImportError as e:
        raise ImportError(f"Required langchain package not installed: {e}")

    try:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model, temperature=0)
    except Exception as e:
        raise ValueError(
            f"Could not create LLM for model={model}, provider={provider}: {e}"
        )


def _load_yaml_config(key: str) -> dict:
    yaml_path = os.path.join(os.path.dirname(__file__), "agent.yaml")
    with open(yaml_path, "r") as fh:
        return yaml.safe_load(fh)[key]


def create_code_generator_agent(model: str, provider: str = None):
    """Create the Playwright JS code generator agent."""
    from crewai import Agent
    cfg = _load_yaml_config("code_generator")
    llm = _create_llm_instance(model, provider)
    return Agent(
        role=cfg["role"],
        goal=cfg["goal"],
        backstory=cfg["backstory"],
        llm=llm,
        allow_delegation=cfg.get("allow_delegation", False),
        verbose=cfg.get("verbose", True),
        memory=False,
    )


def create_framework_analyzer_agent(model: str, provider: str = None):
    """Create the framework structure analyzer agent."""
    from crewai import Agent
    cfg = _load_yaml_config("framework_analyzer")
    llm = _create_llm_instance(model, provider)
    return Agent(
        role=cfg["role"],
        goal=cfg["goal"],
        backstory=cfg["backstory"],
        llm=llm,
        allow_delegation=cfg.get("allow_delegation", False),
        verbose=cfg.get("verbose", True),
        memory=False,
    )
