# Experiment 0.5.1 — development, not release

Baseline: commit 510371968187c861dc15c0658cab8f7a80e6997e, [run 47541711897](https://github.com/Aeropink130/document-studio/actions/runs/47541711897). The 100 PDF files, manifest, scorer and Docling configuration are unchanged.

- Core: add conservative OCR fallback only if digital extraction returns no table and an image covers at least half the page; add a digital 90-degree word-coordinate recovery when all extracted words run top-to-bottom and no table was found; retry sideways OCR only on predominantly tiny low-confidence tokens, require a confidence improvement and preserve original coordinate evidence. All outputs remain review-required.
- Paddle: isolate one parameter change, use_textline_orientation True -> False. Document orientation classifier remains disabled. This is a hypothesis, not a fix established by inference.
- Docling: unchanged control. Review missed table regions and numeric signs before choosing a new configuration.
- The previous synthetic rotated scan fixtures appear to have clipped content during rasterization (source page rotation and page dimensions disagree). The reference answers include rows absent from the rendered scan. Do not repair those files or score them differently in this run; build correctly rotated fresh independent fixtures in a later corpus.
- The original 100 fixtures are development/regression data, not an independent holdout. No commercial parity claim. Multiline, merged cells, false positives and actual Windows consumer hardware remain open.
- Local Core-only check before publication: 100/100 processed, 1397/1652 matching positional cells (84.56%), 63 exact documents, 4 false positives, 22.56 s extraction, 234.6 MiB sampled RSS; different runtime from CI. Remote results must be compared with the baseline run and package versions.
