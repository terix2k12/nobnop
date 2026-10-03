"""Startup screen: interactively pick which configured source and target
are currently connected (e.g. which drive is plugged in right now).
"""

from __future__ import annotations

from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, OptionList, Static

from nobnop.config import NobnopConfig, SourceConfig, TargetConfig


def _status(basepath: str) -> str:
    return "mounted" if Path(basepath).is_dir() else "not found"


def _option_text(item_id: str, basepath: str, *, checked: bool) -> str:
    checkbox = "☑" if checked else "☐"  # ☑ / ☐
    return f"{checkbox} {item_id}  ({_status(basepath)})"


class SelectScreen(Screen):
    BINDINGS = [("q", "app.quit", "Quit")]

    CSS = """
    #columns { height: 1fr; }
    #columns > Vertical { width: 1fr; border: round $accent; padding: 1; }
    #selection-status { margin: 1 0 0 1; }
    #continue { margin: 1 0 0 1; }
    """

    def __init__(self, config: NobnopConfig) -> None:
        super().__init__()
        self.config = config
        self._source_id: str | None = None
        self._target_id: str | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="columns"):
            with Vertical():
                yield Static("Which source is this?")
                yield OptionList(
                    *[_option_text(s.id, s.basepath, checked=False) for s in self.config.sources],
                    id="sources",
                )
            with Vertical():
                yield Static("Which target is currently connected?")
                yield OptionList(
                    *[_option_text(t.id, t.basepath, checked=False) for t in self.config.targets],
                    id="targets",
                )
        yield Static(id="selection-status")
        yield Button("Continue", id="continue", disabled=True, variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        self._update_status()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list.id == "sources":
            self._source_id = self.config.sources[event.option_index].id
            self._mark_checked(event.option_list, self.config.sources, event.option_index)
        elif event.option_list.id == "targets":
            self._target_id = self.config.targets[event.option_index].id
            self._mark_checked(event.option_list, self.config.targets, event.option_index)
        self.query_one("#continue", Button).disabled = not (self._source_id and self._target_id)
        self._update_status()

    @staticmethod
    def _mark_checked(
        option_list: OptionList, items: list[SourceConfig] | list[TargetConfig], selected_index: int
    ) -> None:
        for index, item in enumerate(items):
            option_list.replace_option_prompt_at_index(
                index, _option_text(item.id, item.basepath, checked=index == selected_index)
            )

    def _update_status(self) -> None:
        source_text = f"source: {self._source_id}" if self._source_id else "source: (none selected)"
        target_text = f"target: {self._target_id}" if self._target_id else "target: (none selected)"
        self.query_one("#selection-status", Static).update(f"Selected — {source_text}   {target_text}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "continue" and self._source_id and self._target_id:
            self.app.show_main_screen(self._source_id, self._target_id)
