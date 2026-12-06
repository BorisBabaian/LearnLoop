from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol
from urllib.parse import urlsplit
import tomllib

from pydantic import Field, StrictInt, model_validator
from learnloop.domain.contracts import GradingInput, Usage
from learnloop.domain.inputs import StrictRecord


class ProviderConfig(StrictRecord):
    provider: Literal['disabled', 'ollama'] = 'disabled'
    base_url: str = 'http://127.0.0.1:11434'
    model: str = 'qwen2.5:1.5b-instruct-q4_K_M'
    timeout: float = Field(default=90.0, gt=0, le=300, allow_inf_nan=False)
    max_output_tokens: StrictInt = Field(default=1024, ge=1, le=8192)
    context_budget: StrictInt = Field(default=8192, ge=512, le=32768)
    temperature: float = Field(default=0.0, ge=0, le=2, allow_inf_nan=False)
    seed: StrictInt | None = 1729
    pin_path: str = 'artifacts/ollama/qwen2.5-1.5b-q4km.pin.json'
    l1_path: str = 'prompts/llm/L1.txt'
    l2_path: str = 'prompts/llm/L2.txt'
    prompt_version: str = 'pending-L1-L2'
    prompt_assembly: Literal['json_instructions_v1', 'system_instructions_v2', 'source_layout_v3'] = 'json_instructions_v1'
    wire_schema_version: Literal['contract_v1', 'scored_or_abstained_v2', 'source_quotes_v3', 'source_observation_first_v4'] = 'contract_v1'

    @model_validator(mode='after')
    def local_only(self):
        url = urlsplit(self.base_url)
        if (url.scheme != 'http' or url.hostname not in {'localhost','127.0.0.1','::1'}
            or url.username or url.password or url.query or url.fragment or url.path not in ('','/')):
            raise ValueError('Provider URL must be a plain local HTTP origin')
        if self.max_output_tokens + 256 >= self.context_budget:
            raise ValueError('Output budget must leave input/context room')
        if not self.model.strip():
            raise ValueError('Model identifier is required')
        return self


def load_config(path: Path) -> ProviderConfig:
    return ProviderConfig.model_validate(tomllib.loads(path.read_text()))


@dataclass(frozen=True)
class ProviderResponse:
    raw_response: str | None
    usage: Usage
    metadata: dict
    error_code: str | None = None
    retryable: bool = False
    request_sent: bool = False
    wire_response: str | None = None  # Private transport audit; never returned to frontend.


class GradingProvider(Protocol):
    """Exactly one generation attempt. The caller owns the ONLY retry loop."""
    def generate(self, value: GradingInput, *, deadline: float,
                 retry_issues: tuple[str, ...] = ()) -> ProviderResponse: ...


class DisabledProvider:
    def generate(self, value: GradingInput, *, deadline: float, retry_issues=()) -> ProviderResponse:
        return ProviderResponse(None, Usage(), {'provider':'disabled'}, 'provider_disabled')


class ProviderError(Exception):
    def __init__(self, code: str, *, retryable=False):
        self.code, self.retryable = code, retryable
        super().__init__(code)  # Only safe enumerated codes; never response body/credentials.
