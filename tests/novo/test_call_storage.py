"""Call-first paths and narrowly scoped storage-only compatibility receipts."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from NOVO.cli import _run_path, _scheduled_call, _storage_migration_compatible
from NOVO.artifacts import file_digest


class CallStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.base = self.root / 'data/NOVO-data/generated'
        self.patch = patch('NOVO.cli.find_project_root', return_value=self.root)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_new_runs_are_call_first(self):
        self.assertEqual(_run_path('trial',call_id='123'), self.base/'123/trial/runtime')
        self.assertEqual(_run_path('p05',call_id='123',trial_id='trial'), self.base/'123/trial/measurements/p05')
        with self.assertRaises(ValueError): _run_path('../outside')
        with self.assertRaises(ValueError): _run_path('trial',call_id='../outside')
        with self.assertRaises(ValueError): _scheduled_call([{'call_id':'1'},{'call_id':'2'}])

    def test_old_id_resolves_moved_run_and_ambiguous_ids_fail(self):
        p=self.base/'123/readable_trial/runtime';p.mkdir(parents=True)
        (p/'run_manifest.json').write_text(json.dumps({'run_id':'original_id'}))
        self.assertEqual(_run_path('original_id'),p)
        self.assertEqual(_run_path('123/readable_trial'),p)
        other=self.base/'456/readable_trial/runtime';other.mkdir(parents=True)
        (other/'run_manifest.json').write_text(json.dumps({'run_id':'original_id'}))
        with self.assertRaises(ValueError): _run_path('original_id')
        self.assertEqual(_run_path('original_id',call_id='123'),p)

    def test_receipt_cannot_waive_scientific_code_or_manifest_changes(self):
        p=self.base/'123/trial/runtime';p.mkdir(parents=True)
        old={'src/NOVO/cli.py':'old-cli','src/NOVO/runner.py':'unchanged'}
        manifest={'implementation_hashes':old}
        (p/'run_manifest.json').write_text(json.dumps(manifest))
        store=SimpleNamespace(run_dir=p,manifest=manifest)
        current={**old,'src/NOVO/cli.py':'new-cli'}
        receipt={'schema_version':'novo_storage_migration_v1',
                 'manifest_sha256':file_digest(p/'run_manifest.json'),
                 'code_compatibility':{'src/NOVO/cli.py':{'from':'old-cli','to':'new-cli'}}}
        (p/'storage_migration.json').write_text(json.dumps(receipt))
        self.assertTrue(_storage_migration_compatible(store,current))
        self.assertFalse(_storage_migration_compatible(store,{**current,'src/NOVO/runner.py':'changed'}))
        (p/'run_manifest.json').write_text('{}')
        self.assertFalse(_storage_migration_compatible(store,current))
