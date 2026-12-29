"""Step-by-step verification of the Binoculars scoring.

Each check isolates one possible mistake:
  1. Extraction     -> prints the exact text being scored
  2. Our chunking   -> compares our chunk scores with Binoculars' own built-in scoring (no custom code)
  3. The math       -> shows the two parts of the score (perplexity and cross-perplexity) separately
  4. Controls       -> known-AI texts scored in the same job, including one on the SAME topic
"""
import os, re, json
os.environ.setdefault("HF_HOME", "/gpfs/projects/p32824/NOVO/models")
import numpy as np
from binoculars import Binoculars

AI_FILE = "/gpfs/projects/p32824/NOVO/data/test_texts/generated_proposals.md"
HUMAN_FILE = "/gpfs/projects/p32824/NOVO/data/test_texts/human-proposals-y1.json"

md = open(AI_FILE, encoding="utf-8").read()
ai_text = re.sub(r"[#*]", "", re.split(r"^## ", md, flags=re.M)[1].split("\n", 1)[1])
props = json.load(open(HUMAN_FILE, encoding="utf-8"))["proposals"]
human_text = [p["full_draft"] for p in props if p.get("full_draft")][0]

# Controls written by an AI assistant for this test (known AI text).
CONTROL_GENERIC = (
    "This project aims to develop a comprehensive framework for understanding the molecular "
    "mechanisms underlying insulin resistance in skeletal muscle. Despite significant advances "
    "in the field, the precise signaling pathways that link chronic inflammation to impaired "
    "glucose uptake remain poorly understood. To address this gap, we will employ a "
    "multidisciplinary approach that integrates single-cell transcriptomics, proteomics, and "
    "advanced imaging techniques. The expected outcomes of this research include novel insights "
    "into disease pathogenesis and the identification of promising targets for intervention."
)
CONTROL_SAME_TOPIC = (
    "Intestinal organoids have become a powerful tool for studying how the human gut develops and "
    "renews itself. However, current organoid cultures rely on simple gel droplets that do not "
    "capture the mechanical properties of real tissue. In this project, we will develop a new type "
    "of hydrogel whose stiffness and ability to relax over time can be precisely controlled. By "
    "combining this material with a small fluidic device, we will be able to grow organoids with an "
    "open lumen and expose them to realistic chemical gradients. We will then use live imaging and "
    "single-cell sequencing to understand how mechanical signals and nutrients work together to "
    "guide stem cells as they form crypts and villi. Ultimately, this work will improve organoid "
    "models and help researchers better understand intestinal health and disease."
)

bino = Binoculars()
tok = bino.tokenizer
print("\nThreshold:", getattr(bino, "threshold", "?"), "(below = AI)\n")

def parts(text):
    """Perplexity and cross-perplexity separately, using Binoculars' own internals if available."""
    try:
        from binoculars.metrics import perplexity, entropy
        enc = bino._tokenize([text])
        obs, perf = bino._get_logits(enc)
        ppl = perplexity(enc, perf)
        xppl = entropy(obs.to(perf.device), perf, enc.to(perf.device), tok.pad_token_id)
        return float(np.ravel(ppl)[0]), float(np.ravel(xppl)[0])
    except Exception as e:
        return f"unavailable ({type(e).__name__})", ""

def report(name, text):
    ids = tok(text, add_special_tokens=False)["input_ids"]
    print("=" * 78)
    print(f"{name}: {len(text)} chars, {len(ids)} tokens")
    print("  Starts:", repr(text[:200]))
    # (2a) Binoculars' own scoring: no chunking code of ours; it reads the first 512 tokens
    builtin = bino.compute_score(text)
    print(f"  Built-in score (first 512 tokens): {builtin:.3f} -> {bino.predict(text)}")
    # (2b) Our chunking
    chunks = [tok.decode(ids[i:i + 500]) for i in range(0, len(ids), 500)]
    scores = [bino.compute_score(c) for c in chunks]
    print(f"  Our chunk scores: {[round(s, 3) for s in scores]}")
    print(f"  Our average: {np.mean(scores):.3f}")
    # (3) The two parts of the score for the first chunk
    p, x = parts(chunks[0])
    if isinstance(p, float):
        print(f"  First chunk: perplexity part {p:.3f} / cross-perplexity part {x:.3f} = {p / x:.3f}")
    else:
        print(f"  First chunk parts: {p}")

report("CONTROL A: generic AI text (expect LOW, ~0.77)", CONTROL_GENERIC)
report("CONTROL B: AI text on the SAME topic as AI proposal #1 (expect LOW)", CONTROL_SAME_TOPIC)
report("AI PROPOSAL #1 (from generated_proposals.md)", ai_text)
report("HUMAN PROPOSAL #1 (from human-proposals-y1.json)", human_text)
