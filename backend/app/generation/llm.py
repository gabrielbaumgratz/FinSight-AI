"""Provedores de LLM: Anthropic (padrão), OpenAI-compatível (OpenAI/Ollama/vLLM) e Mock.

Interface mínima: stream() de texto e complete() curto. Falha de provedor real levanta
ProviderError; nunca é trocada silenciosamente pelo mock (ADR-0006).
"""

import re
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from app.core.config import get_settings
from app.core.errors import ProviderError, ProviderNotConfiguredError

if TYPE_CHECKING:
    from app.services.credentials import Credential


@dataclass(slots=True)
class LLMUsage:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    served_by: str | None = None  # modelo que de fato respondeu (fallback do servidor)


@dataclass(slots=True)
class LLMRequest:
    system: str
    user: str
    max_tokens: int = 2000
    usage: LLMUsage = field(default_factory=LLMUsage)


class LLMProvider(Protocol):
    provider: str
    model: str
    is_mock: bool

    def stream(self, request: LLMRequest) -> AsyncIterator[str]: ...

    async def complete(self, request: LLMRequest) -> str: ...


class AnthropicProvider:
    """Claude via SDK oficial. Opus 5.5: thinking adaptativo sempre ligado, effort explícito,
    e fallback do lado do servidor para recusas de segurança (fallbacks="default")."""

    provider = "anthropic"
    is_mock = False
    FALLBACK_BETA = "server-side-fallback-2026-07-01"
    FALLBACK_MODELS = {
        "claude-fable-5-2",
        "claude-fable-5-1",
        "claude-opus-5-5",
        "claude-opus-5",
        "claude-sonnet-5-5",
    }

    def __init__(self, model: str, effort: str = "medium", api_key: str | None = None) -> None:
        s = get_settings()
        if api_key is None and s.anthropic_api_key is not None:
            api_key = s.anthropic_api_key.get_secret_value()
        if api_key is None:
            raise ProviderNotConfiguredError(
                "Anthropic API key is not set (Settings or FINSIGHT_ANTHROPIC_API_KEY)"
            )
        import anthropic

        self._anthropic = anthropic
        self.api_key = api_key
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = model
        self.effort = effort

    def _params(self, request: LLMRequest) -> dict:
        params: dict = {
            "model": self.model,
            "max_tokens": max(request.max_tokens, 4000),  # inclui espaço para o thinking
            "system": request.system,
            "messages": [{"role": "user", "content": request.user}],
            "output_config": {"effort": self.effort},
        }
        if self.model in self.FALLBACK_MODELS:
            params["betas"] = [self.FALLBACK_BETA]
            params["fallbacks"] = "default"
        return params

    async def stream(self, request: LLMRequest) -> AsyncIterator[str]:
        try:
            async with self.client.beta.messages.stream(**self._params(request)) as stream:
                async for text in stream.text_stream:
                    yield text
                final = await stream.get_final_message()
        except self._anthropic.APIStatusError as exc:
            raise ProviderError(f"Anthropic API error {exc.status_code}") from exc
        except self._anthropic.APIConnectionError as exc:
            raise ProviderError("Could not reach the Anthropic API") from exc
        if final.stop_reason == "refusal":
            raise ProviderError("The model declined to answer this request")
        request.usage.prompt_tokens = final.usage.input_tokens
        request.usage.completion_tokens = final.usage.output_tokens
        request.usage.served_by = final.model

    async def complete(self, request: LLMRequest) -> str:
        return "".join([chunk async for chunk in self.stream(request)]).strip()


class OpenAICompatibleProvider:
    """OpenAI ou qualquer servidor compatível (Ollama em /v1, vLLM)."""

    is_mock = False

    def __init__(self, provider: str, model: str, base_url: str | None, api_key: str) -> None:
        from openai import AsyncOpenAI

        self.provider, self.model = provider, model
        self.client = AsyncOpenAI(base_url=base_url, api_key=api_key)

    async def stream(self, request: LLMRequest) -> AsyncIterator[str]:
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                max_tokens=request.max_tokens,
                stream=True,
                messages=[
                    {"role": "system", "content": request.system},
                    {"role": "user", "content": request.user},
                ],
                stream_options={"include_usage": True},
            )
            async for event in response:
                if event.usage:
                    request.usage.prompt_tokens = event.usage.prompt_tokens
                    request.usage.completion_tokens = event.usage.completion_tokens
                if event.choices and event.choices[0].delta.content:
                    yield event.choices[0].delta.content
        except Exception as exc:
            raise ProviderError(f"{self.provider} error: {type(exc).__name__}") from exc
        request.usage.served_by = self.model

    async def complete(self, request: LLMRequest) -> str:
        return "".join([chunk async for chunk in self.stream(request)]).strip()


_SOURCE = re.compile(r'<source id="(S\d+)"[^>]*>\n(.*?)\n</source>', re.S)
_QUESTION = re.compile(r"<question>\n(.*?)\n</question>", re.S)


