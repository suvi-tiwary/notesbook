"""
OpenAI chat model integration (https://platform.openai.com).
"""

from rag_titan.llm.openai_compatible_llm import OpenAICompatibleLLM


class OpenAILLM(OpenAICompatibleLLM):
    """
    Chat model using OpenAI's API.

    Args:
        model: model identifier, e.g. "gpt-4o-mini", "gpt-4o", "gpt-3.5-turbo".
        api_key: OpenAI API key (defaults to OPENAI_API_KEY environment variable).
        base_url: API endpoint URL (defaults to "https://api.openai.com/v1").
        temperature: optional sampling temperature.
    """

    def __init__(self, model="gpt-4o-mini", api_key=None,
                 base_url="https://api.openai.com/v1", temperature=None):
        super().__init__(
            model=model,
            api_key=api_key,
            base_url=base_url,
            api_key_env="OPENAI_API_KEY",
            temperature=temperature,
        )
