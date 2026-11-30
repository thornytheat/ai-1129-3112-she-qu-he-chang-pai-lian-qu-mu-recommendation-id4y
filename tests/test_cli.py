import contextlib
import io
import json

from choirfolio.cli import main
from choirfolio.flow import DEFAULT_BOOK
from choirfolio.settings import case_records


def test_cli_json_success(capsys):
    assert main(['search','primary'])==0
    result=json.loads(capsys.readouterr().out)
    assert result['results']
    assert 'H-3' in result['audit']['selection_order']


def test_cli_unknown_case_is_an_error(capsys):
    assert main(['search','absent'])==2
    captured=capsys.readouterr()
    assert json.loads(captured.err)['code']=='OPERATION_FAILED'
    assert captured.out==''


def test_cli_evaluate(capsys):
    assert main(['evaluate','--cutoff','3'])==0
    result=json.loads(capsys.readouterr().out)
    assert result['cutoff']==3
    assert result['judged']==2


def test_cli_custom_request_does_not_mutate_samples(capsys,tmp_path):
    import choirfolio.settings as settings
    payload=settings.case_records()[0]['request']; payload['top_k']=1
    path=tmp_path/'request.json'
    path.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8')
    assert main(['inspect',str(path)])==0
    result=json.loads(capsys.readouterr().out)
    assert len(result['results'])==1
    assert settings.case_records()[0]['request']['top_k']>1


def test_cli_legacy_stage_outputs_resolution(capsys,tmp_path):
    import choirfolio.settings as settings
    payload={**settings.case_records()[0]['request'],'text':'河岸旧调 北山工坊'}
    path=tmp_path/'legacy.json'
    path.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8')
    assert main(['inspect',str(path),'--stage','legacy_titles'])==0
    view=json.loads(capsys.readouterr().out)
    assert view['resolved_ids']==['H-18']
    assert view['mentions'][0]['status']=='旧名认谱'


def test_cli_confirm_then_retry_keeps_pinned_choice(tmp_path):
    DEFAULT_BOOK.reset()
    payload={**case_records()[0]['request'],'text':'河岸旧调'}
    path=tmp_path/'collision.json'
    path.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8')
    assert main(['confirm',str(path),'--alias','河岸旧调','--score','H-3'])==0
    buffer=io.StringIO()
    with contextlib.redirect_stdout(buffer):
        assert main(['inspect',str(path)])==0
    receipt=json.loads(buffer.getvalue())
    assert receipt['legacy_titles']['mentions'][0]['status']=='确认沿用'
    assert receipt['audit']['selection_order'][0]=='H-3'
    DEFAULT_BOOK.reset()


def test_cli_confirm_rejects_candidate_outside_set(capsys,tmp_path):
    DEFAULT_BOOK.reset()
    payload={**case_records()[0]['request'],'text':'河岸旧调'}
    path=tmp_path/'collision.json'
    path.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8')
    assert main(['confirm',str(path),'--alias','河岸旧调','--score','H-99'])==2
    error=json.loads(capsys.readouterr().err)
    assert error['code']=='OPERATION_FAILED'
    DEFAULT_BOOK.reset()
