"""Startup screen: interactively pick which configured source and target
are currently connected (e.g. which drive is plugged in right now).
"""

from __future__ import annotations

from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, OptionList, Static

from nobnop.config import NobnopConfig


def _status(basepath: str) -> str:
    return "mounted" if Path(basepath).is_dir() else "not found"


class SelectScreen(Screen):
    CSS = """
    #columns { height: 1fr; }
    #columns > Vertical { width: 1fr; border: round $accent; padding: 1; }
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
                    *[f"{s.id}  ({_status(s.basepath)})" for s in self.config.sources],
                    id="sources",
                )
            with Vertical():
                yield Static("Which target is currently connected?")
                yield OptionList(
                    *[f"{t.id}  ({_status(t.basepath)})" for t in self.config.targets],
                    id="targets",
                )
        yield Button("Continue", id="continue", disabled=True, variant="primary")
        yield Footer()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list.id == "sources":
            self._source_id = self.config.sources[event.option_index].id
        elif event.option_list.id == "targets":
            self._target_id = self.config.targets[event.option_index].id
        self.query_one("#continue", Button).disabled = not (self._source_id and self._target_id)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "continue" and self._source_id and self._target_id:
            self.app.show_main_screen(self._source_id, self._target_id)
