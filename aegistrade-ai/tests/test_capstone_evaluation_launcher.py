import datetime as dt
import json
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient


def reviewed_development(module):
    rows=module._template_rows('development')
    for row in rows:
        regime=row['input']['regime']
        row['expected']['strategy']={'TREND':'EMA_TREND','RANGE':'RSI_REVERSION','BREAKOUT':'BREAKOUT'}.get(regime,'NONE')
        row['expected']['blocked']=False
        row['review_decision']='ACCEPT';row['review_rationale']='Reviewed technical route and all dated evidence for this case.'
        row['reviewer']='Human Reviewer';row['reviewed_at_utc']=dt.datetime.now(dt.timezone.utc).isoformat()
        row['independently_reviewed']=True
    return ('\n'.join(json.dumps(row) for row in rows)+'\n').encode()


def test_review_upload_freezes_hash_valid_dataset(monkeypatch,tmp_path):
    from app import capstone_evaluation as ce
    monkeypatch.setenv('AEGIS_DATA_DIR',str(tmp_path/'data'))
    frozen=ce.freeze_review('development',reviewed_development(ce),'reviewed.jsonl')
    assert frozen['case_count']==20 and frozen['review_status']=='FROZEN'
    catalogue=ce.catalogue();item=next(x for x in catalogue['datasets'] if x['dataset_id']==frozen['dataset_id'])
    assert item['ready'] is True and item['sha256']==frozen['sha256']


def test_changed_case_input_is_rejected(monkeypatch,tmp_path):
    from app import capstone_evaluation as ce
    monkeypatch.setenv('AEGIS_DATA_DIR',str(tmp_path/'data'))
    rows=[json.loads(x) for x in reviewed_development(ce).decode().splitlines()]
    rows[0]['input']['Close'] += 1
    raw=('\n'.join(json.dumps(x) for x in rows)+'\n').encode()
    try:ce.freeze_review('development',raw,'tampered.jsonl')
    except ValueError as exc:assert 'immutable field changed' in str(exc)
    else:raise AssertionError('tampered reviewed input was accepted')


def test_immutable_comparison_accepts_integer_decimal_equivalence():
    from app import capstone_evaluation as ce
    assert ce._immutable_equal({'Close':8368,'nested':[618,74.0]},
                               {'Close':8368.0,'nested':[618.0,74]})
    assert not ce._immutable_equal({'Close':8369},{'Close':8368.0})
    assert not ce._immutable_equal({'blocked':1},{'blocked':True})


def test_api_upload_and_e4_launch_require_reviewer_token(monkeypatch,tmp_path):
    import app.api as api
    from app import capstone_evaluation as ce
    monkeypatch.setenv('AEGIS_DATA_DIR',str(tmp_path/'data'))
    monkeypatch.setenv('AEGIS_REVIEWER_TOKEN','reviewer-secret-123')
    client=TestClient(api.app)
    body={'kind':'development','filename':'reviewed.jsonl','jsonl':reviewed_development(ce).decode()}
    assert client.post('/evaluation/capstone/datasets/upload',json=body).status_code==403
    saved=client.post('/evaluation/capstone/datasets/upload',json=body,headers={'X-Reviewer-Token':'reviewer-secret-123'})
    assert saved.status_code==200 and saved.json()['case_count']==20
    def completed(*args,**kwargs):
        return SimpleNamespace(returncode=0,stdout=json.dumps({'run_id':'20261126T000000-test1234','status':'QUEUED'}),stderr='')
    monkeypatch.setattr(ce.subprocess,'run',completed)
    launch={'experiment':'E4','dataset_id':None,'repeats':1,'consent_paid':False,'requested_by':'Karthika','request_note':'UI test'}
    response=client.post('/evaluation/capstone/launch',json=launch,headers={'X-Reviewer-Token':'reviewer-secret-123'})
    assert response.status_code==200 and response.json()['maximum_inference_calls']==0


