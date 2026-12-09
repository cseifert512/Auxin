"""The book of figures: every number a check leans on, with who says so and how far to trust it.

A check holds no numbers of its own. It asks the book, and every answer it gives names the
figures it rests on, so that a better figure makes every answer that leaned on the old one
better, and a guess is never mistaken for a measurement.

    <book>.json
        schema    "bower.book/1"
        name      the book's name
        about     what it is a book of, in words
        figures   by ID, each:
            value    a number
            unit     what it is a number of, in words
            status   measured | book | given | guess   (bower/structure.py's STATUSES)
            source   who says so. A figure with no source is refused: no source, no number
            read     whether the source itself was opened and read. False for one seen only
                     in someone else's account of it
            says     what the figure means, in a sentence
            note     anything else worth knowing before leaning on it

Pure Python (no bpy).

    python -m bower.book <book.json>      lists the figures, or says what is wrong with the file
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

from .structure import STATUSES

SCHEMA = "bower.book/1"


class BookError(ValueError):
    """A book that cannot be leaned on, or a figure it does not hold."""


@dataclass(frozen=True)
class Figure:
    id: str
    value: float
    unit: str
    status: str
    source: str
    read: bool = False
    says: str = ""
    note: str = ""

    def cited(self) -> dict:
        """The figure as a note cites it: enough to see what an answer rests on without opening the book."""
        return {"id": self.id, "value": self.value, "unit": self.unit, "status": self.status, "read": self.read}


class Book:
    def __init__(self, name: str, figures: dict, about: str = ""):
        self.name, self.figures, self.about = name, dict(figures), about

    def __contains__(self, figure_id: str) -> bool:
        return figure_id in self.figures

    def get(self, figure_id: str) -> Figure:
        if figure_id not in self.figures:
            raise BookError(f"the book {self.name!r} holds no figure {figure_id!r}")
        return self.figures[figure_id]

    def value(self, figure_id: str) -> float:
        return self.get(figure_id).value


def from_record(record: dict) -> Book:
    """A book from what its file holds, refused with every fault named."""
    if not isinstance(record, dict) or record.get("schema") != SCHEMA:
        raise BookError(f"not a {SCHEMA} file")
    name, figures = record.get("name"), record.get("figures")
    if not isinstance(name, str) or not name or not isinstance(figures, dict):
        raise BookError("a book has a name and its figures")
    out, wrong = {}, []
    for figure_id, f in figures.items():
        before = len(wrong)
        if not isinstance(f, dict):
            wrong.append(f"{figure_id}: is not a figure")
            continue
        value = f.get("value")
        if not (isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)):
            wrong.append(f"{figure_id}: its value is a number")
        if not isinstance(f.get("unit"), str) or not f.get("unit"):
            wrong.append(f"{figure_id}: says what it is a number of")
        if f.get("status") not in STATUSES:
            wrong.append(f"{figure_id}: its status is one of {STATUSES}")
        if not isinstance(f.get("source"), str) or not f["source"].strip():
            wrong.append(f"{figure_id}: has no source, and a figure with no source is not used")
        if not isinstance(f.get("read", False), bool):
            wrong.append(f"{figure_id}: read is true or false")
        if len(wrong) == before:
            out[figure_id] = Figure(figure_id, float(value), f["unit"], f["status"], f["source"], f.get("read", False), f.get("says", ""), f.get("note", ""))
    if wrong:
        raise BookError(f"{name}: " + "; ".join(wrong))
    return Book(name, out, record.get("about", ""))


def read(path) -> Book:
    path = Path(path)
    if not path.exists():
        raise BookError(f"there is no book at {path}")
    return from_record(json.loads(path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("python -m bower.book <book.json>")
    try:
        book = read(sys.argv[1])
    except BookError as error:
        sys.exit(str(error))
    print(f"{book.name}: {book.about}")
    for f in book.figures.values():
        print(f"  {f.id:28s} {f.value:>8g}  {f.unit:36s} {f.status:8s} {'read' if f.read else 'not read'}")
