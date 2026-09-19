 nobnop v1 — Implementation Plan

 Context

 nobnop is a greenfield project (repo currently has only README.md, AGENTS.md, Requirements.md — no code). It's meant to be a thin, safety-first Python wrapper around rsync that backs up "slices" of several source computers into
 one or more physical backup targets (external drives / NAS), without ever risking data loss (files must never be deleted) and with visibility into what changed (duplicates, renames) via a TUI and a logfile.

 Through clarifying questions with the user, the following architecture decisions were confirmed (these override/resolve ambiguity in Requirements.md):
 1. UI: Terminal UI (TUI), not desktop/web.
 2. Config: one JSON config can describe multiple sources and multiple targets.
 3. Dedup scope: hash-based duplicate detection of image/audio/video files, target-only, report-only (never skips/alters copies).
 4. Multi-target handling: nobnop does not auto-replicate across backups in one run. Instead, at startup it interactively asks the user which configured source and which configured target are currently connected (e.g. which drive
    is plugged in), then operates only on that pair.
 5. Renames: report-only — log/display that a same-content file appears renamed, still copy it under its new name.
 6. Platform: Linux only for v1.

 Recommended Approach

 Project layout (uv-managed)

 src/nobnop/
   cli.py                # argparse entry point, dispatches to TUI or headless path
   config.py             # dataclasses + load_config() with jsonschema validation
   config.schema.json     # JSON Schema for the config file
   rsync_runner.py        # builds/runs rsync commands; NEVER emits --delete*/--remove-source-files
   hashing.py             # media-extension detection + streaming file hash
   dedup.py               # target-tree media scan + duplicate grouping
   manifest.py            # persisted per-target state (hashes/paths) for cross-run comparison
   rename.py              # rename detection using manifest + this run's transfers
   logging_setup.py       # FileHandler at <source_basepath>/YYYY-MM-DD-nobnop.log
   pipeline.py            # run_sync(): orchestrates the whole run, TUI-independent
   tui/
     app.py               # Textual App: two-pane tree view (source left, target right) + findings log
     select_screen.py     # startup screen: pick current source + target from config
     widgets.py           # tree-building helper
 tests/
   test_config.py, test_rsync_runner.py, test_hashing.py, test_dedup.py,
   test_manifest.py, test_rename.py, test_pipeline.py, conftest.py
 pyproject.toml            # uv/hatchling project, entry point `nobnop = nobnop.cli:main`

 Config schema

 Top-level sources (array) and targets (array), each entry with a required id + basepath. Each source optionally lists folders/files, and every entry in those lists is a {source, target} relative-path pair — this is how "a target
 path of each folder" is satisfied even though folders/files themselves are optional. Target paths are relative, so the same config works against whichever target basepath is selected at runtime (satisfies "target can be
 replicated onto different backup locations").

 Example:
 {
   "sources": [
     {"id": "laptop-philipp", "basepath": "/home/philipp",
      "folders": [{"source": "Pictures/2024", "target": "Photos/2024"}],
      "files": [{"source": "notes.txt", "target": "Misc/notes.txt"}]}
   ],
   "targets": [
     {"id": "external-ssd-1", "basepath": "/media/philipp/BackupSSD1"}
   ]
 }

 Core flow (pipeline.run_sync)

 1. Resolve chosen source/target configs → logging_setup.setup_logging(source_basepath).
 2. manifest.load_manifest(target_basepath) — persisted at <target_basepath>/.nobnop/manifest.json (travels with the physical drive, matches the multi-target model).
 3. For each folder/file mapping: ensure target parent dir exists, build & run rsync (-a --itemize-changes, never --delete*/--remove-source-files), parse itemized output, log + emit events. Continue past per-mapping failures
    (partial backup beats aborted one).
 4. dedup.scan_target_media (full target walk, reuses cached hashes when size/mtime unchanged) → dedup.find_duplicates → report media files sharing a hash.
 5. rename.detect_renames — a transferred file whose hash already existed in the manifest under a different path → report as a likely rename (old file still exists too, since nothing is deleted).
 6. manifest.save_manifest (atomic write) → return a RunSummary used by both TUI and logfile.

 TUI flow

 - Startup screen (select_screen.py): two lists (sources, targets) from config, each annotated live as "mounted"/"not found" by checking Path(basepath).is_dir(); user confirms both before continuing.
 - Main screen (app.py): left Tree = source (from configured mappings), right Tree = target, plus one findings/log panel below showing transfers/duplicates/renames as they happen. Explicit keypress (s sync / d dry-run) starts the
   run — no auto-run on selection, for safety. rsync calls run in a worker thread so the UI stays responsive.
 - --no-tui / non-TTY fallback: plain numbered prompt + stdout output, for scripted/headless verification.

 Safety guarantees

 - rsync_runner.build_rsync_command has no parameter path that can add --delete* or --remove-source-files; a dedicated test asserts these strings never appear in any generated command.
 - Dry-run (--dry-run / -n) supported end-to-end as a v1 CLI/TUI option for safe verification before a real run.

 Assumptions (reasonable defaults chosen to avoid over-asking; flag to the user if any should change)

 - A source with neither folders nor files configured is a validation error (nothing to sync), not "sync everything."
 - Rename detection compares all transferred files (not just media) against the manifest, since the requirement isn't scoped to media.
 - Hash algorithm: BLAKE2b (fast on large video/audio files); the manifest records which algorithm was used.
 - Manifest lives at <target_basepath>/.nobnop/manifest.json (per-target, since multiple physical targets each need their own history).
 - Logfile is appended (with a run-start separator line) if a second run happens the same day, since the required filename has only day granularity.

 Critical Files

 - src/nobnop/config.py, src/nobnop/config.schema.json — config model/validation
 - src/nobnop/rsync_runner.py — safe rsync invocation (the no-delete guarantee lives here)
 - src/nobnop/pipeline.py — run orchestration
 - src/nobnop/manifest.py — cross-run state enabling rename/dedup-cache
 - src/nobnop/tui/app.py, src/nobnop/tui/select_screen.py — TUI

 Verification

 1. Unit tests (uv run pytest): config validation edge cases; rsync command builder never emits delete-capable flags (regression guard); hashing/dedup grouping; manifest save/load roundtrip; rename detection logic — all against
    temp dirs, no real hardware.
 2. Integration test (real rsync binary, skipped if absent): seed target with an extra file absent from source, run sync, assert it survives; rename a source file between two runs, assert both old and new target files exist and a
    rename event is reported.
 3. Manual end-to-end: build two throwaway temp trees (/tmp/nobnop-demo/{source,target}), run uv run nobnop --config ..., select source/target in the TUI, sync, and confirm: files land at mapped paths; an extra target file
    survives a rerun; duplicate media files are reported; a renamed source file produces a "RENAMED (likely)" report with both copies retained; --dry-run changes nothing on disk; <source>/<today>-nobnop.log exists with the
    expected content.
