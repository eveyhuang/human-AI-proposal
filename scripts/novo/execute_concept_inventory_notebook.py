"""Create and execute NOVO's concept inventory notebook with local IPython."""
import base64
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "notebooks-NOVO/08_proposal_concept_inventory.ipynb"
CELLS = [
    ("markdown", """# NOVO proposal-concept and component-profile inventory

This post-hoc analysis ports NCEMS's complete-linkage inventory to the 56 bulk NOVO calls. Each proposal contributes one P05 scientific abstract and one profile for each available component. A cluster uses an explicit cosine-similarity cutoff for every pair of members. These are operational groups of texts. Counting scientifically verified ideas would require checking the substantive equivalence of the proposals.

The main comparison matches proposal counts within calls and gives every call equal weight. The pooled comparison defines clusters across calls and then counts them in the same matched panels. Full-pool counts describe all available outputs. Both encoders read the same texts and use identical matched panels. All calculations use saved embeddings locally."""),
    ("code", """from pathlib import Path
import sys
import pandas as pd
from IPython.display import Image, display

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "src/NOVO").exists())
sys.path.insert(0, str(ROOT / "src"))
from NOVO.concept_inventory import build, ENCODERS, GROUPS, LABELS, VIEWS

OUT = build(ROOT)
availability = pd.read_csv(OUT / "availability.csv")
display(availability.query("encoder == 'biolinkbert'").pivot(index="view", columns="group", values="profiles")
        .reindex(index=VIEWS, columns=GROUPS).set_axis(LABELS, axis=1))
"""),
    ("markdown", """## Within-call counts and threshold sensitivity

The standard comparison uses the 49 calls with at least two eligible profiles in all four groups. The matched size is the smallest available group in each call and view. Human proposals come from the persona-linked set when persona is in the comparison. For counts, sample all groups without replacement as necessary, then average 200 matched draws. For the threshold graphs, report groups per 100 matched proposals separately by call before averaging, so large calls carry the same weight as small calls.

The two-source comparisons retain all 56 calls for independent and persona, the 49 supported sequential calls, and the 12 sequential calls with complete chains as a check. The cutoffs of 0.900, 0.925, 0.950 and 0.975 are illustrative, and each encoder has its own similarity scale."""),
    ("code", """from NOVO.concept_inventory_figures import render

figures = render(OUT)
thresholds = pd.read_csv(OUT / "call_threshold_summary.csv")
names = dict(zip(GROUPS, LABELS))
selected = thresholds.query("view == 'whole' and threshold == 0.95").copy()
selected["source"] = selected.group.map(names)
display(selected[["encoder", "scope", "source", "calls", "matched_n", "mean_clusters", "groups_per_100", "gap"]].round(2))
display(Image(filename=str(OUT / "figures/01_whole_thresholds.png")))
display(Image(filename=str(OUT / "figures/02_component_thresholds.png")))
"""),
    ("markdown", """## Recurrence and accumulation

Recurrence counts the groups that occur in exactly one, two, three or more proposals. The plot groups longer tails as four or more and normalizes by the matched sample within each call. Counts for individual frequencies are in the accompanying tables.

Accumulation uses a common proposal budget within each call. The curves use expected group counts from sampling without replacement for humans, independent AI and persona AI. Sequential curves follow original generation slot order among the observed outputs. At larger proposal counts, fewer calls have the required budget, as shown in the support strip."""),
    ("code", """recur = pd.read_csv(OUT / "call_recurrence.csv").query("view == 'whole' and threshold == 0.95")
recur_table = recur.groupby(["encoder", "group", "occurrences"])["mean_clusters"].sum().unstack(fill_value=0)
display(recur_table.loc[:, [1, 2, 3]].round(1).rename(columns={1: "Once", 2: "Twice", 3: "Three times"}))
display(Image(filename=str(OUT / "figures/03_recurrence.png")))
display(Image(filename=str(OUT / "figures/04_accumulation.png")))
"""),
    ("markdown", """## Pooled archive inventory

The pooled partition is fit once per encoder and view using all observed proposals. The matched curves count occupied groups after applying the same call quotas and sample draws as above. Full-pool counts retain every observed output and describe a different sample for each condition. The source-specific recurrence table counts how many proposals occupy a cluster. The number of distinct calls in each cluster is available in `pooled_clusters.csv`."""),
    ("code", """pooled = pd.read_csv(OUT / "pooled_thresholds.csv")
full = pd.read_csv(OUT / "pooled_full_counts.csv")
clusters = pd.read_csv(OUT / "pooled_clusters.csv")
display(pooled.query("scope == 'shared' and view == 'whole' and threshold == 0.95")
        [["encoder", "group", "calls", "matched_n", "mean_clusters", "p025", "p975"]].round(1))
display(full.query("view == 'whole' and threshold == 0.95").sort_values(["encoder", "group"]))
display(clusters.query("view == 'whole' and threshold == 0.95").groupby("encoder").calls
        .agg(groups="size", multiple_calls=lambda s: s.gt(1).sum(), maximum_calls="max"))
display(Image(filename=str(OUT / "figures/05_pooled_thresholds.png")))
display(Image(filename=str(OUT / "figures/06_pooled_recurrence.png")))
display(Image(filename=str(OUT / "figures/07_pooled_components.png")))
"""),
    ("code", """from NOVO.concept_inventory_figures import write_findings
from IPython.display import Markdown

write_findings(OUT)
display(Markdown((OUT / "findings.md").read_text()))
"""),
]


def execute(cells_source=CELLS, path=PATH):
    os.chdir(ROOT)
    os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/novo-concept-matplotlib")
    os.environ.setdefault("IPYTHONDIR", "/private/tmp/novo-concept-ipython")
    from IPython.core.interactiveshell import InteractiveShell
    from IPython.utils.capture import capture_output

    shell = InteractiveShell.instance()
    cells = []
    notebook = {"nbformat": 4, "nbformat_minor": 5,
                "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                             "language_info": {"name": "python", "version": sys.version.split()[0]}},
                "cells": cells}
    started = time.monotonic()
    count = 0
    for i, (kind, source) in enumerate(cells_source, 1):
        print(f"Notebook cell {i}/{len(cells_source)}", flush=True)
        cell = {"id": f"novo-concepts-{i}", "cell_type": kind, "metadata": {}, "source": source.splitlines(True)}
        cells.append(cell)
        if kind == "code":
            count += 1
            with capture_output(stdout=True, stderr=True, display=True) as captured:
                status = shell.run_cell(source, store_history=True)
            outputs = [{"output_type": "stream", "name": name, "text": stream.splitlines(True)}
                       for name, stream in (("stdout", captured.stdout), ("stderr", captured.stderr)) if stream]
            for item in captured.outputs:
                mime = {k: base64.b64encode(v).decode("ascii") if isinstance(v, bytes) else v for k, v in item.data.items()}
                outputs.append({"output_type": "display_data", "data": mime, "metadata": item.metadata})
            cell.update(execution_count=count, outputs=outputs)
            if not status.success:
                print(captured.stdout, captured.stderr)
                raise status.error_before_exec or status.error_in_exec
    path.write_text(json.dumps(notebook, indent=1, ensure_ascii=False) + "\n")
    out = shell.user_ns["OUT"]
    (out / "notebook_execution.json").write_text(json.dumps(
        {"notebook": str(path.relative_to(ROOT)), "code_cells": count, "status": "completed",
         "seconds": round(time.monotonic() - started, 2)}, indent=2) + "\n")
    print(f"Executed {count} code cells and saved {path}", flush=True)


if __name__ == "__main__":
    execute()
