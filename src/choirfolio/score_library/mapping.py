from contextlib import closing
from sqlite3 import connect
from datetime import timezone
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
import hashlib
import json
import math

from .contracts import Isolation, ScoreEdition, RepertoireRegister

SCHEMA = {'genre': ['text'],
 'parts': ['text'],
 'floor': 'int',
 'ceiling': 'int',
 'minutes': 'int',
 'license': 'text',
 'unison': 'number',
 'language': 'text'}


def utc(value):
    if not isinstance(value,str):
        raise ValueError('记录缺少带时区时间')
    when=datetime.fromisoformat(value.replace('Z','+00:00'))
    if when.utcoffset() is None:
        raise ValueError('记录时间无时区')
    return when


def canonical(data):
    return json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)


def matches(value, spec):
    if spec == 'bool':
        return type(value) is bool
    if spec == 'int':
        return type(value) is int and 0<=value<=1_000_000_000
    if spec == 'number':
        return type(value) in (float,int) and math.isfinite(value) and 0<=value<=1_000_000_000
    if spec == 'text':
        return isinstance(value,str) and 0<len(value.strip())<=640
    if isinstance(spec,list) and isinstance(value,list):
        return len(value)<=48 and all(matches(rehearsal_pick,spec[0]) for rehearsal_pick in value)
    if isinstance(spec,tuple) and isinstance(value,list):
        return len(value)==len(spec) and all(matches(rehearsal_pick,rules) for rehearsal_pick,rules in zip(value,spec))
    return False


def record(key, payload, published, start, end):
    details=payload.get('facts')
    if not isinstance(details,dict) or any(not matches(details.get(field),typ) for field,typ in SCHEMA.items()):
        raise ValueError('业务字段缺失或类型异常')
    clean={field:details[field] for field in SCHEMA}
    errors=verify_facts(clean)
    if errors:
        raise ValueError('、'.join(errors))
    metadata=[payload.get(field) for field in ('title','index_text','group')]
    if not all(matches(value,'text') for value in metadata):
        raise ValueError('缺少名称、检索文本或来源')
    return ScoreEdition(key,payload['revision'],published,start,end,payload['status'],*metadata,clean)





LATEST_ROWS='''
    SELECT entity, signed, fingerprint, live_from, live_to, payload
    FROM (
        SELECT *, DENSE_RANK() OVER (PARTITION BY entity ORDER BY revision DESC, signed DESC) AS precedence
        FROM revisions WHERE signed <= ? AND live_from <= ? AND (live_to IS NULL OR ? < live_to)
    ) AS effective
    WHERE precedence=1 ORDER BY entity, fingerprint
'''


def staging_rows(source, flags, moment):
    for entry in source:
        entity=entry.get('id') if isinstance(entry,dict) else None
        if not matches(entity,'text'):
            flags.add(('未标识记录','标识缺失'))
            continue
        try:
            signed=utc(entry.get('published_at'))
            if signed>moment:
                continue
            begin=utc(entry.get('effective_from'))
            expire=utc(entry['effective_to']) if entry.get('effective_to') is not None else None
            revision=entry.get('revision')
            if expire is not None and expire<=begin:
                raise ValueError('生效区间倒置')
            if type(revision) is not int or revision<1 or entry.get('status') not in ('live','retired'):
                raise ValueError('修订或状态无效')
            payload=canonical(entry)
            stamp=lambda dt:dt.astimezone(timezone.utc).isoformat()
            yield entity,revision,stamp(signed),stamp(begin),stamp(expire) if expire else None,hashlib.sha256(payload.encode()).hexdigest(),payload
        except (TypeError,ValueError) as problem:
            flags.add((entity,str(problem)))


def materialize(events, moment):
    from itertools import groupby
    issues=set()
    accepted=[]
    with closing(connect(':memory:')) as ledger:
        ledger.execute('CREATE TABLE revisions(entity, revision, signed, live_from, live_to, fingerprint, payload)')
        ledger.executemany('INSERT INTO revisions VALUES (?, ?, ?, ?, ?, ?, ?)',staging_rows(events,issues,moment))
        now=moment.astimezone(timezone.utc).isoformat()
        cursor=ledger.execute(LATEST_ROWS,(now,now,now))
        for entity,score_source in groupby(cursor,key=lambda score_sheet:score_sheet[0]):
            choices={rev[2]:rev for rev in score_source}
            if len(choices)>1:
                issues.add((entity,'同一修订存在冲突'))
                continue
            _,signed,checksum,begin,expire,payload=choices.popitem()[1]
            data=json.loads(payload)
            if data['status']=='retired':
                issues.add((entity,'已下架'))
                continue
            try:
                accepted.append(record(entity,data,utc(signed),utc(begin),utc(expire) if expire else None))
            except ValueError as error:
                issues.add((entity,str(error)))
    fingerprint=hashlib.sha256(canonical([(a.key,a.revision,a.title,a.group,a.index_text,a.facts) for a in accepted]).encode()).hexdigest()
    return RepertoireRegister(tuple(accepted),tuple(Isolation(*entry) for entry in sorted(issues)),fingerprint)


def verify_facts(score_sheet):
    checks=[(0<=score_sheet['floor']<=score_sheet['ceiling']<=127,'谱面音域有误'),
            (set(score_sheet['parts'])<=set('SATB') and bool(score_sheet['parts']),'未知声部'),
            (0<=score_sheet['unison']<=1,'同度比例有误'),
            (score_sheet['license'] in ('团内','公开'),'授权值非法')]
    return [label for allowed,label in checks if not allowed]
