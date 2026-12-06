"""Native Ollama /api/chat adapter. No OpenAI/llama.cpp compatibility assumptions."""
import json
from pathlib import Path
import re
import time

import httpx

from learnloop.domain.contracts import GradingInput, ModelResponse, Usage, text_hash
from learnloop.domain.validation import strict_json
from learnloop.providers.base import ProviderConfig, ProviderError, ProviderResponse
from learnloop.providers.prompts import PromptBundle
from learnloop.providers.wire_schema import response_schema

# Source-reviewed native format + truncate/shift behavior. Unknown versions fail
# closed until reviewed/tested, rather than silently accepting ignored options.
SUPPORTED_SERVER_VERSIONS = {'0.40.21'}
MAX_RESPONSE_BYTES = 2_000_000


def digest(value):
    if not isinstance(value, str):
        raise ProviderError('metadata_unavailable')
    value = value.removeprefix('sha256:')
    if not re.fullmatch('[0-9a-f]{64}', value):
        raise ProviderError('metadata_unavailable')
    return value


def usage_from(body):
    def count(name):
        item = body.get(name)
        return item if type(item) is int and item >= 0 else None
    return Usage(input_tokens=count('prompt_eval_count'), output_tokens=count('eval_count'), model_fee_usd=None)


def http_error(status, body):
    # Only use provider text for classification, never expose it as a user message.
    message = str(body.get('error', '')).lower() if isinstance(body, dict) else ''
    if status == 404:
        return ProviderError('model_missing')
    if any(w in message for w in ('context length', 'context window', 'input too long', 'context limit')):
        return ProviderError('context_exhausted')
    if any(w in message for w in ('format', 'schema', 'grammar', 'invalid option')):
        return ProviderError('provider_schema_unsupported')
    if any(w in message for w in ('memory', 'out of memory', 'allocation')):
        return ProviderError('insufficient_memory')
    return ProviderError('provider_http_error', retryable=status == 429 or status >= 500)


