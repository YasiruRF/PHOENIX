"""Syntax stage: CVML text -> raw block tree, with line/column syntax errors.

No meaning is checked here (that is semantic.py), so a file that parses can
still be rejected for, say, an unknown field name or an impossible date.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from antlr4 import CommonTokenStream, InputStream
from antlr4.error.ErrorListener import ErrorListener

from ._gen.CVMLLexer import CVMLLexer
from ._gen.CVMLParser import CVMLParser
from ._gen.CVMLVisitor import CVMLVisitor
from .ir import Diagnostic, PartialDate, Status

SUPPORTED_VERSIONS = {"0.1", "0.2", "0.3"}  # older sources are valid in newer versions


@dataclass
class RawValue:
    kind: str  # string | date | present | list
    data: Any
    line: int
    col: int


@dataclass
class RawSlot:
    name: str
    kind: str  # string | list
    data: Any
    line: int
    col: int


@dataclass
class RawComposed:
    verb: str
    line: int
    col: int
    slots: list[RawSlot] = field(default_factory=list)


@dataclass
class RawClaim:
    text: str | None
    status: Status
    evidence: list[str]
    uses: list[str]
    line: int
    col: int
    status_set: bool = False
    tags: list[str] = field(default_factory=list)
    composed: RawComposed | None = None


@dataclass
class RawBlock:
    kind: str
    title: str | None
    line: int
    col: int
    fields: dict[str, RawValue] = field(default_factory=dict)
    claims: list[RawClaim] = field(default_factory=list)
    duplicate_fields: list[tuple[str, int, int]] = field(default_factory=list)


@dataclass
class RawDocument:
    version: str | None
    blocks: list[RawBlock]
    version_line: int = 1


class _Collector(ErrorListener):
    def __init__(self) -> None:
        self.diags: list[Diagnostic] = []

    def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e) -> None:  # noqa: N802
        self.diags.append(Diagnostic(severity="error", code="S001", message=msg, line=line, col=column + 1))


def _unquote(token_text: str) -> str:
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), token_text[1:-1])


def _date(text: str) -> PartialDate:
    parts = text.split("-")
    return PartialDate(year=int(parts[0]), month=int(parts[1]) if len(parts) > 1 else None)


class _Builder(CVMLVisitor):
    def visitDocument(self, ctx):  # noqa: N802
        version, vline = None, 1
        if ctx.header():
            version, vline = ctx.header().VERSION().getText(), ctx.header().start.line
        return RawDocument(version, [self.visitBlock(b) for b in ctx.block()], vline)

    def visitBlock(self, ctx):  # noqa: N802
        title = _unquote(ctx.title.text) if ctx.title is not None else None
        block = RawBlock(ctx.kind.text, title, ctx.start.line, ctx.start.column + 1)
        for m in ctx.member():
            if m.field():
                f = m.field()
                name = f.name.text
                value = self.visit(f.value())
                value.line, value.col = f.start.line, f.start.column + 1
                if name in block.fields:
                    block.duplicate_fields.append((name, f.start.line, f.start.column + 1))
                else:
                    block.fields[name] = value
            else:
                c = m.claim()
                evidence, uses, tags, status, status_set = [], [], [], Status.CLAIMED, False
                for a in c.attr():
                    if a.status is not None:
                        status, status_set = Status(a.status.text), True
                    elif a.EVIDENCE():
                        evidence += [_unquote(s.getText()) for s in a.STRING()]
                    elif a.TAGGED():
                        tags += [_unquote(s.getText()) for s in a.STRING()]
                    else:
                        uses += [_unquote(s.getText()) for s in a.STRING()]
                composed = None
                if c.composed() is not None:
                    comp = c.composed()
                    composed = RawComposed(comp.verb.text, comp.start.line, comp.start.column + 1)
                    for sl in comp.slot():
                        v = sl.slotvalue()
                        data = [_unquote(x.getText()) for x in v.STRING()] if hasattr(v, "LBRACK") or v.getText().startswith("[") \
                            else _unquote(v.getText())
                        composed.slots.append(RawSlot(sl.name.text, "list" if isinstance(data, list) else "string", data,
                                                      sl.start.line, sl.start.column + 1))
                block.claims.append(RawClaim(_unquote(c.text.text) if c.text is not None else None, status, evidence,
                                             uses, c.start.line, c.start.column + 1, status_set, tags, composed))
        return block

    def visitStringValue(self, ctx):  # noqa: N802
        return RawValue("string", _unquote(ctx.getText()), 0, 0)

    def visitDateValue(self, ctx):  # noqa: N802
        return RawValue("date", _date(ctx.getText()), 0, 0)

    def visitPresentValue(self, ctx):  # noqa: N802
        return RawValue("present", None, 0, 0)

    def visitListValue(self, ctx):  # noqa: N802
        return RawValue("list", [_unquote(s.getText()) for s in ctx.STRING()], 0, 0)


def parse_source(text: str) -> tuple[RawDocument | None, list[Diagnostic]]:
    collector = _Collector()
    lexer = CVMLLexer(InputStream(text))
    lexer.removeErrorListeners(); lexer.addErrorListener(collector)
    parser = CVMLParser(CommonTokenStream(lexer))
    parser.removeErrorListeners(); parser.addErrorListener(collector)
    tree = parser.document()
    if collector.diags:
        return None, collector.diags
    return _Builder().visit(tree), []
