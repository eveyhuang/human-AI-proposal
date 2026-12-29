import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from NCEMS.recovery_sources import scheduled_jobs,measurements
from NOVO.artifacts import file_digest


class Store:
    def __init__(self,path,jobs,run='parent'):
        self.run_dir=path;self.run_id=run;self._jobs=jobs
    def jobs(self):return self._jobs
    def selected_outputs(self):return {j['job_id']:{} for j in self._jobs if j['status']=='succeeded'}
    def status(self):return {'complete':True}
    def close(self):pass


class RecoverySourceTests(unittest.TestCase):
    def test_recovery_replaces_slots_without_replacing_successes_or_humans(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);parent=root/'parent';parent.mkdir();(parent/'run_manifest.json').write_text('{}')
            recovered=root/'recovered';recovered.mkdir()
            common={'task':'proposal','model':'gemini-4-carbon','condition':'G-sequential-different','replicate_id':1,'target_id':None}
            old=[dict(common,job_id='old'+str(i),slot_index=i,status='failed_terminal' if i==1 else 'blocked_dependency') for i in (1,2)]
            new=[dict(common,job_id='new'+str(i),slot_index=i,status='succeeded') for i in (1,2)]
            provenance={'parent_run':'parent','parent_manifest_sha256':file_digest(parent/'run_manifest.json'),
                'slots':[{'original_job_id':o['job_id'],'recovery_job_id':n['job_id']} for o,n in zip(old,new)]}
            (recovered/'recovery_provenance.json').write_text(json.dumps(provenance))
            original=Store(parent,old);replacement=Store(recovered,new,'recovered')
            config={'generated_root':str(root),'analysis':{'recovery_runs':['recovered']}}
            with patch('NCEMS.recovery_sources.open_run',return_value=replacement):
                jobs=scheduled_jobs(original,config)
                self.assertEqual(len(jobs),2);self.assertEqual([j['job_id'] for j in jobs],['new1','new2'])
                self.assertEqual([j['status'] for j in old],['failed_terminal','blocked_dependency'])
                with patch('NCEMS.cli.collected_measurements',side_effect=lambda store,stage:[{'source_uid':'human'}] if store is original else [{'source_uid':'new1'},{'source_uid':'new2'}]):
                    rows=measurements(original,'P05',config)
                    self.assertEqual([r['source_uid'] for r in rows],['human','new1','new2'])
                    self.assertEqual(rows[1]['original_slot_job_id'],'old1')
                old[0]['status']='succeeded'
                with self.assertRaisesRegex(ValueError,'already successful'):scheduled_jobs(original,config)
                old[0]['status']='failed_terminal';new[1]['slot_index']=1
                with self.assertRaisesRegex(ValueError,'logical condition'):scheduled_jobs(original,config)
