"""Interactive prompts."""

from __future__ import annotations

import shutil
from collections.abc import Sequence
from dataclasses import dataclass

from codegrade_exporter import fuzzy
from codegrade_exporter.terminal import (
    BOLD,
    CYAN,
    DIM,
    GREEN,
    Frame,
    KeyReader,
    style,
    success,
)

MAX_ROWS = 10


class GoBack(Exception):
    """The user pressed Esc to return to the previous step."""


@dataclass(frozen=True)
class Choice[T]:
    value: T
    label: str
    detail: str = ""
    aliases: tuple[str, ...] = ()
    selected: bool = True

    @property
    def search_texts(self) -> tuple[str, ...]:
        return (self.label, *self.aliases)


def _visible_range(cursor: int, total: int, rows: int) -> range:
    start = max(0, min(cursor - rows // 2, total - rows))
    return range(start, min(start + rows, total))


def _highlight(label: str, query: str, selected: bool) -> str:
    matched = fuzzy.match_positions(query, label)
    base = (BOLD,) if selected else ()
    return "".join(
        style(char, *base, CYAN) if i in matched else style(char, *base) if base else char
        for i, char in enumerate(label)
    )


def _completion(query: str, label: str) -> str:
    """The rest of label, if query is the start of it."""
    if query and fuzzy.fold(label).startswith(fuzzy.fold(query)):
        return label[len(query) :]
    return ""


def select[T](title: str, choices: Sequence[Choice[T]], query: str = "") -> T:
    """Let the user search for and pick one choice."""
    cursor = 0
    matches = fuzzy.search(query, choices, lambda c: c.search_texts)

    with KeyReader() as keys, Frame() as frame:
        while True:
            rows = max(3, min(MAX_ROWS, shutil.get_terminal_size().lines - 5))
            current = matches[cursor] if matches else None
            ghost = _completion(query, current.label) if current else ""
            typed = query + style("▏", CYAN) + style(ghost, DIM)
            if not query:
                typed += style("type to search", DIM)

            lines = [f"{style(title, BOLD)}  {typed}"]
            for i in _visible_range(cursor, len(matches), rows):
                choice = matches[i]
                marker = style("›", CYAN, BOLD) if i == cursor else " "
                detail = f"  {style(choice.detail, DIM)}" if choice.detail else ""
                lines.append(f"{marker} {_highlight(choice.label, query, i == cursor)}{detail}")
            if not matches:
                lines.append(style("  No matches", DIM))
            count = f"{len(matches)}/{len(choices)}"
            escape = "clear" if query else "back"
            lines += [
                "",
                style(f"{count}  ↑↓ move  tab complete  enter select  esc {escape}", DIM),
            ]
            frame.draw(lines)

            key = keys.read()
            previous = query
            if key == "enter" and current:
                break
            elif key == "escape":
                if not query:
                    raise GoBack
                query = ""
            elif key == "up" and matches:
                cursor = (cursor - 1) % len(matches)
            elif key == "down" and matches:
                cursor = (cursor + 1) % len(matches)
            elif key == "pageup":
                cursor = max(0, cursor - rows)
            elif key == "pagedown":
                cursor = max(0, min(len(matches) - 1, cursor + rows))
            elif key == "tab" and current:
                query = current.label
            elif key == "backspace":
                query = query[:-1]
            elif key == "clear":
                query = ""
            elif key == "delete-word":
                query = query.rstrip().rpartition(" ")[0]
                query += " " if query else ""
            elif len(key) == 1:
                query += key
            if query != previous:
                matches = fuzzy.search(query, choices, lambda c: c.search_texts)
                cursor = 0

    success(f"{title}: {current.label}")
    return current.value


def select_many[T](title: str, choices: Sequence[Choice[T]]) -> list[T]:
    """Let the user toggle choices on and off."""
    cursor = 0
    chosen = {i for i, choice in enumerate(choices) if choice.selected}
    width = max(len(c.label) for c in choices)
    note = ""

    with KeyReader() as keys, Frame() as frame:
        while True:
            lines = [style(title, BOLD)]
            for i, choice in enumerate(choices):
                marker = style("›", CYAN, BOLD) if i == cursor else " "
                box = style("[x]", GREEN) if i in chosen else style("[ ]", DIM)
                label = choice.label.ljust(width)
                label = style(label, BOLD) if i == cursor else label
                lines.append(f"{marker} {box} {label}  {style(choice.detail, DIM)}")
            hint = "↑↓ move  space toggle  a all/none  enter export  esc back"
            lines += ["", note or style(hint, DIM)]
            frame.draw(lines)
            note = ""

            key = keys.read()
            if key == "enter":
                if chosen:
                    break
                note = "Select at least one item."
            elif key == "escape":
                raise GoBack
            elif key in ("up", "k"):
                cursor = (cursor - 1) % len(choices)
            elif key in ("down", "j"):
                cursor = (cursor + 1) % len(choices)
            elif key == " ":
                chosen ^= {cursor}
            elif key == "a":
                chosen = set() if len(chosen) == len(choices) else set(range(len(choices)))

    selected = [choice for i, choice in enumerate(choices) if i in chosen]
    success(f"{title}: {', '.join(c.label for c in selected)}")
    return [c.value for c in selected]


def confirm(question: str) -> bool:
    return input(f"{question} {style('[y/N]', DIM)} ").strip().lower() in ("y", "yes")
