"""Step 1 of the Liang et al. distributional method (as used in Qian et al., PNAS 2026):
build the AI reference corpus by having an LLM rewrite pre-ChatGPT human texts.

- Human reference: proposals submitted before Dec 2022 (pre-ChatGPT), random sample.
- AI reference: the SAME texts rewritten by an LLM run locally on Quest (no data leaves Quest).
  Qian et al. used GPT-3.5-turbo and replicated with Claude, Gemini and Llama; we use an open model.

Usage (GPU job):
  python liang_rewrite.py --dry-run          # check data, no model
  python liang_rewrite.py                    # rewrite and save liang_reference.csv
"""
import os
os.environ.setdefault("HF_HOME", "/gpfs/projects/p32824/NOVO/models")

import argparse
import pandas as pd

DATA = "/gpfs/projects/p32824/NOVO/data"
PROPOSALS_CSV = f"{DATA}/proposals_included.csv"
OUT = f"{DATA}/liang_reference.csv"
CUTOFF = "2022-12-01"   # ChatGPT was released Nov 30, 2022

PROMPT = ("Revise the following research proposal text to improve its clarity, flow and style. "
          "Keep the scientific content the same. Return only the revised text.\n\n{text}")


def load_reference(text_col, n, seed, min_chars):
    df = pd.read_csv(PROPOSALS_CSV, low_memory=False)
    df = df[df[text_col].notna()].copy()
    df[text_col] = df[text_col].astype(str).str.strip()
    df = df[df[text_col].str.len() >= min_chars]
    dates = pd.to_datetime(df["Application date"], errors="coerce", utc=True)
    pre = df[dates < pd.Timestamp(CUTOFF, tz="UTC")]
    return pre.sample(n=min(n, len(pre)), random_state=seed)[["_id", text_col]].rename(
        columns={text_col: "human_text"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text-col", default="proposal_brief",
                    help="column to use (Qian et al. used abstracts; proposal_brief is the closest match)")
    ap.add_argument("--n", type=int, default=800, help="number of pre-Dec-2022 texts to rewrite")
    ap.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct")
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--min-chars", type=int, default=300)
    ap.add_argument("--max-chars", type=int, default=6000, help="truncate very long inputs")
    ap.add_argument("--out", default=OUT, help="where to save the human/AI pairs")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    ref = load_reference(args.text_col, args.n, args.seed, args.min_chars)
    ref["human_text"] = ref["human_text"].str.slice(0, args.max_chars)
    lens = ref["human_text"].str.len()
    print(f"Reference texts ({args.text_col}, submitted before {CUTOFF}): {len(ref)}")
    print(f"Length in characters: median {int(lens.median())}, min {lens.min()}, max {lens.max()}")
    print("Example:", repr(ref["human_text"].iloc[0][:300]))
    if args.dry_run:
        return

    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    tok = AutoTokenizer.from_pretrained(args.model)
    tok.padding_side = "left"
    if tok.pad_token is None:            # e.g. Llama has no pad token
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(args.model, torch_dtype=torch.bfloat16, device_map="cuda")
    model.eval()

    texts = ref["human_text"].tolist()
    outputs = []
    for i in range(0, len(texts), args.batch):
        batch = texts[i:i + args.batch]
        prompts = [tok.apply_chat_template([{"role": "user", "content": PROMPT.format(text=t)}],
                                           tokenize=False, add_generation_prompt=True) for t in batch]
        enc = tok(prompts, return_tensors="pt", padding=True).to("cuda")
        max_new = min(2048, int(enc["input_ids"].shape[1] * 1.5) + 64)
        with torch.no_grad():
            gen = model.generate(**enc, max_new_tokens=max_new, do_sample=True,
                                 temperature=0.7, top_p=0.8, pad_token_id=tok.pad_token_id)
        outputs += [tok.decode(g[enc["input_ids"].shape[1]:], skip_special_tokens=True).strip() for g in gen]
        print(f"  rewritten {min(i + args.batch, len(texts))}/{len(texts)}", flush=True)

    ref["ai_text"] = outputs
    ref["rewrite_model"] = args.model
    ref["text_col"] = args.text_col
    ref.to_csv(args.out, index=False)
    print(f"Saved {len(ref)} human/AI pairs to {args.out}")


if __name__ == "__main__":
    main()
