"""Complete token coverage, one-contribution overlap pooling and versioned cache keys.

The caller supplies an encoder returning one vector per content token. A production
encoder must remove special-token positions and pin its own model/tokenizer revision.
No fallback mock/random embeddings are used for scientific analysis.
"""
from __future__ import annotations
import hashlib
import json
import math
from dataclasses import dataclass
from typing import Callable, Sequence

@dataclass(frozen=True)
class Chunk:
    start: int
    end: int
    assigned_start: int
    token_ids: tuple[int, ...]


def token_chunks(token_ids: Sequence[int], content_tokens=448, overlap=64) -> list[Chunk]:
    if content_tokens <= 0 or not 0 <= overlap < content_tokens:
        raise ValueError('Require 0 <= overlap < positive content_tokens')
    chunks, assigned_end = [], 0
    for start in range(0, len(token_ids), content_tokens-overlap):
        end = min(start + content_tokens, len(token_ids))
        chunks.append(Chunk(start, end, max(start, assigned_end), tuple(token_ids[start:end])))
        assigned_end = end
        if end == len(token_ids):
            break
    return chunks


def embed_tokens(token_ids: Sequence[int], encode_chunk: Callable, *, content_tokens=448, overlap=64) -> dict:
    chunks = token_chunks(token_ids, content_tokens, overlap)
    if not chunks:
        return {'vector': None, 'token_count': 0, 'chunks': [], 'status': 'empty'}
    total, count, trace = None, 0, []
    for chunk in chunks:
        rows = encode_chunk(list(chunk.token_ids))
        if len(rows) != len(chunk.token_ids):
            raise ValueError('Encoder must return exactly one vector per content token')
        dimension = len(rows[0])
        if not dimension or any(len(row) != dimension for row in rows):
            raise ValueError('Invalid encoder vector dimensions')
        if total is None:
            total = [0.0] * dimension
        if len(total) != dimension:
            raise ValueError('Encoder dimension changed between chunks')
        for row in rows[chunk.assigned_start-chunk.start:]:
            if any(not math.isfinite(float(v)) for v in row):
                raise ValueError('Nonfinite embedding')
            total = [a+float(b) for a,b in zip(total,row)]
            count += 1
        trace.append({'start':chunk.start, 'end':chunk.end, 'assigned_start':chunk.assigned_start,
                      'assigned_count':chunk.end-chunk.assigned_start})
    if count != len(token_ids):
        raise ValueError('Source token coverage is not exact')
    norm = math.sqrt(sum(v*v for v in total))
    if norm == 0:
        raise ValueError('Zero embedding cannot be unit normalized')
    return {'vector':[v/norm for v in total], 'token_count':count, 'chunks':trace, 'status':'complete'}


def embedding_cache_key(text: str, *, encoder_revision: str, tokenizer_revision: str,
                        representation: str, extraction_version: str, component: str,
                        content_tokens=448, overlap=64, special_token_policy='content_only',
                        pooling='assigned_token_weighted_mean_l2') -> str:
    if not encoder_revision or not tokenizer_revision:
        raise ValueError('Pinned encoder and tokenizer revisions required')
    record = dict(text=text, encoder_revision=encoder_revision,tokenizer_revision=tokenizer_revision,
                  representation=representation,extraction_version=extraction_version, component=component,
                  content_tokens=content_tokens,overlap=overlap,special_token_policy=special_token_policy,pooling=pooling)
    return hashlib.sha256(json.dumps(record,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
