from typing import Annotated,Literal
from functools import partial

from fastapi import APIRouter,Body,FastAPI,HTTPException,Query
from fastapi.responses import JSONResponse

from .flow import DEFAULT_BOOK,run_search,replay
from .settings import TITLE, ROLE, FORM, SCENARIO, WORKBENCH, alias_records, case_records, source_records
from .rehearsal_brief.contracts import RequestError
from .rehearsal_brief.service import FIELD_RULES,describe_request,parse
from .score_library.service import snapshot
from .legacy_titles.service import confirm_resolution

app=FastAPI(title=TITLE,description=SCENARIO,redoc_url=None)
search_router=APIRouter(prefix='/api/v1',tags=[FORM])
review_router=APIRouter(prefix='/api/v1',tags=['复核与离线评估'])
Stage=Literal['request','snapshot','legacy_titles','recall','eligibility','ranking','audit']


@app.exception_handler(RequestError)
def invalid_form(request,error):
    return JSONResponse({'code':'REQUEST_INVALID','fields':error.errors},status_code=422)


@app.get('/healthz',tags=['服务状态'])
def health_check():
    return dict(status='ok',service=TITLE,records_loaded=len(source_records()),
                alias_records_loaded=len(alias_records()))


@search_router.get('/schema')
def schema():
    forms=[dict(name=key,type=trait,label=title) for key,(trait,title) in FIELD_RULES.items()]
    return dict(form=FORM,title=TITLE,fields=forms)


@review_router.get('/cases')
def stored_forms():
    return [{key:value for key,value in sample.items() if key!='judgments'} for sample in case_records()]


def run_stage(phase,external:Annotated[dict,Body(description=FORM)]):
    if phase=='request':
        return describe_request(parse(external))
    return run_search(external,source_records(),alias_records(),DEFAULT_BOOK).stage(phase)


for slug,step in (('rehearsal_brief', 'request'), ('score_library', 'snapshot'),
                  ('legacy_titles', 'legacy_titles'),
                  ('repertoire_neighbors', 'recall'), ('voice_coverage', 'eligibility'),
                  ('rehearsal_load', 'ranking'), ('conductor_notes', 'audit'),
                  ('search', 'audit')):
    action=partial(run_stage,step)
    search_router.add_api_route('/'+slug,action,methods=['POST'],name=slug,operation_id=slug)


@review_router.get('/cases/{key}/result')
def stored_result(key:str,stage:Stage='audit'):
    selected=next((sample for sample in case_records() if sample['key']==key),None)
    if selected is None:
        raise HTTPException(404,'单据编号不存在')
    return run_stage(stage,selected['request'])


@review_router.post('/legacy_titles/confirm')
def confirm_choice(payload:Annotated[dict,Body(description='旧谱名确认')]):
    required=('request','alias','score_id')
    missing=[key for key in required if key not in payload]
    if missing:
        raise HTTPException(422,f'缺少字段: {missing}')
    provenance=payload.get('provenance')
    if provenance is not None and not isinstance(provenance,str):
        raise HTTPException(422,'出处应为文本或 null')
    try:
        ticket=parse(payload['request'])
        view=snapshot(source_records(),ticket.as_of)
        sheet_id=confirm_resolution(ticket,view,alias_records(),DEFAULT_BOOK,
                                    str(payload['alias']),provenance,str(payload['score_id']))
    except RequestError as error:
        return JSONResponse({'code':'REQUEST_INVALID','fields':error.errors},status_code=422)
    except ValueError as error:
        raise HTTPException(422,str(error))
    return {'sheet_id':sheet_id,'alias':str(payload['alias']),
            'provenance':provenance,'score_id':str(payload['score_id']),'status':'已确认'}


@review_router.get('/evaluate')
def benchmark(cutoff:Annotated[int,Query(ge=1,le=30)]=5):
    feed=source_records()
    return replay(case_records(),feed,cutoff)


app.include_router(search_router)
app.include_router(review_router)
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app.mount('/assets',StaticFiles(directory=WORKBENCH/'assets'),name='assets')

@app.get('/',include_in_schema=False)
def workbench():
    return FileResponse(WORKBENCH/'index.html')
