"""旧谱名认谱服务：查询单指纹、确认锁定与认名编排。"""
import hashlib
import json
from threading import Lock

from .contracts import LegacyTitleView
from .registry import build_alias_register
from .resolution import extract_mentions, resolve_mentions


def canonical_request(ticket):
    """查询单指纹只取请求体，与排序结果无关：同单重试稳定、换单重新认名。"""
    payload = {'text': ticket.text, 'as_of': ticket.as_of.isoformat(),
               'top_k': ticket.top_k, 'criteria': ticket.ensemble_profile}
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False,
                     separators=(',', ':'), allow_nan=False, default=sorted)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]


class ConfirmationBook:
    """进程内确认记录，按 (查询单指纹, 旧名, 出处) 锁定。"""

    def __init__(self):
        self._lock = Lock()
        self._pins = {}

    def confirm(self, sheet_id, alias, provenance, score_id):
        key = (sheet_id, alias, provenance)
        with self._lock:
            self._pins[key] = score_id

    def pins_for(self, sheet_id):
        with self._lock:
            return tuple((alias, provenance, score_id)
                         for (stored_sheet, alias, provenance), score_id in sorted(self._pins.items())
                         if stored_sheet == sheet_id)

    def lookup(self, sheet_id, alias, provenance):
        with self._lock:
            return self._pins.get((sheet_id, alias, provenance))

    def reset(self):
        with self._lock:
            self._pins.clear()


def recognize(ticket, score_view, alias_entries, book):
    register = build_alias_register(alias_entries, ticket.as_of)
    sheet_id = canonical_request(ticket)
    visible_ids = frozenset(row.key for row in score_view.rows)
    mentions = extract_mentions(ticket.text, register)
    base = resolve_mentions(mentions, register, visible_ids)

    pins = book.pins_for(sheet_id)
    pin_index = {(alias, provenance): score_id for alias, provenance, score_id in pins}
    resolutions = []
    applied_pins = []
    for item in base:
        pinned = pin_index.get((item.alias, item.provenance))
        if pinned is None:
            resolutions.append(item)
            continue
        applied_pins.append((item.alias, item.provenance, pinned))
        if pinned not in visible_ids:
            resolutions.append(type(item)(item.alias, item.provenance, item.span,
                                          '确认谱面未生效', None, (pinned,),
                                          {'previous_status': item.status}))
        else:
            resolutions.append(type(item)(item.alias, item.provenance, item.span,
                                          '确认沿用', pinned, (pinned,),
                                          {'previous_status': item.status}))

    resolved = tuple(dict.fromkeys(
        item.score_id for item in resolutions
        if item.score_id is not None and item.score_id in visible_ids))
    return LegacyTitleView(tuple(resolutions), resolved, sheet_id, register, tuple(applied_pins))


def confirm_resolution(ticket, score_view, alias_entries, book, alias, provenance, score_id):
    """确认前重新认名，只允许在该旧名的候选集合内选择，防止凭空锁定。"""
    register = build_alias_register(alias_entries, ticket.as_of)
    sheet_id = canonical_request(ticket)
    visible_ids = frozenset(row.key for row in score_view.rows)
    mentions = extract_mentions(ticket.text, register)
    decisions = {(item.alias, item.provenance): item
                 for item in resolve_mentions(mentions, register, visible_ids)}
    target = decisions.get((alias, provenance))
    if target is None:
        raise ValueError('该旧名未出现在当前查询单中')
    if score_id not in target.candidates or score_id not in visible_ids:
        raise ValueError('确认的谱面不在该旧名的候选集合内')
    book.confirm(sheet_id, alias, provenance, score_id)
    return sheet_id
