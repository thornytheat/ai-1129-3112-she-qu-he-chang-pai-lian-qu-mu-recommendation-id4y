def utility(score_sheet,request,context):
    coverage=len(context['style_matches'])/max(1,len(set(request['style'])))
    reserve=(request['budget']-score_sheet['minutes'])/max(1,request['budget'])
    margin=min(5,context['range_margin'])/5
    return .60*coverage+.19*reserve+.13*margin+.08*score_sheet['unison'], {'time_reserve_fraction':reserve,'unison_ratio':score_sheet['unison']}


def postprocess(ranked, request):
    remaining=request['budget']
    chosen=[]
    played=set()
    for score in ranked:
        notes=score.evidence
        amount=notes['rehearsal_minutes']
        if amount>remaining:
            continue
        remaining-=amount
        played.update(notes['part_names'])
        chosen.append({'score':score.key,'minutes':amount,'total_used':request['budget']-remaining})
    return {'rehearsal_plan':chosen,'unused_minutes':remaining,'voices_with_material':sorted(played),
            'voices_needing_music':sorted(set(request['voices'])-played)}
