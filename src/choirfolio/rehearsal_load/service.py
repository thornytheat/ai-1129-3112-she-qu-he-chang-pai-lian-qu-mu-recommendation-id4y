from collections import Counter
from dataclasses import replace
from math import isfinite

from .contracts import RehearsalOption, Selection
from .scoring import utility, postprocess

BUSINESS_MIX=0.87
REPEAT_COST=0.03


def scored(voice_check,request):
    strength,new_evidence=utility(voice_check.business_row,request.ensemble_profile,voice_check.evidence)
    if not isfinite(strength) or not 0<=strength<=1+1e-10:
        raise ValueError(f'业务得分超出范围 {voice_check.key}')
    combined=BUSINESS_MIX*strength+(1-BUSINESS_MIX)*voice_check.relevance
    return RehearsalOption(voice_check.key,voice_check.title,voice_check.group,voice_check.revision,combined,
                  voice_check.relevance,strength,{**voice_check.evidence,**new_evidence})


def marginal(rehearsal_pick,counts):
    repeats=counts[rehearsal_pick.group]
    return rehearsal_pick.score/(1+REPEAT_COST*repeats)


def select(request,eligible):
    remaining=[scored(voice_check,request) for voice_check in eligible.admitted]
    groups=Counter()
    ordered=[]
    while remaining:
        best=min(remaining,key=lambda rehearsal_pick:(-marginal(rehearsal_pick,groups),-rehearsal_pick.utility,rehearsal_pick.key))
        score=marginal(best,groups)
        ordered.append(replace(best,score=score,evidence={**best.evidence,'same_source_before':groups[best.group]}))
        groups[best.group]+=1
        remaining.remove(best)
    top=tuple(ordered[:request.top_k]); alternatives=tuple(ordered[request.top_k:])
    voice_check=postprocess(top,request.ensemble_profile)
    return Selection(top,alternatives,voice_check)


def text_baseline(eligible,recall,top_k):
    allowed={rehearsal_pick.key for rehearsal_pick in eligible.admitted}
    return [key for key in recall.channels.get('text',()) if key in allowed][:top_k]


TRADEOFF_FIELDS = (('range_margin', 'vocal_headroom'), ('rehearsal_minutes', 'rehearsal_needed'))


def shortlist_tradeoffs(selection):
    cards=[]
    offering=selection.ordered
    for idea in offering:
        entry={'candidate':idea.key,'group':idea.group}
        for key, label in TRADEOFF_FIELDS:
            entry[label]=idea.evidence[key]
        entry['rank_score']=round(idea.score,6)
        entry['business_weight']=round(idea.utility,6)
        cards.append(entry)
    if not offering:
        return {'leading':None,'score_margin':None,'review_options':[]}
    lead,*remaining=offering
    margin=max(0,lead.score-remaining[0].score) if remaining else None
    return {'leading':lead.key,'score_margin':round(margin,6) if margin is not None else None,
            'review_options':cards,'fallback_sources':sorted({rehearsal_pick.group for rehearsal_pick in remaining if rehearsal_pick.group!=lead.group})}
