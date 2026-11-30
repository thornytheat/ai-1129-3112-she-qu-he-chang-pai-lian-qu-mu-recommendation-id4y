from collections import defaultdict
from dataclasses import asdict
from hashlib import sha256
import json
from .contracts import RepertoireFunnel
from .metrics import aggregate,judgments,measure


def trace(form,ledger,titles,matches,decisions,listings):
    accepted={rehearsal_pick.key for rehearsal_pick in decisions.admitted}
    refused={rehearsal_pick.key for rehearsal_pick in decisions.rejected}
    returned=[listing.key for listing in listings.ordered]
    held=[listing.key for listing in listings.alternatives]
    recalled={rehearsal_pick.key for rehearsal_pick in matches.results}
    if recalled!=(accepted|refused):
        raise ValueError('审核候选未对应召回记录')
    groups={'available':len(ledger.rows),'recalled':len(matches.results),'admitted':len(accepted),
            'shown':len(returned),'isolated':len(ledger.isolated)}
    fan=RepertoireFunnel(**groups)
    fan.verify()
    if accepted&refused or len(accepted)+len(refused)!=fan.recalled:
        raise ValueError('漏斗未能对账')
    if set(returned+held)!=accepted or len(returned+held)!=len(accepted):
        raise ValueError('展示集与准入集不相符')
    causes=defaultdict(int)
    for result in decisions.rejected:
        causes[result.reasons[0]]+=1
    source=json.dumps(form.ensemble_profile,sort_keys=True,ensure_ascii=False)
    resolved=list(titles.resolved_ids)
    record=sha256()
    for value in (ledger.stamp,titles.register.stamp,form.as_of.isoformat(),form.text,source,
                  str(form.top_k),json.dumps(returned),json.dumps(resolved)):
        raw=value.encode('utf-8')
        record.update(len(raw).to_bytes(4,'big'))
        record.update(raw)
    return {'rehearsal_list_id':record.hexdigest()[:16],'status':fan.status,'counts':groups,
            'first_causes':dict(causes),'legacy_resolved':len(resolved),
            'legacy_mentions':len(titles.mentions),
            'not_recalled':fan.available-fan.recalled,'not_shown':len(held),
            'selection_order':returned,'snapshot_stamp':ledger.stamp}


def evaluate_results(observed,samples,cutoff):
    scorebook={}
    for sample in samples:
        matches=observed[sample['key']]
        expected=judgments(sample['label'],sample['judgments'])
        scorebook[sample['key']]=measure([score_sheet['id'] for score_sheet in matches['results']],matches['baseline'],expected,cutoff)
    return aggregate(list(scorebook.values()))
