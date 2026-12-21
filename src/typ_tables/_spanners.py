"""Module containing functionality related to the column spanners."""

import typing as t
from copy import deepcopy
from dataclasses import dataclass

from typ_tables._escape import Typst, escape_value
from typ_tables._rendering import Cell, Content
from typ_tables._style import StyleHolder
from typ_tables._utils import OrderedSet


@dataclass
class Spanner:
    label: Typst | str
    spanning: list[str]
    id_: str

    @classmethod
    def from_data(
        cls,
        label: Typst | str,
        spanning: list[str],
        *,
        id_: str | None = None,
    ) -> t.Self:
        if id_ is None:
            id_ = str(label)

        return cls(label=label, spanning=spanning, id_=id_)

    def drop_spanning(self, cols: list[str]) -> None:
        self.spanning = [s for s in self.spanning if s not in cols]

    def overlap(self, other: t.Self) -> bool:
        return bool(set(self.spanning).intersection(set(other.spanning)))


@dataclass
class SpannerCell:
    label: Typst | str
    id_: str | None
    colspan: int

    def to_typst(self, styling: StyleHolder) -> Cell:
        styling_copy = deepcopy(styling)
        if not self.label:
            styling_copy.cell.stroke = None
            label = self.label
        else:
            label = _label_with_bottom_rule(
                self.label, _bottom_rule_stroke(styling_copy.cell.stroke)
            )
            styling_copy.cell.stroke = None

        return Cell(
            Content(label, text_style=styling_copy.text),
            colspan=self.colspan,
            cell_style=styling_copy.cell,
        )


def _bottom_rule_stroke(stroke_style: object) -> str:
    if stroke_style is None:
        return "none"
    if isinstance(stroke_style, str):
        return stroke_style
    bottom_stroke = getattr(stroke_style, "bottom", None)
    return str(bottom_stroke) if bottom_stroke is not None else "none"


def _label_with_bottom_rule(label: Typst | str, stroke_text: str) -> Typst:
    return Typst(
        f"\n  {escape_value(label)}\n  #v(5pt)\n  #place(bottom + center, "
        f"line(length: 100%, stroke: {stroke_text}))"
    )


class Spanners:
    def __init__(self) -> None:
        self._spanners: dict[int, list[Spanner]] = {}

    def add_spanner(self, spanner: Spanner, level: int | None = None) -> int:
        self._validate_new_spanner(spanner, level)
        if level is None:
            level = self._infer_level(spanner)
            self._spanners.setdefault(level, []).append(spanner)
            return level

        self._add_spanner_at_level(spanner, level)
        return level

    def _validate_new_spanner(self, spanner: Spanner, level: int | None) -> None:
        if level is not None:
            self._validate_level(level)

        current_ids = self.get_ids()
        if spanner.id_ in current_ids:
            msg = f"Spanner id '{spanner.id_}' already exists."
            raise ValueError(msg)

    @staticmethod
    def _validate_level(level: int) -> None:
        if level < 0:
            msg = f"Level may not be negative. Got: '{level}'."
            raise ValueError(msg)

    def _infer_level(self, spanner: Spanner) -> int:
        level = 0
        for current_level, spanners in self._spanners.items():
            for existing_spanner in spanners:
                if existing_spanner.overlap(spanner) and current_level >= level:
                    level = current_level + 1
        return level

    def _add_spanner_at_level(self, spanner: Spanner, level: int) -> None:
        existing_spanners = self._spanners.setdefault(level, [])
        for existing_spanner in existing_spanners:
            existing_spanner.drop_spanning(spanner.spanning)
        existing_spanners.append(spanner)
        self.clear_blank_spanners()

    def get_spanner_by_id(self, id_: str) -> tuple[int, Spanner]:
        for level, spanners in self._spanners.items():
            for spanner in spanners:
                if id_ == spanner.id_:
                    return level, spanner

        msg = f"Spanner id: '{id_}' not found."
        raise ValueError(msg)

    def get_ids(self) -> set[str]:
        ids = set()
        for spanners in self._spanners.values():
            for spanner in spanners:
                ids.add(spanner.id_)
        return ids

    def unique_id(self, label: str) -> str:
        existing_ids = self.get_ids()
        if label not in existing_ids:
            return label

        suffix = 1
        while f"{label}-{suffix}" in existing_ids:
            suffix += 1
        return f"{label}-{suffix}"

    def clear_blank_spanners(self) -> None:
        for level, spanners in list(self._spanners.items()):
            remaining_spanners = [spanner for spanner in spanners if spanner.spanning]
            if remaining_spanners:
                self._spanners[level] = remaining_spanners
            else:
                del self._spanners[level]

    def _validate_spanner_ids(self, spanner_ids: list[str]) -> None:
        missing_spanner_ids = set(spanner_ids) - self.get_ids()
        if missing_spanner_ids:
            missing = sorted(missing_spanner_ids)
            msg = f"Spanner ids not found: {missing!r}."
            raise ValueError(msg)

    def get_columns(self, spanner_ids: list[str]) -> OrderedSet[str]:
        self._validate_spanner_ids(spanner_ids)

        columns = []
        for spanners in self._spanners.values():
            for spanner in spanners:
                if spanner.id_ in spanner_ids:
                    columns.extend(spanner.spanning)

        return OrderedSet(columns)

    def label_with(
        self,
        fn: t.Callable[[str], str | Typst],
        spanner_ids: str | list[str] | None = None,
        levels: int | list[int] | None = None,
    ) -> None:
        selected_ids: list[str] | None = None
        if spanner_ids is not None:
            selected_ids = [spanner_ids] if isinstance(spanner_ids, str) else spanner_ids
            self._validate_spanner_ids(selected_ids)

        selected_levels: list[int] | None = None
        if levels is not None:
            selected_levels = [levels] if isinstance(levels, int) else levels
            for level in selected_levels:
                self._validate_level(level)

        for level, spanners in self._spanners.items():
            if selected_levels is not None and level not in selected_levels:
                continue
            for spanner in spanners:
                if selected_ids is not None and spanner.id_ not in selected_ids:
                    continue
                if isinstance(spanner.label, Typst):
                    continue
                spanner.label = fn(spanner.label)

    def build_spanners(self, columns: list[str]) -> list[list[SpannerCell]]:
        return [
            self._build_spanner_row(self._spanners[level], columns)
            for level in sorted(self._spanners)
        ]

    def _build_spanner_row(self, spanners: list[Spanner], columns: list[str]) -> list[SpannerCell]:
        cells: list[SpannerCell] = []
        last_spanner: Spanner | None = None

        for column in columns:
            spanner = self._spanner_for_column(spanners, column)
            if cells and spanner == last_spanner:
                cells[-1].colspan += 1
            else:
                cells.append(self._cell_for_spanner(spanner))
                last_spanner = spanner

        return cells

    def _spanner_for_column(self, spanners: list[Spanner], column: str) -> Spanner | None:
        for spanner in spanners:
            if column in spanner.spanning:
                return spanner
        return None

    def _cell_for_spanner(self, spanner: Spanner | None) -> SpannerCell:
        if spanner is None:
            return SpannerCell(label="", id_=None, colspan=1)
        return SpannerCell(label=spanner.label, id_=spanner.id_, colspan=1)
