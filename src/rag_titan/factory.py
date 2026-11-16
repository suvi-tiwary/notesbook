"""
The only place that knows which class to use for each setting.

Adding a new provider or strategy:
    1. create its class in the right folder
    2. add one `if name == ...` line in the matching build_* function
    3. change the setting in .env (or pass it in `get_settings()`)
"""

from rag_titan.chunking.fixed_size import CharacterChunker, RecursiveChunker, TokenChunker, WordChunker
from rag_titan.chunking.structure_aware import HeadingChunker, PageChunker, ParagraphChunker, SentenceChunker
from rag_titan.embeddings.hash_embedder import HashEmbedder
from rag_titan.embeddings.ollama_embedder import OllamaEmbedder
from rag_titan.embeddings.openai_embedder import OpenAIEmbedder
from rag_titan.generation.grounded_generator import GroundedGenerator
from rag_titan.llm import AnthropicLLM, GroqLLM, OllamaLLM, OpenAILLM
from rag_titan.pipelines.indexing_pipeline import IndexingPipeline
from rag_titan.rag_types.adaptive.adaptive_rag import AdaptiveRAG
from rag_titan.rag_types.simple_rag import SimpleRAG
from rag_titan.retrieval.dense_retriever import DenseRetriever
from rag_titan.retrieval.rerankers.keyword_reranker import KeywordReranker
from rag_titan.retrieval.rerankers.no_reranker import NoReranker
from rag_titan.vector_stores.memory_store import MemoryStore

# every RAG type the package can build, used by build_rag() and the CLI
RAG_TYPES = ["simple", "adaptive"]

# every chunker build_chunker() knows, used by the CLI
CHUNKERS = ["word", "character", "token", "recursive", "sentence", "paragraph", "heading", "page"]


LLM_PROVIDERS = ["ollama", "openai", "groq", "anthropic"]
DEFAULT_LLM_MODELS = {"ollama": "gemma3:4b", "openai": "gpt-4o-mini",
                      "groq": "llama-3.3-70b-versatile", "anthropic": "claude-3-5-haiku-20241022"}

EMBED_PROVIDERS = ["ollama", "hash", "openai"]
DEFAULT_EMBED_MODELS = {"ollama": "nomic-embed-text", "openai": "text-embedding-3-small"}


def build_llm(settings, model=None, think=False):
    """Create the chat model named in settings["llm_provider"]."""
    name = (settings.get("llm_provider") or "ollama").lower()
    model = model or settings.get("llm_model")
    if model in (None, "gemma3:4b"):
        model = DEFAULT_LLM_MODELS.get(name, model)

    if name == "ollama":
        return OllamaLLM(model or "gemma3:4b", host=settings.get("ollama_host"), think=think)
    if name == "openai":
        return OpenAILLM(model=model, api_key=settings.get("openai_api_key"),
                         base_url=settings.get("openai_base_url", "https://api.openai.com/v1"))
    if name == "groq":
        return GroqLLM(model=model, api_key=settings.get("groq_api_key"),
                       base_url=settings.get("groq_base_url", "https://api.groq.com/openai/v1"))
    if name == "anthropic":
        return AnthropicLLM(model=model, api_key=settings.get("anthropic_api_key"),
                            base_url=settings.get("anthropic_base_url", "https://api.anthropic.com/v1"))

    raise ValueError(f"Unknown LLM provider: {name}. Choose from: {', '.join(LLM_PROVIDERS)}")


def build_agent_llm(settings):
    """Create the chat model used by agents (it must support tools)."""
    return build_llm(settings, model=settings["agent_model"], think=settings["agent_think"])


def build_embedder(settings):
    """Create the embedding model named in settings["embed_provider"]."""
    name = (settings.get("embed_provider") or "ollama").lower()
    model = settings.get("embed_model")
    if model in (None, "nomic-embed-text"):
        model = DEFAULT_EMBED_MODELS.get(name, model)

    if name == "ollama":
        return OllamaEmbedder(model or "nomic-embed-text", host=settings.get("ollama_host"))
    if name == "hash":
        return HashEmbedder()
    if name == "openai":
        return OpenAIEmbedder(model=model or "text-embedding-3-small",
                              api_key=settings.get("openai_api_key"),
                              base_url=settings.get("openai_base_url", "https://api.openai.com/v1"))

    raise ValueError(f"Unknown embedding provider: {name}. Choose from: {', '.join(EMBED_PROVIDERS)}")


def build_chunker(settings):
    """
    Create the chunker named in settings["chunker"].
    chunk_size and chunk_overlap count words, characters or tokens,
    depending on the chunker.
    """
    name = settings["chunker"]
    size, overlap = settings["chunk_size"], settings["chunk_overlap"]

    if name == "word":
        return WordChunker(size, overlap)

    if name == "character":
        return CharacterChunker(size, overlap)

    if name == "token":
        return TokenChunker(size, overlap, encoding=settings["chunk_encoding"])

    if name == "recursive":
        return RecursiveChunker(size, overlap)

    # structure-aware chunkers: whole sentences, paragraphs, sections or pages
    structure_aware = {
        "sentence": SentenceChunker,
        "paragraph": ParagraphChunker,
        "heading": HeadingChunker,
        "page": PageChunker,
    }
    if name in structure_aware:
        return structure_aware[name](size, overlap)

    raise ValueError(f"Unknown chunker: {name}")


def build_store(settings):
    """Create the vector store named in settings["vector_store"]."""
    name = settings["vector_store"]

    if name == "memory":
        return MemoryStore()

    raise ValueError(f"Unknown vector store: {name}")


def build_reranker(settings, llm=None):
    """
    Create the reranker named in settings["reranker"].

    `llm` is not used yet. It is here for future LLM-based rerankers.
    """
    name = settings["reranker"]

    if name == "keyword":
        return KeywordReranker()
    if name == "none":
        return NoReranker()

    raise ValueError(f"Unknown reranker: {name}")


def build_generator(settings, llm):
    """Create the answer generator named in settings["generator"]."""
    name = settings["generator"]

    if name == "grounded":
        return GroundedGenerator(llm)

    raise ValueError(f"Unknown generator: {name}")


def build_rag_parts(settings):
    """
    Build every RAG building block, sharing one embedder and one store.

    Returns:
        A dict with "llm", "pipeline", "retriever", "reranker"
        and "generator".
    """
    llm = build_llm(settings)
    embedder = build_embedder(settings)
    store = build_store(settings)

    return {
        "llm": llm,
        "pipeline": IndexingPipeline(build_chunker(settings), embedder, store),
        "retriever": DenseRetriever(embedder, store, dedupe_overlap=settings["dedupe_overlap"]),
        "reranker": build_reranker(settings, llm),
        "generator": build_generator(settings, llm),
    }


def build_rag(rag_type, parts):
    """
    Create one RAG type from the parts made by build_rag_parts().

    Args:
        rag_type: one of RAG_TYPES, for example "simple" or "adaptive".
        parts: the dict returned by build_rag_parts().
    """
    if rag_type == "simple":
        return SimpleRAG(parts["retriever"], parts["reranker"], parts["generator"])

    if rag_type == "adaptive":
        return AdaptiveRAG(
            parts["llm"], parts["retriever"], parts["reranker"], parts["generator"]
        )

    raise ValueError(f"Unknown RAG type: {rag_type}. Choose from {RAG_TYPES}")
