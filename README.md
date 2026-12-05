# Aeropink Document Studio · Research Lab 0.4.1

Experimental CPU-only benchmark for local document intelligence. Not a production application or a commercial comparison. All 100 PDF fixtures are synthetic. No private documents, user logs, binaries or model weights are included.

## Run in GitHub Actions (recommended)

Push this project to a **public** repository with Actions enabled. The first push to `main` starts `Document Studio CPU benchmark`. Standard hosted runners for public repositories are free; provider limits, artifact retention and capacity apply. This workflow skips private repositories. It uses read-only repository permissions, pinned official actions, no paid APIs, no larger runners, and no credentials beyond the normal checkout token. Reports and diagnostics are public to the extent GitHub permits artifact access; do not add confidential documents.

- Unit tests on Ubuntu.
- Independent Linux and Windows hosted jobs for Core, PaddleOCR and Docling; 2 CPU threads configured per engine, not a strict resource cap.
- Each engine first processes the same 8-case smoke corpus. On Linux, only a smoke run completing all 8 without exceptions triggers its 100-case benchmark. Windows tests only the 8 cases (Windows Server, not consumer Windows 10/11).
- Tesseract English/Spanish installed in disposable Core VMs. Paddle/Docling use their own virtual environments; CPU wheels and models downloaded at runtime. The jobs have finite timeouts and do not cancel other matrix jobs on failure.
- Each job preserves its reports, install/worker logs and journals (runner-generated only) when possible. Download artifact **document-studio-comparison** from the run; open `index.html` or send `RESULTADOS-CI.zip`. Partial/missing jobs are listed explicitly. Artifacts expire after 7 days. The raw engine artifacts are useful for diagnosing failures. A timeout or a setup failure before creating files may leave no raw artifact; GitHub job logs then provide the evidence.

## Optional local use

Python 3.11 x64; Tesseract 5 with eng and spa for Core. Windows instructions: https://tesseract-ocr.github.io/tessdoc/Installation.html. Internet for initial dependency and model downloads. Default 15 GiB free-space guard; 20+ GiB recommended, not guaranteed. Hosted CI uses a 10 GiB guard as a bounded experiment. No guarantee all dependencies/models fit. No GPU necessary for configured pipelines. Models may use network checks/downloads even when inference is local; no complete offline/traffic audit. Only synthetic fixtures are supported by the benchmark.

```shell
python benchmark04.py --smoke
python benchmark04.py --no-install
python benchmark04.py --smoke --engines paddle
```

Results are in a fresh `resultados/<timestamp>` folder with HTML, JSON, CSV, per-engine journals/logs and `RESULTADOS-PARA-COMPARTIR.zip`. Raw logs may include local paths, so never publish personal-machine logs. Exit 0 means all selected documents processed without exception, **not** 100% accuracy. Exit 2 means partial/failed.

## Changes in 0.4.1

- Same Core code, manifests and 100 PDFs as 0.4; predictions are not adjusted to expected data. Core reproduced 100/100 processed, 1341/1683 cell comparisons = 79.68%, 60 exact documents, 4 false positives among 5 no-table cases in the local Linux regression test.
- Paddle: pin observed PaddleX 3.3.13; disable whole-document orientation classifier for this experimental configuration after an earlier inversion failure, retain text-line orientation, explicitly enable table recognition. This may worsen rotated documents. Missing `table_res_list` is accepted as no-table only with valid layout/parse evidence; if parsed table HTML exists, use it; detected tables without data or malformed schema still raise. These changes are hypotheses validated only by unit tests until real inference runs.
- Docling: keep CPU Torch 2.8.0 and torchvision 0.23.0 constraints during dependency resolution, preserving CPU wheel versions; no claim the original install error has been fixed (its full log was unavailable). Capture complete new diagnostics.
- Separate hosted runners and consolidated reporting. Accuracy is comparable only within a matching corpus/mode; timings are not same-machine measurements and depend on runner resources. Full coverage matters; initialization failures receive no accuracy score. Core and the alternative engines still need a representative independent corpus, hardware validation and license review.

## Metrics and provenance

Strict cell-position matching; NFC and normalized whitespace for cell accuracy, strict document exactness. Missing and extra cells penalized; errors and unprocessed documents penalize overall accuracy when initialized. The worker receives only IDs and input paths, not expected tables. Tables keep anchor cells for merged spans. No numeric coercion or artificial corrections. Process-tree RSS sampled every 200ms is approximate, may count shared memory and excludes total system usage. First inference may download models. Model versions and dependency versions are recorded when initialization succeeds; package pins are not a full transitive lock, model hashes are not yet pinned. No throughput or product quality guarantees.

Licensing: MIT covers original Aeropink research source and synthetic fixtures only, subject to author approval at publication. Third-party packages and model weights remain under their respective licenses. No redistribution of third-party binaries or weights; a full license/security review is pending before any end-user release.

Technical references: https://www.paddleocr.ai/v3.3.0/en/version3.x/pipeline_usage/PP-StructureV3.html ; https://paddlepaddle.github.io/PaddleX/3.3/en/pipeline_usage/tutorials/ocr_pipelines/PP-StructureV3.html ; https://docling-project.github.io/docling/getting_started/installation/ ; https://docs.github.com/en/actions/reference/runners/github-hosted-runners .
