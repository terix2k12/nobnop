"""nobnop CLI entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from nobnop.config import ConfigError, NobnopConfig, load_config
from nobnop.pipeline import Event, RunSummary, run_dedup_scan, run_sync


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nobnop", description="A safety-first rsync wrapper for backups.")
    parser.add_argument("--config", required=True, type=Path, help="Path to the JSON config file.")
    parser.add_argument(
        "--dry-run", action="store_true", help="Show what would happen without copying anything."
    )
    parser.add_argument("--source-id", help="Source id to sync from (skips interactive selection).")
    parser.add_argument("--target-id", help="Target id to sync to (skips interactive selection).")
    parser.add_argument("--no-tui", action="store_true", help="Use a plain prompt/stdout instead of the TUI.")
    parser.add_argument(
        "--find-duplicates",
        action="store_true",
        help="Only scan --target-id for duplicate media files; no source needed, no files copied.",
    )
    return parser


def _print_event(event: Event) -> None:
    print(f"[{event.kind}] {event.message}")


def _prompt_choice(label: str, ids: list[str]) -> str:
    print(f"Available {label}s:")
    for idx, item_id in enumerate(ids, start=1):
        print(f"  {idx}) {item_id}")
    while True:
        choice = input(f"Select {label} [1-{len(ids)}]: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(ids):
            return ids[int(choice) - 1]
        print("Invalid selection, try again.")


def _run_headless(config: NobnopConfig, args: argparse.Namespace) -> RunSummary:
    source_id = args.source_id or _prompt_choice("source", [s.id for s in config.sources])
    target_id = args.target_id or _prompt_choice("target", [t.id for t in config.targets])
    return run_sync(config, source_id, target_id, dry_run=args.dry_run, on_event=_print_event)


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 1

    if args.find_duplicates:
        target_id = args.target_id or _prompt_choice("target", [t.id for t in config.targets])
        summary = run_dedup_scan(config, target_id, on_event=_print_event)
        return 0 if summary.ok else 1

    use_tui = not args.no_tui and args.source_id is None and args.target_id is None and sys.stdout.isatty()

    if use_tui:
        from nobnop.tui.app import NobnopApp

        NobnopApp(config=config, dry_run=args.dry_run).run()
        return 0

    summary = _run_headless(config, args)
    return 0 if summary.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
