"""Reversible NCEMS output relocation; no analysis or provider calls.

Run without flags to inspect the move plan; --apply performs it once. Compatibility
links retain the frozen artifact paths. Original file identities and figure hashes
are recorded in archive/organization_20261208.json.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'results-NCEMS'
RUN = 'ncems_20261123_full_seqreviews_v2'
VERSION = 'ncems_20261124_complete_v3'
CURRENT = BASE / 'NCEMS' / RUN / VERSION
FIGURES = BASE / 'figures'
ARCHIVE = BASE / 'archive'
FIG_EXT = {'.png', '.pdf', '.svg', '.jpg', '.jpeg', '.eps', '.tif', '.tiff'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path):
    return str(path.relative_to(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    receipt = ARCHIVE / 'organization_20261208.json'
    if receipt.exists():
        print('Already organized; retained receipt: ' + str(receipt))
        return
    moves = [(FIGURES/'archive', ARCHIVE/'figures')]
    moves += [(BASE/name, ARCHIVE/name) for name in ('tables', 'drafts', 'slides', 'diversity_analysis_summary_20260210_114951.json')]
    previous = ('ncems_20261124_observed_v1', 'ncems_20261124_gemini_recovered_v2')
    moves += [(BASE/'NCEMS'/RUN/v, ARCHIVE/'NCEMS'/RUN/v) for v in previous]
    # Move the duplicate gallery out before moving its parent.
    moves += [(CURRENT/'figures/idea_inventory_20261201', FIGURES/'idea_inventory_20261201'),
              (CURRENT/'figures', FIGURES/'analysis'),
              (CURRENT/'main_figures_pooled', FIGURES/'production'),
              (CURRENT/'manuscript_figures', FIGURES/'model_comparison')]
    moves += [(p, FIGURES/'style_diagnostics_20261130'/p.name)
              for p in sorted((CURRENT/'style_diagnostics_20261130').iterdir()) if p.suffix.lower() in FIG_EXT]
    duplicates = [(p, FIGURES/'idea_inventory_20261201'/p.name)
                  for p in sorted((CURRENT/'idea_inventory_20261201').iterdir())
                  if p.suffix.lower() in FIG_EXT or p.name.endswith('_caption.txt')]
    for source, destination in moves:
        if not source.exists() or source.is_symlink(): raise ValueError('Unexpected source: '+str(source))
        if destination.exists() or destination.is_symlink(): raise ValueError('Destination already exists: '+str(destination))
    gallery = CURRENT/'figures/idea_inventory_20261201'
    for source, destination in duplicates:
        if sha(source) != sha(gallery/destination.name): raise ValueError('Gallery differs: '+str(source))
    plan = {'date':'2026-12-08', 'moves':[{'from':rel(a),'to':rel(b)} for a,b in moves],
            'deduplicated_figures':[{'from':rel(a),'to':rel(b),'sha256':sha(a)} for a,b in duplicates],
            'current_run':RUN, 'current_analysis':VERSION, 'provider_requests':0}
    if not args.apply:
        print(json.dumps(plan,indent=2));return
    # Moving preserves file bytes and inode identity; only verified identical
    # gallery copies are consolidated into links. Keep an inventory for verification.
    before=[]
    for path in sorted(BASE.rglob('*')):
        if path.is_file() and not path.is_symlink():
            st=path.stat()
            row={'path':rel(path),'size':st.st_size,'device':st.st_dev,'inode':st.st_ino}
            if path.suffix.lower() in FIG_EXT:row['sha256']=sha(path)
            before.append(row)
    ARCHIVE.mkdir(parents=True,exist_ok=True)
    plan['state']='applying';plan['original_inventory']=before
    receipt.write_text(json.dumps(plan,indent=2)+'\n')
    for source,destination in moves:
        destination.parent.mkdir(parents=True,exist_ok=True)
        source.rename(destination)
    aliases=[]
    # Compatibility for historical paths; real files remain solely in the new layout.
    aliases += [(ROOT/'results'/'NCEMS',BASE/'NCEMS'),(ROOT/'results'/'figures',ARCHIVE/'figures')]
    aliases += [(ROOT/'results'/name,ARCHIVE/name) for name in ('tables','drafts','slides','diversity_analysis_summary_20260210_114951.json')]
    aliases += [(BASE/'NCEMS'/RUN/v,ARCHIVE/'NCEMS'/RUN/v) for v in previous]
    aliases += [(FIGURES/'archive',ARCHIVE/'figures'),(CURRENT/'figures',FIGURES/'analysis'),
                (CURRENT/'main_figures_pooled',FIGURES/'production'),(CURRENT/'manuscript_figures',FIGURES/'model_comparison'),
                (CURRENT/'figures/idea_inventory_20261201',FIGURES/'idea_inventory_20261201')]
    aliases += [(a,b) for a,b in moves if a.parent==CURRENT/'style_diagnostics_20261130']
    for source,destination in duplicates:
        assert sha(source)==sha(destination)
        source.unlink()  # exact duplicate retained at destination, with digest recorded
        aliases.append((source,destination))
    aliases += [(ARCHIVE/'figures/analysis_versions'/v,ARCHIVE/'NCEMS'/RUN/v/'previews') for v in previous]
    for link,target in sorted(aliases,key=lambda pair:len(pair[0].parts)):
        link.parent.mkdir(parents=True,exist_ok=True)
        if link.exists() or link.is_symlink():raise ValueError('Unexpected compatibility path: '+str(link))
        link.symlink_to(os.path.relpath(target,link.parent.resolve()),target_is_directory=target.is_dir())
        assert link.exists(),str(link)
    plan['aliases']=[{'from':rel(a),'to':rel(b)} for a,b in aliases]
    plan['state']='complete'
    receipt.write_text(json.dumps(plan,indent=2)+'\n')
    print(json.dumps({'moves':len(moves),'verified_duplicates_consolidated':len(duplicates),
                      'compatibility_links':len(aliases),'original_files':len(before),'receipt':str(receipt)},indent=2))

if __name__=='__main__':main()
