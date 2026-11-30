def screen(score_sheet,request,context):
    public=request['license']=='公开'; supported=request['license'] in ('公开','团内')
    checks=[(bool(context['style_matches']),'曲风不符'),(context['range_margin']>=0,'音域超出团员范围'),
            (not context['missing_voices'],'欠缺必要声部'),(score_sheet['minutes']<=request['budget'],'排练时长超限'),
            (supported and (not public or score_sheet['license']=='公开'),'谱面限内部使用')]
    return [reason for result,reason in checks if not result]


def collection_requirements(score_sheet, ensemble_profile, context):
    return {'extend_lower_by_semitones':max(0,ensemble_profile['low']-score_sheet['floor']),
            'extend_upper_by_semitones':max(0,score_sheet['ceiling']-ensemble_profile['high']),
            'rehearsal_deficit_min':max(0,score_sheet['minutes']-ensemble_profile['budget']),
            'license_available':score_sheet['license']}
