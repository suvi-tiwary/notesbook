"""
OpenAI embeddings provider (https://platform.openai.com).
"""

import os
import numpy as np

from rag_titan.embeddings.base_embedder import BaseEmbedder
from rag_titan.llm.http_client import post_json


class OpenAIEmbedder(BaseEmbedder):
    """
    Embedding model using OpenAI's embeddings API.

    Args:
        model: model identifier, e.g. "text-embedding-3-small", "text-embedding-3-large".
        api_key: OpenAI API key (defaults to OPENAI_API_KEY environment variable).
        base_url: API endpoint URL (defaults to "https://api.openai.com/v1").
    """

    def __init__(self, model="text-embedding-3-small", api_key=None,
                 base_url="https://api.openai.com/v1"):
        super().__init__(model)
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.base_url = base_url.rstrip("/")

    def embed_many(self, texts):
        """
        Embed a list of strings into numpy float vectors.

        Args:
            texts: list of text strings.

        Returns:
            List of 1D numpy arrays, one per input text.
        """
        if not texts:
            return []

        if not self.api_key:
            raise ValueError(
                "OpenAIEmbedder requires an API key. Set the OPENAI_API_KEY "
                "environment variable or pass api_key=..."
            )

        url = f"{self.base_url}/embeddings"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": self.model,
            "input": texts,
        }

        reply = post_json(url, payload, headers=headers)
        data = sorted(reply.get("data", []), key=lambda item: item.get("index", 0))

        return [np.array(item["embedding"], dtype=float) for item in data]