class MockExtractiveLLM:
    """MOCK determinístico para testes e demos offline. NÃO é um modelo de linguagem.

    Seleciona as sentenças das fontes com mais termos da pergunta e as devolve citadas.
    Toda resposta é marcada is_mock=True na API, no banco e na UI.
    """

    provider = "mock"
    model = "extractive-mock"
    is_mock = True

    def _answer(self, request: LLMRequest) -> str:
        question_match = _QUESTION.search(request.user)
        if not question_match:  # condensação / multi-query: devolve a última pergunta
            return request.user.rsplit("Latest message:", 1)[-1].strip()
        question = question_match.group(1)
        terms = {t for t in re.findall(r"[a-z0-9]+", question.lower()) if len(t) > 3}
        if "<retrieval_note>" in request.user:
            # Período pedido não existe no escopo: só responde se alguma fonte citar o ano.
            years = re.findall(r"\b(?:19|20)\d{2}\b", question)
            if not any(y in body for _, body in _SOURCE.findall(request.user) for y in years):
                return "The provided documents do not contain sufficient evidence to answer this."
        scored = []
        for marker, body in _SOURCE.findall(request.user):
            # Quebra de linha separa título de seção, linha de tabela e parágrafo.
            for sentence in re.split(r"(?<=[.!?])\s+|\n+", body):
                words = set(re.findall(r"[a-z0-9]+", sentence.lower()))
                score = len(terms & words)
                if score and 30 <= len(sentence) <= 400:
                    scored.append((score, marker, sentence.strip()))
        scored.sort(key=lambda x: -x[0])
        if not scored or scored[0][0] < 2:
            return "The provided documents do not contain sufficient evidence to answer this."
        picked, seen = [], set()
        for _, marker, sentence in scored:
            if sentence not in seen:
                picked.append(f"{sentence} [{marker}]")
                seen.add(sentence)
            if len(picked) == 3:
                break
        return "[MOCK extractive answer]\n" + "\n".join(f"- {p}" for p in picked)

    async def stream(self, request: LLMRequest) -> AsyncIterator[str]:
        text = self._answer(request)
        for i in range(0, len(text), 24):
            yield text[i : i + 24]
        request.usage.served_by = self.model

    async def complete(self, request: LLMRequest) -> str:
        return self._answer(request)


def get_llm(
    provider: str | None = None,
    model: str | None = None,
    creds: "Credential | None" = None,
) -> LLMProvider:
    """creds: chave/endereço salvos pela interface; têm prioridade sobre as variáveis de ambiente."""
    s = get_settings()
    provider = provider or s.default_llm_provider
    key = creds.api_key if creds else None
    url = creds.base_url if creds else None

    def secret(env_value) -> str | None:
        return key or (env_value.get_secret_value() if env_value is not None else None)

    if provider == "anthropic":
        return AnthropicProvider(model or s.default_llm_model, api_key=key)
    if provider == "openai":
        api_key = secret(s.openai_api_key)
        if api_key is None:
            raise ProviderNotConfiguredError(
                "OpenAI API key is not set (Settings or FINSIGHT_OPENAI_API_KEY)"
            )
        return OpenAICompatibleProvider("openai", model or "gpt-5", url or s.openai_base_url, api_key)
    if provider == "ollama":
        base = url or s.ollama_base_url
        if not base:
            raise ProviderNotConfiguredError(
                "Ollama address is not set (Settings or FINSIGHT_OLLAMA_BASE_URL)"
            )
        return OpenAICompatibleProvider("ollama", model or s.ollama_model, base.rstrip("/") + "/v1", "ollama")
    if provider == "gemini":
        api_key = secret(s.gemini_api_key)
        if api_key is None:
            raise ProviderNotConfiguredError(
                "Gemini API key is not set (Settings or FINSIGHT_GEMINI_API_KEY)"
            )
        return OpenAICompatibleProvider(
            "gemini",
            model or "gemini-2.5-flash",
            "https://generativelanguage.googleapis.com/v1beta/openai/",
            api_key,
        )
    if provider == "custom":
        api_key = secret(s.custom_llm_api_key)
        base = url or s.custom_llm_base_url
        if not base or api_key is None:
            raise ProviderNotConfiguredError("The custom provider needs both an address and an API key")
        if not model:
            raise ProviderNotConfiguredError("Choose a model name for the custom provider")
        return OpenAICompatibleProvider("custom", model, base, api_key)
    if provider == "mock":
        if not s.allow_mock_providers:
            raise ProviderNotConfiguredError("Mock providers are disabled")
        return MockExtractiveLLM()
    raise ProviderNotConfiguredError(f"Unknown LLM provider: {provider}")


def get_fast_llm(main: LLMProvider) -> LLMProvider:
    """Modelo barato para condensação de pergunta e multi-query (mesmo provedor)."""
    if main.provider == "anthropic":
        return AnthropicProvider(
            get_settings().fast_llm_model, effort="low", api_key=getattr(main, "api_key", None)
        )
    return main
