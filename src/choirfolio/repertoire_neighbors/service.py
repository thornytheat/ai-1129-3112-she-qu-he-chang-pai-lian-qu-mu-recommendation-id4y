from math import isfinite
from .contracts import ScoreCandidate, RecallResult
from .matching import lexical, signal

WEIGHTS={'text': 5, 'domain': 4}
LEGACY_WEIGHTS={'text': 5, 'domain': 4, 'legacy': 18}
CONSTANT=10


def ranked_channel(scores):
    population=sorted((value for value in scores.values() if isfinite(value) and value>0), reverse=True)
    ranks={}
    for ordinal,score in enumerate(population,1):
        ranks.setdefault(score,ordinal)
    return {key:ranks[value] for key,value in sorted(scores.items(),key=lambda cell:(-cell[1] if isfinite(cell[1]) else float('inf'),cell[0])) if value in ranks}


def fuse(sources, weights=None, constant=CONSTANT):
    coefficients=WEIGHTS if weights is None else weights
    total=sum(coefficients.values())
    if constant<0 or total<=0 or not isfinite(total) or min(coefficients.values())<0:
        raise ValueError('融合配置无效')
    votes={name:ranked_channel(values) for name,values in sources.items() if coefficients.get(name,0)>0}
    hits=sorted({key for admitted in votes.values() for key in admitted})
    final={}; reasons={}
    for key in hits:
        witness={name:placing[key] for name,placing in votes.items() if key in placing}
        final[key]=sum(coefficients[name]*(len(votes[name])+1-pos)/(len(votes[name])) for name,pos in witness.items())/total
        reasons[key]=witness
    return final,reasons,votes


def retrieve(ticket,snapshot,legacy_ids=()):
    catalog=tuple(line.business_row() for line in snapshot.rows)
    visible={asset['id'] for asset in catalog}
    legacy=tuple(dict.fromkeys(legacy_ids))
    outside=[key for key in legacy if key not in visible]
    if outside:
        raise ValueError(f'旧名认领袖出快照外: {outside}')
    match_log={}
    details={}
    for asset in catalog:
        match_log[asset['id']],details[asset['id']]=signal(asset,ticket.ensemble_profile,catalog)
    rankings={'domain':match_log,'text':lexical(ticket,snapshot.rows)}
    if legacy:
        rankings['legacy']={key:1.0 for key in legacy}
    weighted,positions,channels=fuse(rankings,LEGACY_WEIGHTS if legacy else None)
    values=[]
    for key,weight in sorted(weighted.items(),key=lambda cell:(-cell[1],cell[0])):
        found=positions[key]
        magnitudes={name:rankings[name][key] for name in found}
        values.append(ScoreCandidate(key,weight,found,magnitudes,details[key]))
    return RecallResult(tuple(values),{source:tuple(hits) for source,hits in channels.items()},len(catalog))
