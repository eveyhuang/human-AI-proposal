import hashlib
import json
from pathlib import Path
import re
import unittest
from NOVO.prompt_templates import PromptManager
from NOVO.config import load_config
from NOVO.gemini_batch import uses_batch

ROOT=Path(__file__).resolve().parents[2]


class PromptCleanupTests(unittest.TestCase):
    def test_frozen_bundle_integrity_and_preserved_science_templates(self):
        root=ROOT/'prompts/novo/v9_cost_cleanup'
        manifest=json.loads((root/'prompt_manifest.json').read_text())
        for entry in manifest['templates'].values():
            if not entry.get('file'):continue
            self.assertEqual(hashlib.sha256((root/entry['file']).read_bytes()).hexdigest(),entry['sha256'])
        for filename in ['p03.txt','p05.txt','p10.txt']:
            self.assertEqual((root/filename).read_bytes(),(ROOT/'prompts/novo/v9'/filename).read_bytes())
        for pid in ['P01','P08']:
            filename=manifest['templates'][pid]['file']
            new=(root/filename).read_text();old=(ROOT/'prompts/novo/v9'/filename).read_text()
            self.assertEqual(set(re.findall(r'\{([A-Z][A-Z0-9_]*)\}',new)),set(re.findall(r'\{([A-Z][A-Z0-9_]*)\}',old)))
            marker='Return only JSON:' if pid=='P01' else 'Return JSON:'
            self.assertEqual(new.split(marker)[1],old.split(marker)[1])

    def test_compact_injection_preserves_exact_source_text(self):
        source=[{'section_id':'s','text':'  αβ "quoted".\n\nKeep spacing.  '}]
        payload={'PROPOSAL_SECTIONS_WITH_IDS':source,'COMPONENT_SCHEMA':{}}
        result=PromptManager(ROOT/'prompts/novo/v9_cost_cleanup').render('P05',payload)
        encoded=json.dumps(source,ensure_ascii=False,sort_keys=True,separators=(',',':'))
        self.assertIn(encoded,result['prompt'])
        self.assertEqual(json.loads(encoded),source)

    def test_defaults_route_independent_and_both_extractions_to_batch(self):
        cfg=load_config(ROOT/'configs/novo/defaults_v2.yaml')
        self.assertIn(Path(cfg['prompt_root']).name,{'v9_cost_cleanup','v9_study_format','v10_measurement_parts'})
        for task,condition,model in [('proposal','G-independent','gemini-4-carbon'),
                                     ('review','R-independent','gemini-4-carbon'),
                                     ('review','R-focus-diverse','gemini-4-carbon'),
                                     ('component_extraction','extract-components','gemini-3.8-flash'),
                                     ('review_extraction','extract-review-claims','gemini-3.8-flash')]:
            self.assertTrue(uses_batch(cfg,dict(task=task,condition=condition,model=model)))
        self.assertFalse(uses_batch(cfg,dict(task='proposal',condition='G-sequential-different',model='gemini-4-carbon')))


if __name__=='__main__':unittest.main()