class OllamaProvider:
    def __init__(self, config: ProviderConfig, *, client=None, prompts=None, pin=None):
        self.config = config
        self.client = client or httpx.Client(transport=httpx.HTTPTransport(retries=0),
            trust_env=False, follow_redirects=False)
        self.owns_client = client is None
        self._prompts, self._pin = prompts, pin

    def close(self):
        if self.owns_client:
            self.client.close()

    def request(self, method, path, deadline, payload=None):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ProviderError('provider_timeout')
        try:
            # Bound response memory, reject redirects, and re-check elapsed time
            # between chunks. httpx itself does not retry transport errors.
            with self.client.stream(method, self.config.base_url.rstrip('/') + path,
                    json=payload, timeout=httpx.Timeout(remaining)) as response:
                chunks, size = [], 0
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > MAX_RESPONSE_BYTES:
                        raise ProviderError('provider_response_too_large')
                    if time.monotonic() > deadline:
                        raise ProviderError('provider_timeout')
                    chunks.append(chunk)
                wire = b''.join(chunks).decode('utf-8')
                try:
                    body = strict_json(wire)
                except (ValueError, RecursionError):
                    body = None
                return response.status_code, body, wire
        except httpx.TimeoutException:
            raise ProviderError('provider_timeout', retryable=True) from None
        except httpx.ConnectError:
            raise ProviderError('connection_refused', retryable=True) from None
        except httpx.TransportError:
            raise ProviderError('transport_error', retryable=True) from None
        except UnicodeError:
            raise ProviderError('invalid_provider_json', retryable=True) from None

    def json_request(self, method, path, deadline, payload=None):
        status, body, _ = self.request(method, path, deadline, payload)
        if status != 200:
            raise http_error(status, body)
        if not isinstance(body, dict):
            raise ProviderError('invalid_provider_json', retryable=True)
        return body

    def model_tag(self, deadline):
        data = self.json_request('GET', '/api/tags', deadline)
        models = data.get('models')
        if not isinstance(models, list):
            raise ProviderError('metadata_unavailable')
        found = [m for m in models if isinstance(m,dict) and m.get('name',m.get('model')) == self.config.model]
        if len(found) != 1:
            raise ProviderError('model_missing')
        return found[0]

    def inspect(self, deadline):
        version = self.json_request('GET', '/api/version', deadline).get('version')
        if not isinstance(version, str) or version not in SUPPORTED_SERVER_VERSIONS:
            raise ProviderError('server_version_unsupported')
        tag = self.model_tag(deadline)
        info = self.json_request('POST', '/api/show', deadline, {'model':self.config.model, 'verbose':False})
        if info.get('remote_host') or info.get('remote_model'):
            raise ProviderError('remote_model_not_allowed')
        details, model_info = info.get('details', {}), info.get('model_info', {})
        if not isinstance(details,dict) or not isinstance(model_info,dict):
            raise ProviderError('metadata_unavailable')
        template = info.get('template')
        quantization = details.get('quantization_level')
        if not isinstance(template,str) or not template.strip() or not isinstance(quantization,str):
            raise ProviderError('metadata_unavailable')
        architecture = model_info.get('general.architecture',details.get('family'))
        context_length = model_info.get(f'{architecture}.context_length')
        if type(context_length) is not int or context_length < 512:
            raise ProviderError('context_capacity_unknown')
        modelfile = info.get('modelfile')
        weights = re.search(r'(?im)^FROM\s+.*sha256[-:]([a-f0-9]{64})\s*$', modelfile if isinstance(modelfile,str) else '')
        return {'provider':'ollama', 'server_version':version, 'model':self.config.model,
                'model_digest':digest(tag.get('digest')), 'weights_sha256':weights.group(1) if weights else None,
                'quantization':quantization, 'family':architecture, 'context_length':context_length,
                'chat_template':template, 'chat_template_sha256':text_hash(template),
                'license':info.get('license'), 'licenses':info.get('licenses'), 'parameters':info.get('parameters'),
                'reported_size_bytes':tag.get('size'), 'seed_supported':True,
                'schema_format_supported_by_version':True, 'truncate_false_supported_by_version':True,
                'capabilities_verified_by':'source-reviewed server version; live grading smoke recorded separately'}

    def pin(self):
        if self._pin is not None:
            return self._pin
        try:
            content = Path(self.config.pin_path).read_bytes().decode('utf-8')
            pin = strict_json(content)
            if not isinstance(pin,dict) or pin.get('provider') != 'ollama':
                raise ValueError()
            digest(pin['model_digest'])
        except (OSError, ValueError, KeyError):
            raise ProviderError('model_not_pinned') from None
        return pin

    def generate(self, value: GradingInput, *, deadline: float, retry_issues=()) -> ProviderResponse:
        metadata = {'provider':'ollama','model':self.config.model, 'request_settings':self.config.model_dump(exclude={'l1_path','l2_path','pin_path'})}
        raw, wire, sent, usage = None, None, False, Usage()
        try:
            value = GradingInput.model_validate_json(value.model_dump_json())
            prompts = self._prompts or PromptBundle.load(self.config)
            metadata.update(prompts.metadata())
            messages = prompts.messages(value, retry_issues)
            pin = self.pin()
            live = self.inspect(deadline)
            metadata.update(live)
            for key in ('server_version','model','model_digest','quantization','chat_template_sha256','context_length'):
                if pin.get(key) != live[key]:
                    raise ProviderError('provider_version_changed')
            if self.config.context_budget > live['context_length']:
                raise ProviderError('context_budget_exceeds_model')
            # Conservative byte-based rejection, not a reported tokenizer count.
            # Server truncate=false + shift=false remains the authoritative backstop.
            input_bound = sum(len(m['content'].encode('utf-8')) for m in messages) + len(live['chat_template'].encode('utf-8')) + 512
            metadata['input_token_upper_estimate'] = input_bound
            metadata['context_estimator'] = 'utf8_bytes_plus_template_and_512_v1_conservative'
            if input_bound + self.config.max_output_tokens > self.config.context_budget:
                raise ProviderError('context_budget_exceeded')
            options = {'temperature':self.config.temperature, 'num_predict':self.config.max_output_tokens,
                       'num_ctx':self.config.context_budget}
            if self.config.seed is not None and live['seed_supported']:
                options['seed'] = self.config.seed
            schema=response_schema(value,self.config.wire_schema_version)
            metadata['wire_schema_version']=self.config.wire_schema_version
            if self.config.wire_schema_version in ('source_quotes_v3','source_observation_first_v4'):
                from learnloop.providers.evidence_catalog import CATALOG_VERSION
                metadata['evidence_selection'] = CATALOG_VERSION
                metadata['evidence_choice_count'] = len(schema['$defs']['ScoredSuggestion']['properties']['evidence']['items']['enum'])
            observation_first = self.config.wire_schema_version == 'source_observation_first_v4'
            # Grammar property order affects generation, though JSON objects are
            # semantically unordered. Preserve that order in the new schema hash.
            if observation_first:
                metadata['wire_schema_hash_format'] = 'ordered_json_ascii_v1'
            metadata['wire_schema_sha256']=text_hash(json.dumps(schema,sort_keys=not observation_first,separators=(',',':')))
            payload = {'model':self.config.model, 'messages':messages, 'stream':False,
                       'format':schema, 'options':options,
                       'truncate':False, 'shift':False, 'keep_alive':0}
            sent = True
            status, body, wire = self.request('POST','/api/chat',deadline,payload)
            if isinstance(body,dict):
                usage = usage_from(body)
                message = body.get('message')
                if isinstance(message,dict) and isinstance(message.get('content'),str):
                    raw = message['content']
            if status != 200:
                raise http_error(status,body)
            if not isinstance(body,dict) or raw is None or body.get('done') is not True:
                raise ProviderError('invalid_provider_json', retryable=True)
            metadata['done_reason'] = body.get('done_reason')
            metadata['timing_ns'] = {key:body.get(key) for key in ('total_duration','load_duration','prompt_eval_duration','eval_duration')}
            if body.get('model') != self.config.model:
                raise ProviderError('response_model_mismatch')
            if body.get('done_reason') != 'stop':
                raise ProviderError('output_limit_or_incomplete')
            if usage.input_tokens is not None and usage.input_tokens + self.config.max_output_tokens > self.config.context_budget:
                raise ProviderError('context_exhausted')
            # Mutable tags cannot silently replace the weights during a call.
            after = self.model_tag(deadline)
            if digest(after.get('digest')) != live['model_digest']:
                raise ProviderError('provider_version_changed')
            return ProviderResponse(raw,usage,metadata,request_sent=True,wire_response=wire)
        except ProviderError as exc:
            return ProviderResponse(raw,usage,metadata,exc.code,exc.retryable,sent,wire)


def write_pin(provider: OllamaProvider, path: Path):
    metadata = provider.inspect(time.monotonic()+provider.config.timeout)
    content = json.dumps(metadata,ensure_ascii=False,sort_keys=True,indent=2)+'\n'
    if path.exists():
        if path.read_text() != content:
            raise ProviderError('pin_exists_different_version')
        return metadata, False
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as out:
        out.write(content)
    return metadata, True
