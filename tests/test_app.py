import asyncio
import shutil
from pathlib import Path

import pytest
from textual.widgets import OptionList, Static, Tree

from nobnop.config import NobnopConfig, PathMapping, SourceConfig, TargetConfig
from nobnop.tui.app import NobnopApp


def _find_node(node, name: str):
    for child in node.children:
        if str(child.data.name) == name:
            return child
        found = _find_node(child, name)
        if found is not None:
            return found
    return None


def _make_app(tmp_path: Path) -> NobnopApp:
    (tmp_path / "src").mkdir()
    (tmp_path / "tgt").mkdir()
    config = NobnopConfig(
        sources=[SourceConfig(id="s", basepath=str(tmp_path / "src"))],
        targets=[TargetConfig(id="t", basepath=str(tmp_path / "tgt"))],
    )
    return NobnopApp(config)


def test_q_quits_the_app(tmp_path: Path):
    app = _make_app(tmp_path)

    async def drive() -> None:
        async with app.run_test() as pilot:
            app.show_main_screen("s", "t")
            await pilot.pause()
            await pilot.press("q")
            await pilot.pause()

    asyncio.run(drive())
    assert app._exit is True


def test_b_goes_back_to_select_screen(tmp_path: Path):
    from nobnop.tui.select_screen import SelectScreen

    app = _make_app(tmp_path)

    async def drive() -> type:
        async with app.run_test() as pilot:
            await pilot.pause()  # let the app's on_mount push SelectScreen first
            app.show_main_screen("s", "t")
            await pilot.pause()
            await pilot.press("b")
            await pilot.pause()
            return type(app.screen)  # must read before the app tears down on exit

    screen_type = asyncio.run(drive())
    assert screen_type is SelectScreen


def test_f_runs_dedup_scan_only(tmp_path: Path, monkeypatch):
    app = _make_app(tmp_path)
    calls = []

    def fake_run_dedup_scan(config, target_id, *, on_event=None):
        calls.append(target_id)
        from nobnop.pipeline import RunSummary

        return RunSummary()

    monkeypatch.setattr("nobnop.tui.app.run_dedup_scan", fake_run_dedup_scan)

    async def drive() -> None:
        async with app.run_test() as pilot:
            app.show_main_screen("s", "t")
            await pilot.pause()
            await pilot.press("f")
            await pilot.pause()

    asyncio.run(drive())
    assert calls == ["t"]  # target only, no source involved


def test_nested_media_files_are_visible_without_manual_expand(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "Pictures").mkdir()
    (tmp_path / "src" / "Pictures" / "holiday.jpg").write_bytes(b"fake-jpeg-content")
    (tmp_path / "tgt").mkdir()

    config = NobnopConfig(
        sources=[
            SourceConfig(
                id="s",
                basepath=str(tmp_path / "src"),
                folders=[PathMapping(source="Pictures", target="Pictures")],
            )
        ],
        targets=[TargetConfig(id="t", basepath=str(tmp_path / "tgt"))],
    )
    app = NobnopApp(config)

    rendered_lines = []

    async def drive() -> None:
        async with app.run_test(size=(120, 30)) as pilot:
            app.show_main_screen("s", "t")
            await pilot.pause()
            tree = app.screen.query_one("#source-tree", Tree)
            for i in range(4):
                rendered_lines.append(tree.render_line(i).text)

    asyncio.run(drive())
    assert any("holiday.jpg" in line for line in rendered_lines), rendered_lines


@pytest.mark.skipif(shutil.which("rsync") is None, reason="requires the rsync binary")
def test_sync_selected_only_syncs_the_chosen_folder(tmp_path: Path):
    src = tmp_path / "src"
    (src / "Pictures").mkdir(parents=True)
    (src / "Pictures" / "holiday.jpg").write_bytes(b"fake-jpeg")
    tgt = tmp_path / "tgt"
    tgt.mkdir()

    config = NobnopConfig(
        sources=[
            SourceConfig(
                id="s", basepath=str(src), folders=[PathMapping(source="Pictures", target="Photos")]
            )
        ],
        targets=[TargetConfig(id="t", basepath=str(tgt))],
    )
    app = NobnopApp(config)

    async def drive() -> None:
        async with app.run_test(size=(120, 30)) as pilot:
            app.show_main_screen("s", "t")
            await pilot.pause()
            tree = app.screen.query_one("#source-tree", Tree)
            tree.move_cursor(_find_node(tree.root, "Pictures"))
            await pilot.pause()
            await pilot.press("s")
            await asyncio.sleep(0.3)
            await pilot.pause()

    asyncio.run(drive())
    assert (tgt / "Photos" / "holiday.jpg").exists()


