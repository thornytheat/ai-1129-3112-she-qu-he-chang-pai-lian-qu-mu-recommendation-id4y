from .contracts import RequestError, RehearsalBrief
from .parsing import MAX_TEXT, instant, fragments, tokenize, typed


FIELD_RULES = {'style': ('tags', '需要曲风'),
 'voices': ('tags', '在册声部'),
 'low': ('int', '团员最低 MIDI 音高'),
 'high': ('int', '团员最高 MIDI 音高'),
 'budget': ('int', '可排练分钟'),
 'license': ('text', '使用范围')}
BUSINESS_LIMITS = {'low': (0, 127), 'high': (0, 127), 'budget': (1, 720)}


def parse(payload):
    if not isinstance(payload,dict):
        raise RequestError({'request':'请求应为对象'})
    problems={}
    text=payload.get('text','')
    top_k=payload.get('top_k',8)
    ensemble_profile=payload.get('criteria')
    if not isinstance(text,str) or len(text)>MAX_TEXT:
        problems['text']=f'查询文本不得超过 {MAX_TEXT} 字符'
    if type(top_k) is not int or not 1<=top_k<=30:
        problems['top_k']='应为 1 至 30 的整数'
    try:
        moment=instant(payload.get('as_of'))
    except ValueError as error:
        problems['as_of']=str(error)
    if not isinstance(ensemble_profile,dict):
        raise RequestError({**problems,'criteria':'业务条件应为对象'})
    values={}
    for key,(kind,label) in FIELD_RULES.items():
        if key not in ensemble_profile:
            problems[key]=f'缺少{label}'
            continue
        try:
            values[key]=typed(ensemble_profile[key],kind)
        except ValueError as error:
            problems[key]=f'{label}{error}'
    for key,(lower,upper) in BUSINESS_LIMITS.items():
        if key in values and not lower<=values[key]<=upper:
            problems[key]=f'{FIELD_RULES[key][1]}应在 {lower} 到 {upper} 之间'
    for extra in sorted(ensemble_profile.keys()-FIELD_RULES.keys()):
        problems[extra]='未知业务条件'
    if problems:
        raise RequestError(problems)
    verify_business_fields(values)
    return RehearsalBrief(text,moment,values,tokenize(text),top_k)


def describe_request(request):
    return {'text':request.text,'as_of':request.as_of.isoformat(),'top_k':request.top_k,
            'criteria':request.ensemble_profile,'terms':[{'term':span.term,'offset':[span.start,span.end],
             'excerpt':span.excerpt(request.text)} for span in request.terms]}


def verify_business_fields(business):
    invalid={}
    if business['low']>business['high']:
        invalid['high']='最高团员音高不得低于最低音高'
    if set(business['voices'])-set('SATB'):
        invalid['voices']='声部仅接受 S、A、T、B'
    if invalid:
        raise RequestError(invalid)
