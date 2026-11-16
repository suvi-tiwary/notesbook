"""
Base class for OpenAI-compatible chat completion APIs (OpenAI, Groq, etc.).
"""

import json
import os

from rag_titan.llm.base_llm import BaseLLM
from rag_titan.llm.http_client import post_json
from rag_titan.llm.tool_schema import tools_to_schemas
from rag_titan.utils.logger import get_logger

logger = get_logger(__name__)


class OpenAICompatibleLLM(BaseLLM):
    """
    Client for any service implementing the OpenAI /chat/completions API.

    Args:
        model: model identifier.
        api_key: API key string or None to read from api_key_env.
        base_url: base API URL (e.g. "https://api.openai.com/v1").
        api_key_env: name of the environment variable containing the key.
        temperature: optional sampling temperature.
    """

    def __init__(self, model, api_key=None, base_url="https://api.openai.com/v1",
                 api_key_env="OPENAI_API_KEY", temperature=None):
        super().__init__(model)
        self.api_key_env = api_key_env
        self.api_key = api_key or os.getenv(api_key_env)
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature

    def chat(self, messages, tools=None):
        """Send chat messages and return standard reply dict."""
        self._check_api_key()
        logger.debug("Calling %s model '%s'", self.__class__.__name__, self.model)

        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}

        payload = {
            "model": self.model,
            "messages": messages,
        }
        if self.temperature is not None:
            payload["temperature"] = self.temperature

        tool_schemas = tools_to_schemas(tools)
        if tool_schemas:
            payload["tools"] = tool_schemas

        reply = post_json(url, payload, headers=headers)
        return self._format_reply(reply)

    def tool_result_message(self, tool_call, result):
        """Build the tool result message following OpenAI's specification."""
        call_id = tool_call.get("id") or "call_0"
        return {
            "role": "tool",
            "tool_call_id": call_id,
            "content": str(result),
        }

    def _check_api_key(self):
        """Ensure an API key is available."""
        if not self.api_key:
            raise ValueError(
                f"{self.__class__.__name__} requires an API key. Set the {self.api_key_env} "
                "environment variable or pass api_key=..."
            )

    def _format_reply(self, reply):
        """Parse the choices[0].message structure into rag-titan's format."""
        choices = reply.get("choices") or []
        if not choices:
            raise RuntimeError(f"API reply contained no choices: {reply!r}")

        msg = choices[0].get("message") or {}
        content = msg.get("content") or ""
        tool_calls = self._parse_tool_calls(msg.get("tool_calls"))

        return {
            "content": content,
            "tool_calls": tool_calls,
            "message": msg,
        }

    def _parse_tool_calls(self, raw_calls):
        """Extract name and arguments dict from raw tool calls."""
        parsed = []
        for call in raw_calls or []:
            func = call.get("function") or {}
            args = func.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    args = {}
            item = {
                "name": func.get("name"),
                "arguments": args,
            }
            if "id" in call:
                item["id"] = call["id"]
            parsed.append(item)
        return parsed
