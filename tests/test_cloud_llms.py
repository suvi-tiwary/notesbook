"""
Unit tests for cloud LLM providers: OpenAI, Groq, and Anthropic.

Tests message payload formatting, tool conversion, reply parsing, and factory integration
without requiring real network requests or API keys.
"""

import unittest
from unittest.mock import patch
import numpy as np

from rag_titan.config import get_settings
from rag_titan.embeddings import OpenAIEmbedder
from rag_titan.factory import build_embedder, build_llm
from rag_titan.llm import AnthropicLLM, GroqLLM, OpenAILLM


class TestOpenAILLM(unittest.TestCase):
    """Test suite for OpenAILLM and OpenAICompatibleLLM."""

    def test_missing_api_key_raises_error(self):
        llm = OpenAILLM(api_key="")
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(ValueError) as ctx:
                llm.chat([{"role": "user", "content": "hi"}])
            self.assertIn("OPENAI_API_KEY", str(ctx.exception))

    @patch("rag_titan.llm.openai_compatible_llm.post_json")
    def test_chat_sends_correct_payload_and_parses_reply(self, mock_post):
        mock_post.return_value = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "Hello! How can I help?",
                    }
                }
            ]
        }

        llm = OpenAILLM(model="gpt-4o-mini", api_key="sk-test-key")
        result = llm.chat([{"role": "user", "content": "Hi"}])

        self.assertEqual(result["content"], "Hello! How can I help?")
        self.assertEqual(result["tool_calls"], [])

        # Check call arguments to post_json
        url, payload = mock_post.call_args[0][0], mock_post.call_args[0][1]
        headers = mock_post.call_args[1]["headers"]

        self.assertEqual(url, "https://api.openai.com/v1/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer sk-test-key")
        self.assertEqual(payload["model"], "gpt-4o-mini")
        self.assertEqual(payload["messages"], [{"role": "user", "content": "Hi"}])

    @patch("rag_titan.llm.openai_compatible_llm.post_json")
    def test_chat_parses_tool_calls(self, mock_post):
        mock_post.return_value = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {
                                "id": "call_123",
                                "type": "function",
                                "function": {
                                    "name": "calculator",
                                    "arguments": '{"a": 2, "b": 3}',
                                },
                            }
                        ],
                    }
                }
            ]
        }

        llm = OpenAILLM(api_key="sk-test")
        result = llm.chat([{"role": "user", "content": "compute 2+3"}])

        self.assertEqual(len(result["tool_calls"]), 1)
        tool_call = result["tool_calls"][0]
        self.assertEqual(tool_call["name"], "calculator")
        self.assertEqual(tool_call["arguments"], {"a": 2, "b": 3})
        self.assertEqual(tool_call["id"], "call_123")

    def test_tool_result_message_format(self):
        llm = OpenAILLM(api_key="sk-test")
        tool_call = {"id": "call_456", "name": "calc"}
        msg = llm.tool_result_message(tool_call, 42)

        self.assertEqual(msg["role"], "tool")
        self.assertEqual(msg["tool_call_id"], "call_456")
        self.assertEqual(msg["content"], "42")


class TestGroqLLM(unittest.TestCase):
    """Test suite for GroqLLM."""

    def test_groq_defaults(self):
        llm = GroqLLM(api_key="gsk-test")
        self.assertEqual(llm.model, "llama-3.3-70b-versatile")
        self.assertEqual(llm.base_url, "https://api.groq.com/openai/v1")
        self.assertEqual(llm.api_key_env, "GROQ_API_KEY")

    @patch("rag_titan.llm.openai_compatible_llm.post_json")
    def test_groq_chat_call(self, mock_post):
        mock_post.return_value = {
            "choices": [{"message": {"role": "assistant", "content": "Fast reply!"}}]
        }

        llm = GroqLLM(api_key="gsk-test")
        reply = llm.ask("You are helpful.", "Hello")

        self.assertEqual(reply, "Fast reply!")
        url = mock_post.call_args[0][0]
        self.assertEqual(url, "https://api.groq.com/openai/v1/chat/completions")


