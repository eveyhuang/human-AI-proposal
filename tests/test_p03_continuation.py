import sys,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/novo'))
from resume_p03_chains import import_seed
import resume_p03_chains as continuation
from NOVO.job_store import JobStore


def job(jid,parents=()):
    return {'job_id':jid,'task':'proposal','call_id':'1','condition':'G-sequential-different','model':'gemini-4-carbon',
            'slot_index':len(parents)+1,'replicate_id':1,'dependencies':list(parents),'request':{'model':'gemini-4-carbon'}}


class ContinuationTests(unittest.TestCase):
    def test_user_pause_prevents_coordinator_launch(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)
            with patch.object(continuation,'OUT',out), patch.object(continuation.subprocess,'Popen') as launch:
                (out/'stop').write_text('paused')
                with self.assertRaisesRegex(ValueError,'paused/stopped'):continuation.start()
                (out/'stop').unlink()
                (out/'generation_pause.json').write_text('{"paused":true}')
                with self.assertRaisesRegex(ValueError,'paused/stopped'):continuation.start()
                launch.assert_not_called()

    def test_import_alias_unblocks_without_new_api_budget(self):
        with tempfile.TemporaryDirectory() as d:
            source=JobStore(Path(d)/'source');dest=JobStore(Path(d)/'dest')
            try:
                source.add_jobs([job('replacement')]);a=source.claim('replacement',{'model':'gemini-4-carbon'},owner='original',reserve_tokens=10)
                response={'raw_response':'saved original','usage':{'total_tokens':7}}
                source.record_response(a['attempt_id'],response);source.succeed(a['attempt_id'],{'title':'Source','sections':[{'text':'unchanged'}]},response)
                dest.add_jobs([job('original_slot'),job('next',['original_slot'])])
                before=source.connection.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]
                with dest.coordinator_lock():
                    import_seed(dest,'original_slot',source,'replacement')
                    import_seed(dest,'original_slot',source,'replacement')
                    dest.refresh_ready()
                self.assertEqual(dest.get_job('next')['status'],'ready')
                self.assertEqual(dest.selected_outputs(['original_slot'])['original_slot'],source.selected_outputs()['replacement'])
                self.assertEqual(dest.connection.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],1)
                self.assertEqual(dest.connection.execute('SELECT COUNT(*) FROM budget_reservations').fetchone()[0],0)
                self.assertIsNone(dest.connection.execute('SELECT dispatched_at FROM attempts').fetchone()[0])
                self.assertEqual(source.connection.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],before)
            finally:source.close();dest.close()

    def test_unaccepted_seed_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            source=JobStore(Path(d)/'source');dest=JobStore(Path(d)/'dest')
            try:
                source.add_jobs([job('failed')]);dest.add_jobs([job('slot')])
                with self.assertRaises(ValueError):import_seed(dest,'slot',source,'failed')
                self.assertIsNone(dest.get_job('slot')['selected_attempt'])
            finally:source.close();dest.close()

    def test_replacement_preserves_failed_attempt_and_unblocks_child(self):
        with tempfile.TemporaryDirectory() as d:
            source=JobStore(Path(d)/'replacement');dest=JobStore(Path(d)/'original')
            try:
                dest.add_jobs([job('slot'),job('next',['slot'])])
                old=dest.claim('slot',{'model':'gemini-4-carbon'},owner='original')
                dest.fail(old['attempt_id'],'TechnicalResponseError','Truncated output')
                dest.refresh_ready()
                self.assertEqual(dest.get_job('next')['status'],'blocked_dependency')
                source.add_jobs([job('slot')])
                new=source.claim('slot',{'model':'gemini-4-carbon'},owner='replacement')
                response={'raw_response':'complete replacement'}
                source.record_response(new['attempt_id'],response)
                source.succeed(new['attempt_id'],{'title':'Replacement'},response)
                import_seed(dest,'slot',source,'slot');dest.refresh_ready()
                self.assertEqual(dest.get_attempt(old['attempt_id'])['status'],'failed_terminal')
                self.assertEqual(dest.get_job('next')['status'],'ready')
                self.assertEqual(dest.selected_outputs()['slot']['title'],'Replacement')
                self.assertEqual(dest.connection.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],2)
            finally:source.close();dest.close()

if __name__=='__main__':unittest.main()
