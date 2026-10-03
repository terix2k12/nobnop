"""The nobnop TUI: startup source/target selection, then a two-pane
source/target tree view with a findings panel underneath.
"""

from __future__ import annotations

from pathlib import Path

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Header, RichLog, Tree

from nobnop.config import NobnopConfig, SourceConfig, TargetConfig
from nobnop.pipeline import Event, RunSummary, resolve_single_mapping, run_dedup_scan, run_sync
from nobnop.tui.select_screen import SelectScreen
from nobnop.tui.widgets import build_tree


class MainScreen(Screen):
    BINDINGS = [
        ("a", "sync_all", "Sync all"),
        ("s", "sync_selected", "Sync selected"),
        ("d", "dry_run", "Dry-run"),
        ("f", "find_duplicates", "Find dupes"),
        ("b", "app.pop_screen", "Back"),
        ("q", "app.quit", "Quit"),
    ]

    def __init__(
        self, config: NobnopConfig, source: SourceConfig, target: TargetConfig, dry_run_default: bool
    ) -> None:
        super().__init__()
        self.config = config
        self.source = source
        self.target = target
        self.dry_run_default = dry_run_default

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="trees"):
            with Vertical():
                yield Tree(f"source: {self.source.id}", id="source-tree")
            with Vertical():
                yield Tree(f"target: {self.target.id}", id="target-tree")
        yield RichLog(id="findings", wrap=True, highlight=False, markup=False)
        yield Footer()

    def on_mount(self) -> None:
        self._refresh_trees()
        log = self.query_one("#findings", RichLog)
        log.write(
            "Press 'a' to sync all, 's' to sync only the selected source item, 'd' for a dry-run, "
            "'f' to find duplicates only, 'b' to go back to source/target selection, 'q' to quit."
        )
        if self.dry_run_default:
            log.write("(Started with --dry-run: 'a'/'s' will still perform a dry run.)")

    def _relpaths(self, attr: str) -> list[str]:
        return [getattr(m, attr) for m in [*self.source.folders, *self.source.files]]

    def _refresh_trees(self) -> None:
        build_tree(self.query_one("#source-tree", Tree), Path(self.source.basepath), self._relpaths("source"))
        build_tree(self.query_one("#target-tree", Tree), Path(self.target.basepath), self._relpaths("target"))

    def action_sync_all(self) -> None:
        self._start_run(dry_run=self.dry_run_default)

    def action_sync_selected(self) -> None:
        relpath = self._selected_source_relpath()
        if relpath is None:
            self.notify("Select a file or folder in the source tree first.", severity="warning")
            return
        if resolve_single_mapping(self.source, relpath) is None:
            self.notify(
                f"{relpath!r} is not covered by the config -- nothing to sync.", severity="warning"
            )
            return
        self._start_run(dry_run=self.dry_run_default, only_source_relpath=relpath)

    def action_dry_run(self) -> None:
        self._start_run(dry_run=True)

    def _selected_source_relpath(self) -> str | None:
        node = self.query_one("#source-tree", Tree).cursor_node
        if node is None or node.data is None:
            return None
        try:
            return Path(node.data).relative_to(Path(self.source.basepath)).as_posix()
        except ValueError:
            return None

    def action_find_duplicates(self) -> None:
        log = self.query_one("#findings", RichLog)
        log.write("--- duplicate scan starting ---")
        self.run_worker(self._do_dedup_scan, thread=True, exclusive=True)

    def _do_dedup_scan(self) -> None:
        def on_event(event: Event) -> None:
            self.app.call_from_thread(self._log_event, event)

        summary = run_dedup_scan(self.config, self.target.id, on_event=on_event)
        self.app.call_from_thread(self._dedup_scan_done, summary)

    def _dedup_scan_done(self, summary: RunSummary) -> None:
        log = self.query_one("#findings", RichLog)
        log.write(
            f"--- duplicate scan finished: {len(summary.duplicates)} duplicate group(s) "
            f"(log: {summary.log_path}) ---"
        )

    def _start_run(self, *, dry_run: bool, only_source_relpath: str | None = None) -> None:
        log = self.query_one("#findings", RichLog)
        log.write(f"--- {self._run_label(dry_run, only_source_relpath)} starting ---")
        self.run_worker(
            lambda: self._do_sync(dry_run, only_source_relpath), thread=True, exclusive=True
        )

    @staticmethod
    def _run_label(dry_run: bool, only_source_relpath: str | None) -> str:
        mode = "dry-run" if dry_run else "sync"
        return f"{mode} of {only_source_relpath!r}" if only_source_relpath else mode

    def _do_sync(self, dry_run: bool, only_source_relpath: str | None) -> None:
        def on_event(event: Event) -> None:
            self.app.call_from_thread(self._log_event, event)

        summary = run_sync(
            self.config,
            self.source.id,
            self.target.id,
            dry_run=dry_run,
            only_source_relpath=only_source_relpath,
            on_event=on_event,
        )
        self.app.call_from_thread(self._sync_done, summary, dry_run, only_source_relpath)

    def _log_event(self, event: Event) -> None:
        self.query_one("#findings", RichLog).write(f"[{event.kind}] {event.message}")

    def _sync_done(self, summary: RunSummary, dry_run: bool, only_source_relpath: str | None) -> None:
        log = self.query_one("#findings", RichLog)
        log.write(
            f"--- {self._run_label(dry_run, only_source_relpath)} finished: "
            f"{len(summary.transferred)} transferred, {len(summary.errors)} errors "
            f"(log: {summary.log_path}) ---"
        )
        if not dry_run:
            self._refresh_trees()


class NobnopApp(App):
    TITLE = "nobnop"
    CSS = """
    #trees { height: 1fr; }
    #trees > Vertical { width: 1fr; }
    #findings { height: 12; border: round $accent; }
    """

    def __init__(self, config: NobnopConfig, dry_run: bool = False) -> None:
        super().__init__()
        self.config = config
        self.dry_run = dry_run

    def on_mount(self) -> None:
        self.push_screen(SelectScreen(self.config))

    def show_main_screen(self, source_id: str, target_id: str) -> None:
        source = self.config.get_source(source_id)
        target = self.config.get_target(target_id)
        self.push_screen(MainScreen(self.config, source, target, self.dry_run))
