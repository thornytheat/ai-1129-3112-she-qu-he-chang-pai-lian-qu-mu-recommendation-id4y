"""旧谱名认谱的业务契约。"""
from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class AliasEdition:
    alias_id: str
    revision: int
    published: datetime
    active_from: datetime
    active_to: datetime | None
    status: str
    alias: str
    provenance: str
    score_id: str


@dataclass(frozen=True, slots=True)
class AliasIsolation:
    alias_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class AliasRegister:
    rows: tuple[AliasEdition, ...]
    isolated: tuple[AliasIsolation, ...]
    stamp: str

    def lookup(self, alias: str) -> tuple[AliasEdition, ...]:
        return tuple(row for row in self.rows if row.alias == alias)


@dataclass(frozen=True, slots=True)
class Mention:
    alias: str
    provenance: str | None
    start: int
    end: int

    def key(self) -> tuple[str, str | None]:
        return (self.alias, self.provenance)


@dataclass(frozen=True, slots=True)
class TitleResolution:
    alias: str
    provenance: str | None
    span: tuple[int, int]
    status: str
    score_id: str | None
    candidates: tuple[str, ...]
    detail: dict[str, Any]

    def as_receipt(self) -> dict[str, Any]:
        return {'alias': self.alias, 'provenance': self.provenance,
                'offset': list(self.span), 'status': self.status,
                'score_id': self.score_id,
                'candidate_ids': list(self.candidates), 'detail': self.detail}


@dataclass(frozen=True, slots=True)
class LegacyTitleView:
    mentions: tuple[TitleResolution, ...]
    resolved_ids: tuple[str, ...]
    sheet_id: str
    register: AliasRegister
    pins: tuple[tuple[str, str | None, str], ...]

    def as_receipt(self) -> dict[str, Any]:
        return {'sheet_id': self.sheet_id,
                'mentions': [item.as_receipt() for item in self.mentions],
                'resolved_ids': list(self.resolved_ids),
                'pinned': [{'alias': alias, 'provenance': provenance, 'score_id': score_id}
                           for alias, provenance, score_id in self.pins],
                'register': {'visible': len(self.register.rows),
                             'isolated': [{'alias_id': item.alias_id, 'reason': item.reason}
                                          for item in self.register.isolated],
                             'stamp': self.register.stamp}}
