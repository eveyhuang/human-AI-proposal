"""Deterministic races at the immutable artifact publication boundary."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from NOVO.artifacts import atomic_json, file_digest


class ArtifactRaceTests(unittest.TestCase):
    def race(self, path, values):
        link = os.link
        barrier = threading.Barrier(2)
        def publish(source, destination):
            barrier.wait(timeout=5)
            return link(source, destination)
        def write(value):
            try:
                return ('ok', atomic_json(path, value))
            except FileExistsError:
                return ('collision', None)
        with patch('NOVO.artifacts.os.link', side_effect=publish):
            with ThreadPoolExecutor(max_workers=2) as pool:
                return list(pool.map(write, values))

    def test_distinct_racing_writers_never_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'manifest.json'
            values=[{'run_id':'first'}, {'run_id':'second'}]
            results=self.race(path,values)
            self.assertEqual(sorted(r[0] for r in results),['collision','ok'])
            winner=next(i for i,r in enumerate(results) if r[0]=='ok')
            self.assertEqual(json.loads(path.read_text()),values[winner])
            self.assertEqual(file_digest(path),results[winner][1])
            self.assertEqual(list(Path(folder).glob('.pending-*')),[])

    def test_identical_racing_writers_are_idempotent(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'manifest.json'
            results=self.race(path,[{'run_id':'same'}]*2)
            self.assertEqual(results[0],results[1]);self.assertEqual(results[0][0],'ok')
            self.assertEqual(file_digest(path),results[0][1])
            atomic_json(path,{'run_id':'derived-update'},overwrite=True)
            self.assertEqual(json.loads(path.read_text()),{'run_id':'derived-update'})
            with self.assertRaises(FileExistsError):atomic_json(path,{'run_id':'overwrite-denied'})


if __name__=='__main__':unittest.main()
