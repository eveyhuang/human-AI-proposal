#!/usr/bin/env python3
"""Embed an explicit existing scientific-representation manifest in a new branch.

This local command does not generate proposals, reviews, P05 or P10. Input is
JSON/JSONL representation records with immutable source_sections and verification
metadata (or an embedding-ready manifest containing a representations array).
"""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))

from NOVO.provenance import read_records,write_json
from NOVO.measurement_pipeline import embed_records
from study_embeddings.factory import create_encoder


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True)
    parser.add_argument('--encoder',required=True,choices=['biolinkbert','specter2'])
    parser.add_argument('--encoder-config',required=True,help='JSON specification with model/tokenizer/adapter revisions')
    parser.add_argument('--output-dir',required=True,help='New directory within data/NOVO-data/prepared')
    args=parser.parse_args(argv)
    def resolve(value):
        p=Path(value)
        return (p if p.is_absolute() else ROOT/p).resolve()
    destination=resolve(args.output_dir)
    destination.relative_to((ROOT/'data/NOVO-data/prepared').resolve())
    spec=json.loads(resolve(args.encoder_config).read_text())
    if spec.get('encoder_key',args.encoder)!=args.encoder:raise ValueError('Encoder selector disagrees with specification')
    spec['encoder_key']=args.encoder
    records=read_records(resolve(args.input))
    if isinstance(records,dict):records=records.get('representations',records.get('records'))
    if not isinstance(records,list):raise ValueError('Representation array required; no implicit discovery of latest artifacts')
    encoder=create_encoder(spec,local_files_only=True)
    manifest=destination/'embedding_manifest.json'
    if manifest.exists():raise ValueError('Use a new analysis branch destination; existing manifest is immutable')
    report=embed_records(records,encoder,destination/'cache',content_tokens=spec.get('content_tokens',448),
        overlap=spec.get('overlap',64),manifest_path=manifest,require_scientific_validation=False)
    write_json(destination/'encoder_spec.json',spec)
    print(json.dumps({'output':str(manifest),'encoder':args.encoder,'records':len(report['records']),
                      'blocked':report['blocked'],'scientific_audit_required':False},indent=2))
    return 0 if not report['blocked'] else 2


if __name__=='__main__':raise SystemExit(main())