def test_sync_selected_warns_instead_of_syncing_an_inactive_item(tmp_path: Path):
    src = tmp_path / "src"
    (src / "Pictures").mkdir(parents=True)
    (src / "Docs").mkdir()
    (src / "Docs" / "notes.txt").write_bytes(b"not covered by config")
    tgt = tmp_path / "tgt"
    tgt.mkdir()

    config = NobnopConfig(
        sources=[
            SourceConfig(
                id="s", basepath=str(src), folders=[PathMapping(source="Pictures", target="Photos")]
            )
        ],
        targets=[TargetConfig(id="t", basepath=str(tgt))],
    )
    app = NobnopApp(config)

    async def drive() -> list[str]:
        async with app.run_test(size=(120, 30)) as pilot:
            app.show_main_screen("s", "t")
            await pilot.pause()
            tree = app.screen.query_one("#source-tree", Tree)
            tree.move_cursor(_find_node(tree.root, "Docs"))
            await pilot.pause()
            await pilot.press("s")
            await pilot.pause()
            return [n.severity for n in app._notifications]

    severities = asyncio.run(drive())
    assert severities == ["warning"]
    assert not (tgt / "Photos").exists()  # nothing was synced
    assert not list(tgt.glob("Docs*"))


def test_q_quits_from_the_select_screen(tmp_path: Path):
    app = _make_app(tmp_path)

    async def drive() -> None:
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("q")
            await pilot.pause()

    asyncio.run(drive())
    assert app._exit is True


def test_select_screen_shows_current_source_and_target_choice(tmp_path: Path):
    app = _make_app(tmp_path)

    def status_text() -> str:
        return app.screen.query_one("#selection-status", Static).render_line(0).text.rstrip()

    async def drive() -> list[str]:
        snapshots = []
        async with app.run_test() as pilot:
            await pilot.pause()
            snapshots.append(status_text())

            sources = app.screen.query_one("#sources", OptionList)
            sources.highlighted = 0
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            snapshots.append(status_text())

            targets = app.screen.query_one("#targets", OptionList)
            targets.focus()
            targets.highlighted = 0
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            snapshots.append(status_text())
        return snapshots

    before, after_source, after_target = asyncio.run(drive())
    assert "none selected" in before
    assert "source: s" in after_source
    assert "none selected" in after_source  # target still unpicked
    assert "source: s" in after_target
    assert "target: t" in after_target


def test_select_screen_checkbox_follows_selection(tmp_path: Path):
    (tmp_path / "src1").mkdir()
    (tmp_path / "src2").mkdir()
    (tmp_path / "tgt").mkdir()
    config = NobnopConfig(
        sources=[
            SourceConfig(id="s1", basepath=str(tmp_path / "src1")),
            SourceConfig(id="s2", basepath=str(tmp_path / "src2")),
        ],
        targets=[TargetConfig(id="t", basepath=str(tmp_path / "tgt"))],
    )
    app = NobnopApp(config)

    def prompts(option_list: OptionList) -> list[str]:
        return [str(option_list.get_option_at_index(i).prompt) for i in range(option_list.option_count)]

    async def drive() -> list[list[str]]:
        snapshots = []
        async with app.run_test() as pilot:
            await pilot.pause()
            sources = app.screen.query_one("#sources", OptionList)

            sources.highlighted = 1  # s2
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            snapshots.append(prompts(sources))

            sources.highlighted = 0  # switch to s1
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            snapshots.append(prompts(sources))
        return snapshots

    after_s2, after_s1 = asyncio.run(drive())
    assert "☑" in after_s2[1] and "☐" in after_s2[0]  # s2 checked, s1 not
    assert "☑" in after_s1[0] and "☐" in after_s1[1]  # checkbox moved to s1
