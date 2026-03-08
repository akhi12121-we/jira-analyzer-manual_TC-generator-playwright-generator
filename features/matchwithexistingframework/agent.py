"""
Framework Matcher Agent
-----------------------
Agent that analyzes existing Playwright framework and suggests missing code.
"""

import os
import yaml
from crewai import Agent


def _create_llm_instance(model: str, provider: str = None):
    """Create LLM instance from model string (same pattern as codeGenerator)"""
    # Normalize provider name
    if provider:
        provider = provider.lower()
    
    # Determine provider from parameter, environment variables, or model name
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
                temperature=0
            )
    except ImportError as e:
        raise ImportError(f"Required langchain package not installed: {e}")
    
    # Fallback: try OpenAI as default
    try:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model, temperature=0)
    except Exception as e:
        raise ValueError(f"Could not create LLM instance for model: {model}, provider: {provider}. Error: {e}")


def create_framework_matcher_agent(model: str, provider: str = None):
    """
    Creates the framework matcher agent.
    
    Args:
        model: The LLM model string to use
        provider: Optional provider name (OpenAI, Anthropic, OpenRouter)
        
    Returns:
        Agent: The framework matcher agent instance
    """
    # Load configuration from YAML
    yaml_path = os.path.join(os.path.dirname(__file__), 'agent.yaml')
    with open(yaml_path, 'r') as file:
        config = yaml.safe_load(file)
    
    agent_config = config['framework_matcher']
    
    # Create LLM instance (required for CrewAI)
    llm = _create_llm_instance(model, provider)
    
    return Agent(
        role=agent_config['role'],
        goal=agent_config['goal'],
        backstory=agent_config['backstory'],
        llm=llm,
        verbose=agent_config.get('verbose', True),
        allow_delegation=agent_config.get('allow_delegation', False),
        memory=False  # Disable memory like codeGenerator
    )