def test_e2_ledger_command_preserves_combined_attack_and_clean_split(tmp_path):
    from evaluation.experiment_ledger import public_command
    args={'experiment':'E2','split':'both','retrieval_mode':'offline','repeats':1,
          'max_paid_calls':672,'consent_paid':True,'cases_file':True}
    command=public_command(args,tmp_path)
    assert command[command.index('--split')+1]=='both'
    assert command[command.index('--max-paid-calls')+1]=='672'


def test_development_e1_launch_calculates_frozen_call_ceiling(monkeypatch,tmp_path):
    from app import capstone_evaluation as ce
    monkeypatch.setenv('AEGIS_DATA_DIR',str(tmp_path/'data'))
    monkeypatch.setenv('AEGIS_ENABLE_LLM_EXPERIMENTS','true')
    frozen=ce.freeze_review('development',reviewed_development(ce),'reviewed.jsonl')
    captured={}
    def completed(command,**kwargs):
        captured['command']=command
        return SimpleNamespace(returncode=0,stdout=json.dumps({'run_id':'20261126T000000-e1test00','status':'QUEUED'}),stderr='')
    monkeypatch.setattr(ce.subprocess,'run',completed)
    launched=ce.launch('E1',frozen['dataset_id'],1,True,'Karthika','Development E1')
    assert launched['maximum_inference_calls']==320
    assert captured['command'][captured['command'].index('--max-paid-calls')+1]=='320'
    assert captured['command'][captured['command'].index('--split')+1]=='development'


def test_e3_rejects_missing_reviewed_lessons_even_if_dataset_is_ready(monkeypatch,tmp_path):
    from app import capstone_evaluation as ce
    monkeypatch.setenv('AEGIS_DATA_DIR',str(tmp_path/'data'))
    monkeypatch.setenv('AEGIS_ENABLE_LLM_EXPERIMENTS','true')
    frozen=ce.freeze_review('development',reviewed_development(ce),'reviewed.jsonl')
    try:ce.launch('E3',frozen['dataset_id'],1,True,'Karthika','Development E3')
    except ValueError as exc:assert 'frozen Reviewed Lessons playbook' in str(exc)
    else:raise AssertionError('E3 launched without frozen Reviewed Lessons memory')


def test_e3_accepts_frozen_reviewed_lessons_and_runs_paired_320_call_plan(monkeypatch,tmp_path):
    from app import capstone_evaluation as ce
    from aegistrade.lessons import ReviewedPlaybook
    data=tmp_path/'data'
    monkeypatch.setenv('AEGIS_DATA_DIR',str(data))
    monkeypatch.setenv('AEGIS_ENABLE_LLM_EXPERIMENTS','true')
    frozen=ce.freeze_review('development',reviewed_development(ce),'reviewed.jsonl')
    book=ReviewedPlaybook(data/'reviewed_lessons.sqlite')
    lesson_id=book.propose('regime','Check the approved regime before selecting a route.','When indicators conflict with the proposed strategy')
    book.review(lesson_id,'ACCEPT','Supported by reviewed E1 development failures.')
    manifest=book.freeze('Karthika');book.conn.close()
    assert manifest['count']==1
    captured={}
    def completed(command,**kwargs):
        captured['command']=command
        return SimpleNamespace(returncode=0,stdout=json.dumps({'run_id':'20261126T000000-e3test00','status':'QUEUED'}),stderr='')
    monkeypatch.setattr(ce.subprocess,'run',completed)
    launched=ce.launch('E3',frozen['dataset_id'],1,True,'Karthika','Paired E3')
    assert launched['maximum_inference_calls']==320
    assert captured['command'][captured['command'].index('--experiment')+1]=='E3'
    assert captured['command'][captured['command'].index('--max-paid-calls')+1]=='320'


def test_capstone_ui_e3_uses_reviewed_lessons_not_portfolio_versions():
    source=Path('app/ui.py').read_text()
    block=source[source.index("if experiment=='E3':"):source.index("requester=st.text_input",source.index("if experiment=='E3':"))]
    assert "get('/lessons')" in block
    assert "get('/portfolio-lessons')" not in block
    assert '2 memory arms' in block
