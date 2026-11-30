"""旧谱名登记台账的时点重建。"""
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json

from .contracts import AliasEdition, AliasIsolation, AliasRegister

STATUSES = ('live', 'withdrawn')


def utc(value):
    if not isinstance(value, str):
        raise ValueError('登记时间缺失或格式异常')
    when = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if when.utcoffset() is None:
        raise ValueError('登记时间必须含时区')
    return when.astimezone(timezone.utc)


def canonical(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def text_field(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 320


def validate(entry):
    if not isinstance(entry, dict):
        raise ValueError('登记记录应为对象')
    alias_id = entry.get('alias_id')
    if not text_field(alias_id):
        raise ValueError('缺少登记标识')
    revision = entry.get('revision')
    if type(revision) is not int or revision < 1:
        raise ValueError('修订号无效')
    if entry.get('status') not in STATUSES:
        raise ValueError('登记状态无效')
    for field in ('alias', 'provenance', 'score_id'):
        if not text_field(entry.get(field)):
            raise ValueError(f'缺少{field}')
    published = utc(entry.get('published_at'))
    begin = utc(entry.get('effective_from'))
    expire = utc(entry['effective_to']) if entry.get('effective_to') is not None else None
    if expire is not None and expire <= begin:
        raise ValueError('生效区间倒置')
    return AliasEdition(alias_id.strip(), revision, published, begin, expire,
                        entry['status'], entry['alias'].strip(),
                        entry['provenance'].strip(), entry['score_id'].strip())


def build_alias_register(entries, moment):
    """按查询时点重建有效登记；与输入顺序无关。"""
    if not isinstance(entries, (list, tuple)) or len(entries) > 5000:
        raise ValueError('旧谱名登记必须是最多 5000 条的列表')
    now = moment.astimezone(timezone.utc)
    staged = defaultdict(list)
    issues = set()
    for entry in entries:
        alias_id = entry.get('alias_id') if isinstance(entry, dict) else None
        try:
            edition = validate(entry)
        except (TypeError, ValueError) as problem:
            issues.add((alias_id if isinstance(alias_id, str) and alias_id.strip() else '未标识登记',
                        str(problem)))
            continue
        if edition.published > now:
            continue
        if not (edition.active_from <= now and (edition.active_to is None or now < edition.active_to)):
            continue
        fingerprint = hashlib.sha256(canonical(entry).encode()).hexdigest()
        staged[edition.alias_id].append((edition, fingerprint))

    accepted = []
    for alias_id, versions in staged.items():
        precedence = max(version[0].revision for version in versions)
        leading = [version for version in versions if version[0].revision == precedence]
        published_at = max(version[0].published for version in leading)
        leading = [version for version in leading if version[0].published == published_at]
        if len({fingerprint for _, fingerprint in leading}) > 1:
            issues.add((alias_id, '同一修订存在冲突'))
            continue
        edition, _ = leading[0]
        if edition.status == 'withdrawn':
            issues.add((alias_id, '已停用'))
            continue
        accepted.append(edition)

    accepted.sort(key=lambda item: (item.alias, item.provenance, item.score_id, item.alias_id))
    digest = hashlib.sha256(canonical([
        (item.alias_id, item.revision, item.alias, item.provenance, item.score_id)
        for item in accepted]).encode()).hexdigest()
    return AliasRegister(tuple(accepted),
                         tuple(AliasIsolation(*item) for item in sorted(issues)), digest)
