from dataclasses import dataclass
import json
import re
from pathlib import Path

from learnloop.domain.contracts import GradingInput, text_hash
from learnloop.providers.base import ProviderError


@dataclass(frozen=True)
class PromptBundle:
    l1: str
    l2: str
    version: str
    assembly: str = 'json_instructions_v1'

    @classmethod
    def load(cls, config):
        try:
            l1 = Path(config.l1_path).read_bytes().decode('utf-8')
            l2 = Path(config.l2_path).read_bytes().decode('utf-8')
        except (OSError, UnicodeError):
            raise ProviderError('prompts_missing') from None
        if not l1.strip() or not l2.strip() or config.prompt_version.startswith('pending'):
            raise ProviderError('prompts_missing')
        return cls(l1, l2, config.prompt_version, config.prompt_assembly)

    def messages(self, value: GradingInput, retry_issues=()):
        # No formatting/interpolation of essay as instructions, labels or ML output.
        safe = value.to_model_input()
        payload = {'instructions': self.l2,
                   'data': {'assignment': {'prompt': safe.assignment.prompt},
                            'rubric': [c.model_dump(mode='json') for c in value.criteria],
                            'text': safe.text}}
        if retry_issues:
            payload['previous_validation_issue_codes'] = list(retry_issues)
        system = self.l1
        if self.assembly in ('system_instructions_v2', 'source_layout_v3'):
            del payload['instructions']
            system += '\n\nTask instructions (L2):\n' + self.l2
        elif self.assembly != 'json_instructions_v1':
            raise ProviderError('unsupported_prompt_assembly')
        if self.assembly == 'source_layout_v3':
            # Derived only from the immutable essay. No scores, guesses about
            # paragraph roles, shortened snippets, IDs or external metadata.
            paragraphs = [p for p in re.split(r'\r?\n[ \t]*\r?\n', safe.text) if p.strip()]
            payload['data']['source_layout'] = {
                'version': 'blank_line_paragraphs_v1',
                'paragraph_count': len(paragraphs), 'paragraphs': paragraphs,
            }
            # Surface local observations before the global argument. This is a
            # versioned presentation choice; public input/output order is intact.
            order = {c: i for i, c in enumerate(
                ('evidence', 'language', 'structure', 'position', 'reasoning', 'independent_thinking'))}
            payload['data']['rubric'].sort(key=lambda c: order.get(c['criterion'], len(order)))
        return [{'role':'system','content': system},
                {'role':'user','content':json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':'))}]

    def metadata(self):
        return {'prompt_version': self.version, 'l1_sha256': text_hash(self.l1), 'l2_sha256': text_hash(self.l2),
                'assembly_version':self.assembly}
