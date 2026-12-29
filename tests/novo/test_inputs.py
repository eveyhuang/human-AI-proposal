import copy
import json
from pathlib import Path
import tempfile
import unittest
from NOVO.config import load_config, validate_config
from NOVO.novo_contracts import ContractError, MODELS, PROPOSAL_CONDITIONS, REVIEW_CONDITIONS
from NOVO.provenance import canonical_hash, write_json
from NOVO.paths import PathPolicyError, output_path
from NOVO.novo_ingest import ingest
from NOVO.review_focus import assign_focus_panels
from NOVO.build_persona_cards import sanitize_persona


def packet(cid):
    text='Scope research. Any scientific study. Scientific narrative. Limit 100 words. Assess validity.'
    return {'call_id':cid,'checked':True,'scientific_scope':'research','permitted_project_types':['research'],'language':'en',
            'required_sections':[{'section_id':'science','heading':'Science'}],'length_limits':{'words':100},
            'evaluation_criteria':[{'criterion_id':'validity'}],'score_scale':{'checked':True,'allowed_values':[1,2,3],'favorable_direction':'higher'},
            'source_sections':[{'section_id':'source','text':text}],
            'evidence':{key:[{'section_id':'source','quote':text}] for key in ['scientific_scope','permitted_project_types','required_sections','length_limits','evaluation_criteria']}}


def proposal(pid,cid,reviewers=2,multiversion=False):
    groups=[]
    for j in range(reviewers):
        versions=[{'review_id':f'{pid}-{j}-{v}','proposal_id':pid,'reviewer_id':f'r{j}', 'activity_type':'Assessment','activity_status':'Complete','assessment_score':'2','assessor_comment':'A specific scientific observation.'} for v in range(2 if j==0 and multiversion else 1)]
        groups.append({'reviewer_id':f'r{j}','assessments':versions})
    return {'_id':pid,'call_id':cid,'proposal_text':'Scientific main text.','proposal_brief':'Summary.','reviews':groups,
            'recommendation':[{'reviewer_id':'decision','recommendations':[{'review_id':f'd-{pid}','activity_type':'Recommendation','comment':'Administrative decision.'}]}]}


class InputsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        for d in ['src/NOVO','notebooks-NOVO','data/NOVO-data/selected','configs/novo']: (self.root/d).mkdir(parents=True)
        self.config={'schema_version':'novo_run_v1','study':'NOVO','phase':'development','project_root':str(self.root),
          'models':list(MODELS),'proposal_conditions':list(PROPOSAL_CONDITIONS),'review_conditions':list(REVIEW_CONDITIONS),
          'source_root':'data/NOVO-data/selected','prepared_root':'data/NOVO-data/prepared'}
        docs=[{'call':{'call_id':'c1'},'proposals':[proposal('p1','c1',2,True),proposal('p2','c1',3)]},
              {'call':{'call_id':'c2'},'proposals':[proposal('p3','c2',2)]}]
        for i,d in enumerate(docs): (self.root/'data/NOVO-data/selected'/f'{i}.json').write_text(json.dumps(d))

    def test_conservation_and_fail_closed(self):
        out=ingest(self.config)
        self.assertEqual(out['counts']['calls'],2);self.assertEqual(out['counts']['proposals'],3)
        self.assertEqual(out['counts']['assessment_groups'],7);self.assertEqual(out['counts']['assessment_versions'],8)
        self.assertEqual(out['counts']['recommendation_records'],3)
        self.assertEqual(out['counts']['scientifically_eligible_proposals'],0)
        self.assertIsNone(out['records']['calls'][0]['N_c'])
        self.assertEqual(ingest(self.config)['identity_hash'],out['identity_hash'])

    def test_policy_separates_versions_and_variable_panels(self):
        self.config.update({'eligibility_policy':{'stage_policy_id':'stage-v1','scientific_proposals':{'p1':True,'p2':True,'p3':True},
           'substantive_assessments':{f'p{p}-{r}-0':True for p in range(1,4) for r in range(3)}},
           'call_packet_manifest':{'c1':packet('c1'),'c2':packet('c2')}})
        out=ingest(self.config)
        self.assertEqual([r['N_c'] for r in out['records']['calls']],[2,1])
        self.assertEqual([r['R_ci_text'] for r in out['records']['review_panels']],[1,3,2])
        self.assertIn('assessment_version_chronology_unresolved',out['warnings'])
        # Genuine identical comments are retained, not scientific exclusions.
        self.assertTrue(out['records']['proposals'][1]['historical_duplicate_comment_flag'])
        self.assertTrue(out['records']['proposals'][1]['review_text_eligible'])

    def test_no_overwrite_on_new_policy(self):
        self.config['analysis_version']='fixed';ingest(self.config)
        self.config['eligibility_policy']={'stage_policy_id':'new'}
        with self.assertRaises(FileExistsError): ingest(self.config)

    def test_exact_models_and_output_boundaries(self):
        cfg=dict(self.config);cfg['models']=['gpt',*MODELS[1:]]
        self.assertFalse(validate_config(cfg)['valid'])
        with self.assertRaises(PathPolicyError): output_path(self.root,'generated','../../../results/bad')
        cfg=dict(self.config);cfg['output_root']='results'
        self.assertFalse(validate_config(cfg)['valid'])
        path=self.root/'configs/novo/test.yaml';path.write_text(json.dumps(self.config))
        loaded=load_config(path)
        self.assertEqual(loaded['project_root'],str(self.root.resolve()))
        self.assertFalse(validate_config(loaded,'live')['valid'])

    def test_focus_balanced_identical_assignment(self):
        targets=[{'proposal_uid':'p1','R_ci':3},{'proposal_uid':'p2','R_ci':2}]
        a=assign_focus_panels(targets,['novelty','feasibility','reproducibility'],seed=41)
        self.assertEqual(a,assign_focus_panels(targets,['novelty','feasibility','reproducibility'],seed=41))
        self.assertEqual(len(a),5);self.assertEqual(len({r['focus_id'] for r in a[:3]}),3)
        with self.assertRaises(ContractError): assign_focus_panels(targets,['novelty'],seed=41)

    def test_persona_sanitizes_and_checks_dates(self):
        p={'persona_id':'x','checked':True,'knowledge_cutoff':'2020-01-01','domains':['biology'],
           'submitted_title':'SECRET','funded':True,'publications':[{'source_id':'doi:x','date':'2019-01-01','supported_expertise':['biology'],'title':'Prior work','private_name':'SECRET'}]}
        result=sanitize_persona(p,call_deadline='2021-01-01')
        self.assertNotIn('SECRET',json.dumps(result))
        p['publications'][0]['date']='2022-01-01'
        with self.assertRaises(ContractError): sanitize_persona(p,call_deadline='2021-01-01')


if __name__=='__main__':unittest.main()
