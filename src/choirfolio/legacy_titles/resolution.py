"""从排练曲目单摘录旧谱名并依据出处裁决。"""
from ..rehearsal_brief.parsing import fragments
from .contracts import Mention, TitleResolution


def normalized_text(raw):
    flat, origin = fragments(raw)
    return flat, origin


def find_spans(flat, needle):
    """返回归一化文本中 needle 的全部出现区间。"""
    spans = []
    if not needle:
        return spans
    cursor = 0
    while True:
        position = flat.find(needle, cursor)
        if position < 0:
            return spans
        spans.append((position, position + len(needle)))
        cursor = position + 1


def extract_mentions(raw, register):
    """最长匹配、互不重叠地摘录旧名；出处全局就近配对，每个出处只用一次。"""
    flat, origin = normalized_text(raw)
    aliases = sorted({row.alias for row in register.rows}, key=lambda name: (-len(name), name))
    occupied = []

    def overlap(begin, end):
        return any(begin < taken_end and end > taken_begin for taken_begin, taken_end in occupied)

    alias_spans = []
    for name in aliases:
        for begin, end in find_spans(flat, name):
            if overlap(begin, end):
                continue
            occupied.append((begin, end))
            alias_spans.append((begin, end, name))
    alias_spans.sort()

    provenance_terms = sorted({row.provenance for row in register.rows}, key=lambda name: (-len(name), name))
    source_spans = []
    for source in provenance_terms:
        source_spans.extend((begin, end, source) for begin, end in find_spans(flat, source))
    source_spans.sort()

    assignments = {}
    if len(alias_spans) == 1 and source_spans:
        begin, end, _ = alias_spans[0]
        nearest = min(range(len(source_spans)),
                      key=lambda index: (min(abs(source_spans[index][0] - end),
                                             abs(begin - source_spans[index][1])),
                                         0 if source_spans[index][0] >= end else 1,
                                         source_spans[index][0]))
        assignments[nearest] = 0
    elif alias_spans and source_spans:
        options = []
        for alias_index, (begin, end, _) in enumerate(alias_spans):
            for source_index, (source_begin, source_end, _) in enumerate(source_spans):
                distance = min(abs(source_begin - end), abs(begin - source_end))
                options.append((distance, source_index, alias_index))
        used_aliases = set()
        for _, source_index, alias_index in sorted(options):
            if source_index in assignments or alias_index in used_aliases:
                continue
            assignments[source_index] = alias_index
            used_aliases.add(alias_index)

    mentions = []
    for alias_index, (begin, end, name) in enumerate(alias_spans):
        chosen = next((source_index for source_index, owner in assignments.items()
                       if owner == alias_index), None)
        provenance = source_spans[chosen][2] if chosen is not None else None
        mentions.append(Mention(name, provenance, origin[begin][0], origin[end - 1][1]))
    return mentions


def _resolve_one(mention, register, visible_ids):
    matches = register.lookup(mention.alias)
    if mention.provenance is None:
        targets = tuple(sorted({row.score_id for row in matches}))
        if len(targets) == 1:
            score_id = targets[0]
            if score_id not in visible_ids:
                return TitleResolution(mention.alias, None, (mention.start, mention.end),
                                       '目标谱面未生效', None, targets,
                                       {'score_id': score_id})
            return TitleResolution(mention.alias, None, (mention.start, mention.end),
                                   '旧名认谱', score_id, targets, {})
        return TitleResolution(mention.alias, None, (mention.start, mention.end),
                               '旧名撞名', None, targets,
                               {'登记出处': sorted({row.provenance for row in matches})})

    sourced = tuple(row for row in matches if row.provenance == mention.provenance)
    if not sourced:
        return TitleResolution(mention.alias, mention.provenance, (mention.start, mention.end),
                               '出处不符', None, (),
                               {'登记出处': sorted({row.provenance for row in matches})})
    targets = tuple(sorted({row.score_id for row in sourced}))
    if len(targets) > 1:
        return TitleResolution(mention.alias, mention.provenance, (mention.start, mention.end),
                               '旧名撞名', None, targets,
                               {'登记出处': sorted({row.provenance for row in matches})})
    score_id = targets[0]
    if score_id not in visible_ids:
        return TitleResolution(mention.alias, mention.provenance, (mention.start, mention.end),
                               '目标谱面未生效', None, targets, {'score_id': score_id})
    return TitleResolution(mention.alias, mention.provenance, (mention.start, mention.end),
                           '旧名认谱', score_id, targets, {})


def resolve_mentions(mentions, register, visible_ids):
    seen = set()
    resolutions = []
    for mention in mentions:
        if mention.key() in seen:
            continue
        seen.add(mention.key())
        resolutions.append(_resolve_one(mention, register, visible_ids))
    return tuple(resolutions)
