"""
Groq fast chat model integration (https://groq.com).
"""

from rag_titan.llm.openai_compatible_llm import OpenAICompatibleLLM


class GroqLLM(OpenAICompatibleLLM):
    """
    Fast chat model running on Groq LPU inference engine.

    Args:
        model: Groq model name, e.g. "llama-3.3-70b-versatile", "llama-3.1-8b-instant".
        api_key: Groq API key (defaults to GROQ_API_KEY environment variable).
        base_url: API endpoint URL (defaults to "https://api.groq.com/openai/v1").
        temperature: optional sampling temperature.
    """

    def __init__(self, model="llama-3.3-70b-versatile", api_key=None,
                 base_url="https://api.groq.com/openai/v1", temperature=None):
        super().__init__(
            model=model,
            api_key=api_key,
            base_url=base_url,
            api_key_env="GROQ_API_KEY",
            temperature=temperature,
        )
