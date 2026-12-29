import os, re, json
os.environ.setdefault("HF_HOME", "/gpfs/projects/p32824/NOVO/models")
import numpy as np
from binoculars import Binoculars

AI_FILE = "/gpfs/projects/p32824/NOVO/data/test_texts/generated_proposals.md"
HUMAN_FILE = "/gpfs/projects/p32824/NOVO/data/test_texts/human-proposals-y1.json"
N_AI, N_HUMAN = 3, 3
THRESH = 0.854

# AI proposals: each one starts with a "## " heading
md = open(AI_FILE, encoding="utf-8").read()
ai_texts = [s.split("\n", 1)[1] for s in re.split(r"^## ", md, flags=re.M)[1:]][:N_AI]
ai_texts = [re.sub(r"[#*]", "", t) for t in ai_texts]          # drop markdown symbols

# Human proposals: the full_draft field
props = json.load(open(HUMAN_FILE, encoding="utf-8"))["proposals"]
human_texts = [p["full_draft"] for p in props if p.get("full_draft")][:N_HUMAN]

bino = Binoculars()
tok = bino.tokenizer

def score(text):
    ids = tok(text, add_special_tokens=False)["input_ids"]
    chunks = [tok.decode(ids[i:i + 500]) for i in range(0, len(ids), 500)]
    scores = [bino.compute_score(c) for c in chunks]
    return np.mean(scores), min(scores), len(chunks)

for label, texts in [("AI", ai_texts), ("HUMAN", human_texts)]:
    for i, t in enumerate(texts, 1):
        avg, low, n = score(t)
        verdict = "AI" if avg < THRESH else "human"
        print(f"{label} #{i}: average {avg:.3f} | lowest chunk {low:.3f} | {n} chunks -> {verdict}")

print(f"\nThreshold {THRESH}: below = AI. Expect AI rows below it, HUMAN rows around 0.9-1.05.")
