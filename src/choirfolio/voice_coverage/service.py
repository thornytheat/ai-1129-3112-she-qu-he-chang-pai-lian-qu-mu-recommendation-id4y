from collections import Counter
from .contracts import VoiceDecision, Eligibility
from .rules import screen,collection_requirements


def verdict(brief,record,hit):
    facts=record.business_row()
    annotated=dict(hit.evidence)
    why=screen(facts,brief,annotated)
    payload={'key':record.key,'title':record.title,'revision':record.revision,'group':record.group,
             'relevance':hit.relevance,'business_row':facts,'evidence':annotated}
    if why:
        annotated['review_requirements']=collection_requirements(facts,brief,annotated)
    return VoiceDecision(reasons=tuple(dict.fromkeys(why)),**payload)


def assess(ticket,view,candidates):
    source={event.key:event for event in view.rows}
    keys=[repertoire_option.key for repertoire_option in candidates.results]
    if len(set(keys))!=len(keys):
        raise ValueError('重复候选未能进入资格审查')
    external=set(keys)-source.keys()
    if external:
        raise ValueError('候选违反快照可见性')
    permitted=[]; omitted=[]
    for hit in candidates.results:
        voice_check=verdict(ticket.ensemble_profile,source[hit.key],hit)
        (permitted if not voice_check.reasons else omitted).append(voice_check)
    return Eligibility(tuple(permitted),tuple(omitted))


def rejection_summary(evidence):
    invalid=evidence.rejected
    principal=Counter(score_sheet.reasons[0] for score_sheet in invalid)
    all_flags=Counter(reason for score_sheet in invalid for reason in score_sheet.reasons)
    scalar={'candidate_count':evidence.considered,'passed_count':len(evidence.admitted),'rejected_count':len(invalid)}
    return dict(scalar,first_cause=dict(principal),all_causes=dict(all_flags),multi_cause=sum(len(score_sheet.reasons)>1 for score_sheet in invalid))


def compatible_ids(evidence):
    return tuple(value.key for value in evidence.admitted)

REVIEW_DIMENSIONS = {'演唱条件': ['音域超出团员范围', '欠缺必要声部', '排练时长超限'], '谱面使用': ['曲风不符', '谱面限内部使用']}


def review_matrix(batch):
    groups={}
    dimensions={reason:dimension for dimension,reasons in REVIEW_DIMENSIONS.items() for reason in reasons}
    for outcome in batch.rejected:
        if not outcome.reasons:
            continue
        for reason in outcome.reasons:
            category=dimensions.get(reason,'需人工复核')
            record=groups.setdefault(category,{'records':set(),'reasons':set(),'critical':[]})
            record['records'].add(outcome.key)
            record['reasons'].add(reason)
            if reason==outcome.reasons[0]:
                record['critical'].append(outcome.key)
    return [{'domain':name,'candidate_ids':sorted(evidence['records']),'reasons':sorted(evidence['reasons']),
             'primary_count':len(evidence['critical']),
             'related_count':len(evidence['records']),
             'needs_joint_review':len(evidence['reasons'])>1,
             'all_records_blocked':len(evidence['critical'])==len(evidence['records']),
             'first_blocked_ids':sorted(evidence['critical'])} for name,evidence in sorted(groups.items())]