class TestAnthropicLLM(unittest.TestCase):
    """Test suite for AnthropicLLM."""

    def test_missing_api_key_raises_error(self):
        llm = AnthropicLLM(api_key="")
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(ValueError) as ctx:
                llm.chat([{"role": "user", "content": "hi"}])
            self.assertIn("ANTHROPIC_API_KEY", str(ctx.exception))

    @patch("rag_titan.llm.anthropic_llm.post_json")
    def test_separates_system_and_user_messages(self, mock_post):
        mock_post.return_value = {
            "content": [{"type": "text", "text": "Claude reply"}],
            "role": "assistant",
        }

        llm = AnthropicLLM(api_key="sk-ant-test")
        messages = [
            {"role": "system", "content": "System instruction."},
            {"role": "user", "content": "User question."},
        ]
        result = llm.chat(messages)

        self.assertEqual(result["content"], "Claude reply")

        url = mock_post.call_args[0][0]
        payload = mock_post.call_args[0][1]
        headers = mock_post.call_args[1]["headers"]

        self.assertEqual(url, "https://api.anthropic.com/v1/messages")
        self.assertEqual(headers["x-api-key"], "sk-ant-test")
        self.assertEqual(headers["anthropic-version"], "2023-06-01")
        self.assertEqual(payload["system"], "System instruction.")
        self.assertEqual(payload["messages"], [{"role": "user", "content": "User question."}])

    @patch("rag_titan.llm.anthropic_llm.post_json")
    def test_parses_anthropic_tool_calls(self, mock_post):
        mock_post.return_value = {
            "role": "assistant",
            "content": [
                {"type": "text", "text": "Checking..."},
                {
                    "type": "tool_use",
                    "id": "toolu_01",
                    "name": "lookup",
                    "input": {"query": "weather"},
                },
            ],
        }

        llm = AnthropicLLM(api_key="sk-ant-test")
        result = llm.chat([{"role": "user", "content": "Check weather"}])

        self.assertEqual(result["content"], "Checking...")
        self.assertEqual(len(result["tool_calls"]), 1)
        self.assertEqual(result["tool_calls"][0]["name"], "lookup")
        self.assertEqual(result["tool_calls"][0]["arguments"], {"query": "weather"})
        self.assertEqual(result["tool_calls"][0]["id"], "toolu_01")

    def test_anthropic_tool_result_format(self):
        llm = AnthropicLLM(api_key="sk-ant-test")
        tool_call = {"id": "toolu_123", "name": "lookup"}
        msg = llm.tool_result_message(tool_call, "Sunny, 22C")

        self.assertEqual(msg["role"], "user")
        self.assertEqual(len(msg["content"]), 1)
        block = msg["content"][0]
        self.assertEqual(block["type"], "tool_result")
        self.assertEqual(block["tool_use_id"], "toolu_123")
        self.assertEqual(block["content"], "Sunny, 22C")


class TestOpenAIEmbedder(unittest.TestCase):
    """Test suite for OpenAIEmbedder."""

    @patch("rag_titan.embeddings.openai_embedder.post_json")
    def test_embed_many_returns_numpy_vectors(self, mock_post):
        mock_post.return_value = {
            "data": [
                {"index": 0, "embedding": [0.1, 0.2, 0.3]},
                {"index": 1, "embedding": [0.4, 0.5, 0.6]},
            ]
        }

        embedder = OpenAIEmbedder(api_key="sk-test")
        vectors = embedder.embed_many(["first text", "second text"])

        self.assertEqual(len(vectors), 2)
        self.assertIsInstance(vectors[0], np.ndarray)
        np.testing.assert_array_almost_equal(vectors[0], np.array([0.1, 0.2, 0.3]))


class TestFactoryIntegration(unittest.TestCase):
    """Test suite verifying factory builds all providers based on settings."""

    def test_build_openai_llm(self):
        settings = get_settings({"llm_provider": "openai", "openai_api_key": "key1"})
        llm = build_llm(settings)
        self.assertIsInstance(llm, OpenAILLM)
        self.assertEqual(llm.model, "gpt-4o-mini")

    def test_build_groq_llm(self):
        settings = get_settings({"llm_provider": "groq", "groq_api_key": "key2"})
        llm = build_llm(settings)
        self.assertIsInstance(llm, GroqLLM)
        self.assertEqual(llm.model, "llama-3.3-70b-versatile")

    def test_build_anthropic_llm(self):
        settings = get_settings({"llm_provider": "anthropic", "anthropic_api_key": "key3"})
        llm = build_llm(settings)
        self.assertIsInstance(llm, AnthropicLLM)
        self.assertEqual(llm.model, "claude-3-5-haiku-20241022")

    def test_build_openai_embedder(self):
        settings = get_settings({"embed_provider": "openai", "openai_api_key": "key4"})
        embedder = build_embedder(settings)
        self.assertIsInstance(embedder, OpenAIEmbedder)
        self.assertEqual(embedder.model, "text-embedding-3-small")


if __name__ == "__main__":
    unittest.main()
