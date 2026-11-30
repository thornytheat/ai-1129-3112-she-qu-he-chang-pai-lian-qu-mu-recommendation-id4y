from ..rehearsal_brief.service import tokenize
from collections import Counter
from math import exp
from math import log1p,sqrt


def lexical(request, records):
    if not request.terms:
        return {}
    documents={record.key:Counter(span.term for span in tokenize(record.index_text+' '+record.title)) for record in records}
    document_frequency=Counter(term for document in documents.values() for term in document)
    count=len(documents)
    idf={term:1+log1p(count/(1+df)) for term,df in document_frequency.items()}
    query=Counter(span.term for span in request.terms)
    vector={term:(1+log1p(tf))*idf.get(term,1) for term,tf in query.items()}
    norm=sqrt(sum(x*x for x in vector.values()))
    scores={}
    for key,terms in documents.items():
        other={term:(1+log1p(tf))*idf[term] for term,tf in terms.items()}
        numer=sum(vector[term]*other[term] for term in sorted(vector.keys()&other.keys()))
        if numer:
            scores[key]=numer/(norm*sqrt(sum(x*x for x in other.values())))
    if any(not 0<=value<=1.60 for value in scores.values()):
        raise ValueError("关键词评分超出预期范围")
    return scores


def tonal_margin(score_sheet,request):
    return min(score_sheet['floor']-request['low'],request['high']-score_sheet['ceiling'])


def signal(score_sheet,request,world):
    shared=set(request['style']).intersection(score_sheet['genre'])
    margin=tonal_margin(score_sheet,request)
    voices=set(score_sheet['parts']).difference(request['voices'])
    return len(shared)/max(1,len(set(request['style'])))+.5*exp(-max(0,-margin)/3), {
        'style_matches':sorted(shared),'range_margin':margin,'missing_voices':sorted(voices),'floor_note':score_sheet['floor'],
        'ceiling_note':score_sheet['ceiling'],'part_names':score_sheet['parts'],'rehearsal_minutes':score_sheet['minutes'],'language':score_sheet['language']}
