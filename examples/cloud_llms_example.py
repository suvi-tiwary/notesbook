"""
How to use cloud LLMs (OpenAI, Groq, Anthropic) with rag-titan.

Three ways to configure your provider:
1. Via environment variables in .env:
       LLM_PROVIDER=openai
       OPENAI_API_KEY=sk-...
2. Via RAGTitan settings in Python:
       rag = RAGTitan(settings={"llm_provider": "groq", "groq_api_key": "gsk_..."})
3. Directly via OOP classes:
       llm = OpenAILLM(model="gpt-4o-mini", api_key="sk-...")
       llm = GroqLLM(model="llama-3.3-70b-versatile", api_key="gsk_...")
       llm = AnthropicLLM(model="claude-3-5-haiku-20241022", api_key="sk-ant-...")
"""

import os
from rag_titan import RAGTitan
from rag_titan.llm import AnthropicLLM, GroqLLM, OpenAILLM


def direct_oop_usage():
    """Instantiate and query any LLM class directly."""
    print("=== Direct OOP Usage ===")

    # 1. OpenAI
    if os.getenv("OPENAI_API_KEY"):
        openai_llm = OpenAILLM(model="gpt-4o-mini")
        reply = openai_llm.ask("You are a helpful assistant.", "What is RAG in one sentence?")
        print(f"OpenAI (gpt-4o-mini): {reply}\n")
    else:
        print("OpenAI: Skipped (set OPENAI_API_KEY to test)")

    # 2. Groq
    if os.getenv("GROQ_API_KEY"):
        groq_llm = GroqLLM(model="llama-3.3-70b-versatile")
        reply = groq_llm.ask("You are a helpful assistant.", "What is RAG in one sentence?")
        print(f"Groq (llama-3.3-70b): {reply}\n")
    else:
        print("Groq: Skipped (set GROQ_API_KEY to test)")

    # 3. Anthropic
    if os.getenv("ANTHROPIC_API_KEY"):
        anthropic_llm = AnthropicLLM(model="claude-3-5-haiku-20241022")
        reply = anthropic_llm.ask("You are a helpful assistant.", "What is RAG in one sentence?")
        print(f"Anthropic (claude-3-5-haiku): {reply}\n")
    else:
        print("Anthropic: Skipped (set ANTHROPIC_API_KEY to test)")


def rag_titan_with_provider():
    """Initialize RAGTitan with a preferred provider and custom settings."""
    print("\n=== RAGTitan Provider Selection ===")

    # Example: run RAGTitan with Groq for super-fast generation
    groq_settings = {
        "llm_provider": "groq",
        "llm_model": "llama-3.3-70b-versatile",
        # "groq_api_key": "gsk_...",
    }
    print("Groq RAG config:", groq_settings)

    # Example: run 100% cloud RAG with OpenAI LLM + OpenAI Embeddings
    openai_cloud_settings = {
        "llm_provider": "openai",
        "llm_model": "gpt-4o-mini",
        "embed_provider": "openai",
        "embed_model": "text-embedding-3-small",
        # "openai_api_key": "sk-...",
    }
    print("OpenAI Cloud RAG config:", openai_cloud_settings)

    # Example: run RAGTitan with Anthropic Claude
    claude_settings = {
        "llm_provider": "anthropic",
        "llm_model": "claude-3-5-haiku-20241022",
        # "anthropic_api_key": "sk-ant-...",
    }
    print("Anthropic Claude RAG config:", claude_settings)


if __name__ == "__main__":
    direct_oop_usage()
    rag_titan_with_provider()
