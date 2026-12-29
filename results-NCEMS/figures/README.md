# NCEMS figures

Current run: `ncems_20261123_full_seqreviews_v2`; analysis: `ncems_20261124_complete_v3`. Reporting updated December 9, 2026: **SPECTER2 primary, BioLinkBERT robustness**, with archived literature labels in main results.

| Folder | Contents |
|---|---|
| [production](production/README.md) | SPECTER2 main Figures 1–5, parallel BioLinkBERT robustness, held-out coverage supplements, PDFs and captions |
| [model_comparison](model_comparison/) | Model-separated manuscript supplements, projection comparisons and combined PDF |
| [analysis](analysis/) | Compact results, component spread/attention, encoder comparisons and other diagnostic panels |
| [idea_inventory_20261201](idea_inventory_20261201/README.md) | Seven whole/component threshold, recurrence, accumulation and deduplication figures with captions |
| [style_diagnostics_20261130](style_diagnostics_20261130/) | P05 surface-style classification and embedding-adjustment diagnostics |
| [archive](archive/) | Previous-version figures, including historical production exports and old analysis previews |

Start with the [main SPECTER2 packet](production/NCEMS_main_figures.pdf); [BioLinkBERT is the robustness packet](production/NCEMS_robustness_biolinkbert.pdf). Unsuffixed Fig1–Fig5 are SPECTER2/shared figures. Main Figure 3 uses archived article labels and all 23 human targets. Folder names identify figure families, not independent analyses. Older encoder-named files remain for compatibility; the previous production version is archived. Captions, plotted tables, registries and manifests travel with their production families; other numerical results remain in the [versioned analysis folder](../NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/).

`archive/` links to `../archive/figures/`. Compatibility links from previous run paths preserve existing readers and builders without retaining duplicate image files. The idea-inventory thresholds remain uncalibrated illustrations; Gemini judgments are deferred.

December 8 method audit, with December 9 reporting roles: [standalone all-23 SPECTER2 core–edge figure](production/fig3_core_edge.png), [BioLinkBERT robustness](production/fig3_core_edge_biolinkbert.png), and [literature-label sensitivity](production/fig3_regions_map_sensitivity.png) remain available. Main Figure 3 now includes the all-23 analysis; FigS1 retains the nine-target comparison. [Methods and results](production/legacy_fig3_captions_and_results.md) and [Notebook 07](../../notebooks-NCEMS/07_legacy_figure_audit.ipynb) document the audit.
