"""Versioned prompt rendering. No SDK imports, network calls, or Python formatting."""
import hashlib
import json
import re
from pathlib import Path
from .workflow_policy import RETIRED_PROMPTS


class PromptError(ValueError):
    pass


def _hash(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


class PromptManager:
    def __init__(self, prompt_root=None):
        self.root = Path(prompt_root) if prompt_root else Path(__file__).resolve().parents[2] / 'prompts/novo/v1'
        self.manifest = json.loads((self.root / 'prompt_manifest.json').read_text())

    def render(self, prompt_id, payload, *, allow_human_form=False):
        if prompt_id in RETIRED_PROMPTS:
            raise PromptError(RETIRED_PROMPTS[prompt_id])
        entry = self.manifest['templates'].get(prompt_id)
        if not entry or entry['status'] == 'retired':
            raise PromptError(f'Inactive/unknown prompt: {prompt_id}')
        if entry['status'] == 'human_form' and not allow_human_form:
            raise PromptError('P14 is a human rating form, not an API task')
        entries = []
        if entry.get('base'):
            entries.append(self.manifest['templates'][entry['base']])
        entries.append(entry)
        templates = []
        for item in entries:
            path = (self.root / item['file']).resolve()
            if path.parent != self.root.resolve():
                raise PromptError('Prompt path escapes prompt root')
            template = path.read_text()
            if _hash(template) != item['sha256']:
                raise PromptError(f'Prompt changed without versioned manifest: {item["file"]}')
            templates.append(template)
        template = '\n'.join(templates)
        required = set(re.findall(r'\{([A-Z][A-Z0-9_]*)\}', template))
        missing = required - payload.keys()
        if missing:
            raise PromptError(f'Missing prompt variables: {sorted(missing)}')
        def substitute(match):
            value = payload[match[1]]
            if isinstance(value,str): return value
            if self.manifest.get('json_serialization')=='compact_v1':
                return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))
            return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)
        rendered = re.sub(r'\{([A-Z][A-Z0-9_]*)\}', substitute, template)
        return {'prompt_id':prompt_id, 'prompt_version':entry['version'], 'prompt':rendered,
                'text':rendered, 'template_hash':_hash(template), 'prompt_hash':_hash(rendered),
                'references':sorted(set(url for item in entries for url in item.get('references',[])))}


def render(prompt_id, payload, prompt_root=None, **kwargs):
    return PromptManager(prompt_root).render(prompt_id, payload, **kwargs)
