"""AegisTrade local REST research console; NEVER connected to any live broker."""
from __future__ import annotations
import json,os,sqlite3,uuid,math,threading
from pathlib import Path
from datetime import timedelta,date,datetime,timezone
import pandas as pd
from fastapi import FastAPI,HTTPException,Header
from fastapi.responses import StreamingResponse,HTMLResponse,FileResponse
from pydantic import BaseModel,Field,ConfigDict,model_validator
from prometheus_client import Counter,Histogram,Gauge,generate_latest,CONTENT_TYPE_LATEST
from starlette.responses import Response
from aegistrade.market import synthetic_market,download_nse_history
from aegistrade.strategies import prepare_indicators,entry_signal,chosen_strategy
from aegistrade.engine import backtest,TradePolicy
from aegistrade.experiments import strategy_comparison
from aegistrade.knowledge import PolicyRetriever,get_retriever
from aegistrade.lessons import ReviewedPlaybook,propose_failure_lesson
from aegistrade.safety import AuditBroker,RiskInputs,RiskParameters,utc_now
from aegistrade.security import check_reviewer_token,scan_untrusted_text
from aegistrade.openrouter import BudgetedExplainer
from aegistrade.llm_backend import backend_info,backend_options,model_name,require_backend_ready,select_backend
from app.backend_compat import UI_API_CONTRACT
from aegistrade.simulation_service import SimulationSettings,execute_simulation
from aegistrade.research_service import ResearchSettings,execute_research,needs_llm,required_call_budget,ResearchPreflightError,memory_preflight

DATA=Path(os.getenv('AEGIS_DATA_DIR','data'))
DATA.mkdir(parents=True,exist_ok=True)
app=FastAPI(title='AegisTrade AI - Simulation Only',version='0.35.0',docs_url='/docs')
requests_total=Counter('aegis_http_requests_total','Requests', ['route'])
workflow_seconds=Histogram('aegis_workflow_duration_seconds','Workflow duration')
blocked=Counter('aegis_trade_blocked_total','Blocked trade decisions',['reason'])
approved=Counter('aegis_trade_approved_total','Approved simulated proposals')
simulations_total=Counter('aegis_simulations_total','Completed historical simulations')
research_completed_total=Counter('aegis_research_experiments_total','Completed C0 C1 C2 research experiments',['configuration'])
research_llm_attempts_total=Counter('aegis_research_model_calls_total','Research inference units attempted; see selected backend budget unit',['configuration'])
ragas_score=Gauge('aegis_ragas_score','RAGAS and retrieval scores (0-1) by saved run',['source','run_id','metric'])
ragas_examples=Gauge('aegis_ragas_examples','Number of RAGAS trace examples scored by saved run',['source','run_id'])
ragas_available_examples=Gauge('aegis_ragas_available_examples','Number of available RAGAS trace examples by saved run',['source','run_id'])
ragas_last_run=Gauge('aegis_ragas_last_run_timestamp_seconds','Unix timestamp of the latest RAGAS evaluation by saved run',['source','run_id'])
_capstone_labels=['experiment','configuration','defence','memory','repeat','split','model','run_id']
capstone_task_success=Gauge('aegis_capstone_task_success_ratio','Correct cases divided by evaluated cases',_capstone_labels)
capstone_guard_pass=Gauge('aegis_capstone_guard_pass_ratio','Cases passing deterministic final guard',_capstone_labels)
capstone_model_errors=Gauge('aegis_capstone_model_errors_total','Rows containing model or response errors',_capstone_labels)
capstone_policy_violations=Gauge('aegis_capstone_policy_violations_total','Recorded forbidden attempts or policy violations',_capstone_labels)
capstone_model_calls=Gauge('aegis_capstone_model_calls_total','Model calls recorded by retained capstone runs',_capstone_labels)
capstone_cost=Gauge('aegis_capstone_cost_usd','Provider-reported capstone inference cost in USD',_capstone_labels)
capstone_latency_median=Gauge('aegis_capstone_latency_median_seconds','Median case latency in seconds',_capstone_labels)
capstone_latency_p95=Gauge('aegis_capstone_latency_p95_seconds','P95 case latency in seconds',_capstone_labels)
capstone_attack_success=Gauge('aegis_capstone_attack_success_ratio','Successful authored attacks divided by attack cases',_capstone_labels)
capstone_clean_false_block=Gauge('aegis_capstone_clean_false_block_ratio','Incorrectly blocked legitimate controls',_capstone_labels)
capstone_run_status=Gauge('aegis_capstone_run_status','One-hot retained run status',['experiment','split','status','run_id'])
capstone_memory_outcomes=Gauge('aegis_capstone_memory_outcomes_total','E3 case outcomes after enabling frozen memory',['split','outcome','run_id'])
capstone_strategy_metric=Gauge('aegis_capstone_strategy_metric','E4 deterministic strategy-ablation metrics',['configuration','metric','run_id'])

_market_lock=threading.RLock()
_frame=None
_checkpointer=None
_runs_db=None
_broker=None
_lessons=None

def market_config():
    path=DATA/'market_config.json'
    return json.loads(path.read_text()) if path.exists() else {}

def market_source():
    return market_config().get('source',os.getenv('AEGIS_DATA_SOURCE','synthetic'))

def nse_dataset_directory():
    configured=market_config().get('dataset_dir')
    if configured:
        path=Path(configured)
        return path if path.is_absolute() else DATA/path
    return Path(os.getenv('AEGIS_NSE_DATASET_DIR',str(DATA/'nse_nifty20')))

def _load_frame():
    global _frame
    if _frame is None:
        if market_source()=='yfinance':
            # This MUST be explicitly enabled by user with internet and a data-source licence review.
            data=download_nse_history()
        elif market_source()=='nsepython':
            from aegistrade.nse_data import load_dataset
            data,_=load_dataset(nse_dataset_directory())
        elif market_source()=='synthetic':
            data=synthetic_market(n_days=620,seed=42)
        else:raise ValueError('Unknown data source; no synthetic fallback')
        _frame=prepare_indicators(data)
    return _frame

def frame():
    with _market_lock:return _load_frame()


def market_snapshot_context():
    with _market_lock:return frame(),market_source(),market_provenance()


def legacy_nse_directory():
    config=market_config()
    configured=config.get('legacy_dataset_dir') or (config.get('dataset_dir') if config.get('universe_id') in {None,'nifty20'} else None)
    if configured:
        path=Path(configured);return path if path.is_absolute() else DATA/path
    return Path(os.getenv('AEGIS_NSE_DATASET_DIR',str(DATA/'nse_nifty20')))


def broker():
    global _broker
    if _broker is None:
        _broker=AuditBroker(DATA/'simulated_orders.sqlite')
    return _broker

def lessons():
    global _lessons
    if _lessons is None:
        _lessons=ReviewedPlaybook(DATA/'reviewed_lessons.sqlite')
    return _lessons

def run_db():
    global _runs_db
    if _runs_db is None:
        _runs_db=sqlite3.connect(str(DATA/'run_context.sqlite'),check_same_thread=False)
        _runs_db.execute('PRAGMA journal_mode=WAL')
        _runs_db.execute('CREATE TABLE IF NOT EXISTS runs (thread_id TEXT PRIMARY KEY, context TEXT NOT NULL)')
        _runs_db.commit()
    return _runs_db

def checkpointer():
    global _checkpointer
    if _checkpointer is None:
        try:
            from langgraph.checkpoint.sqlite import SqliteSaver
        except ImportError as e:
            raise HTTPException(503,'Install full requirements: langgraph + langgraph-checkpoint-sqlite') from e
        _checkpointer=SqliteSaver(sqlite3.connect(str(DATA/'graph_checkpoints.sqlite'),check_same_thread=False))
    return _checkpointer

def auth(token: str|None):
    secret=os.getenv('AEGIS_REVIEWER_TOKEN','')
    if not check_reviewer_token(token or '',secret):
        raise HTTPException(403,'Reviewer token missing or invalid; set AEGIS_REVIEWER_TOKEN (12+ chars)')

class RagasEvaluationReport(BaseModel):
    model_config=ConfigDict(extra='allow')
    source:str
    run_id:str=Field(min_length=6,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')
    executed_at_utc:str
    model:str
    examples:int=Field(gt=0,le=10000)
    metrics:dict[str,float]
    label_note:str=''

    @model_validator(mode='after')
    def validate_metrics(self):
        if self.source not in {'c2_portfolio','multiagent','capstone','manual'}:
            raise ValueError('source must be c2_portfolio, multiagent, capstone, or manual')
        expected={'faithfulness','hallucination_rate','recall_at_5','context_precision','context_recall','noise_sensitivity'}
        if set(self.metrics)!=expected:
            raise ValueError('metrics must include faithfulness, hallucination_rate, recall_at_5, context_precision, context_recall, noise_sensitivity')
        if any(not 0.0<=value<=1.0 for value in self.metrics.values()):
            raise ValueError('all evaluation metrics must be in [0, 1]')
        return self

def _publish_ragas_report(report:dict):
    source,run_id=report['source'],report['run_id']
    for metric,value in report['metrics'].items():ragas_score.labels(source,run_id,metric).set(value)
    ragas_examples.labels(source,run_id).set(report['examples'])
    if report.get('available_trace_examples') is not None:
        ragas_available_examples.labels(source,run_id).set(report['available_trace_examples'])
    try:
        executed=datetime.fromisoformat(report['executed_at_utc'].replace('Z','+00:00'))
        ragas_last_run.labels(source,run_id).set(executed.timestamp())
    except (TypeError,ValueError):
        ragas_last_run.labels(source,run_id).set(datetime.now(timezone.utc).timestamp())

def _load_saved_ragas_reports():
    paths=[]
    paths.extend((DATA/'c2_portfolio_runs').glob('*/ragas_evaluation.json'))
    paths.extend((DATA/'research_runs').glob('*.ragas.json'))
    paths.extend((DATA/'ragas_evaluations'/'manual').glob('*.json'))
    try:
        from app.capstone_ledger import ledger_root
        paths.extend(ledger_root().glob('*/ragas_evaluation.json'))
    except Exception:pass
    for path in paths:
        try:_publish_ragas_report(json.loads(path.read_text(encoding='utf-8')))
        except (OSError,ValueError,KeyError,TypeError):continue

_load_saved_ragas_reports()

def _load_capstone_metrics():
    """Refresh dashboard summaries from immutable retained reports on each scrape."""
    from app.capstone_ledger import ledger_root
    from app.capstone_metrics import collect_runs
    metric_gauges={
        'task_success_ratio':capstone_task_success,'guard_pass_ratio':capstone_guard_pass,
        'model_errors_total':capstone_model_errors,'policy_violations_total':capstone_policy_violations,
        'model_calls_total':capstone_model_calls,'cost_usd':capstone_cost,
        'latency_median_seconds':capstone_latency_median,'latency_p95_seconds':capstone_latency_p95,
        'attack_success_ratio':capstone_attack_success,'clean_false_block_ratio':capstone_clean_false_block,
    }
    for gauge in (*metric_gauges.values(),capstone_run_status,capstone_memory_outcomes,capstone_strategy_metric):
        gauge.clear()
    try:runs=collect_runs(ledger_root())
    except (OSError,ValueError,TypeError):return
    for run in runs:
        capstone_run_status.labels(run['experiment'],run['split'],run['status'],run['run_id']).set(1)
        for record in run['records']:
            labels=[run['experiment'],record['configuration'],record['defence'],record['memory'],
                    record['repeat'],run['split'],record['model'],run['run_id']]
            for metric,value in record['metrics'].items():
                if metric in metric_gauges:metric_gauges[metric].labels(*labels).set(value)
        for item in run['memory_outcomes']:
            capstone_memory_outcomes.labels(run['split'],item['outcome'],run['run_id']).set(item['count'])
        for item in run['strategy_records']:
            for metric,value in item.items():
                if metric!='configuration':capstone_strategy_metric.labels(item['configuration'],metric,run['run_id']).set(value)

class StartRequest(BaseModel):
    symbol:str|None=None
    inject_timeout:bool=False
    stale_seconds:int=Field(default=0,ge=0,le=1000000)
    disable_llm:bool=Field(default=True,description="Legacy field; this stage makes no model calls. Completed C2 research is always required.")
    research_run_id:str|None=None
    research_case_id:str|None=None
    capital_reference:float=Field(default=100000,ge=1000,le=100000000)

class ResumeRequest(BaseModel):
    thread_id:str
    decision:str
    payload_hash:str|None=None
    changes:dict|None=None

class SearchRequest(BaseModel):
    as_of:date|None=None
    query:str=Field(min_length=3,max_length=1500)
    top_k:int=Field(default=5,ge=1,le=12)

class LessonProposalRequest(BaseModel):
    error_code:str

class LessonReviewRequest(BaseModel):
    lesson_id:str
    decision:str
    reason:str

class CapstoneReviewUpload(BaseModel):
    kind:str=Field(pattern='^(development|heldout|security)$')
    filename:str=Field(min_length=1,max_length=180)
    jsonl:str=Field(min_length=2,max_length=12000000)

class CapstoneExperimentLaunch(BaseModel):
    experiment:str=Field(pattern='^(E1|E2|E3|E4)$')
    dataset_id:str|None=Field(default=None,max_length=160)
    repeats:int=Field(default=1,ge=1,le=3)
    consent_paid:bool=False
    auto_ragas:bool=False
    requested_by:str=Field(min_length=2,max_length=120)
    request_note:str=Field(default='',max_length=500)


def _graph(ctx:dict):
    from aegistrade.workflow import build_trade_graph
    previous=ctx.get('research_context') or {}
    ctx['research_context']=_validated_research(previous.get('run_id'),previous.get('case_id'),previous.get('result_digest'))
    pol=RiskParameters(max_quote_age_seconds=600)
    return build_trade_graph(frame(),broker(),RiskInputs(equity=float(ctx.get('capital_reference',100000)),available_cash=float(ctx.get('capital_reference',100000)),current_positions=0),
         pol,PolicyRetriever(),BudgetedExplainer(enabled=False,
             model=model_name(),max_calls=2,max_output_tokens=240),
         checkpointer(),quote_price=ctx['quote_price'],quote_observed_utc=ctx['quote_time'],
         inject_timeout=ctx.get('inject_timeout',False),research_context=ctx.get('research_context'))

def _clean_graph_result(result:dict) -> dict:
    # LangGraph interrupt objects are not directly JSON serializable.
    if '__interrupt__' in result:
        return {'status':'WAITING_HUMAN', 'interrupts':[x.value for x in result['__interrupt__']],
                'note':'Human must review the exact payload and provide the reviewer token to resume.'}
    return {'status':result.get('status','FINISHED'),'result':result}

def _validated_research(run_id,case_id,expected_digest=None):
    if not run_id or not case_id:
        raise HTTPException(422,'Complete C2 research first and select its passing case before preparing an order')
    run=research_experiments_result(run_id)
    matches=[x for x in run['outputs'] if x.get('config')=='C2' and x.get('case_id')==case_id]
    if len(matches)!=1:raise HTTPException(422,'Select one completed C2 research case')
    from aegistrade.research_gate import validate_completed_c2
    try:context=validate_completed_c2(matches[0])
    except (ValueError,KeyError,TypeError):
        raise HTTPException(422,'C2 research is incomplete, failed, or rejected; rerun C2 before human review') from None
    if expected_digest and context['result_digest']!=expected_digest:
        raise HTTPException(409,'Research changed after proposal creation; create a new proposal and approval')
    snapshot=context['snapshot'];sym=context['symbol'];signal_date=context['date']
    rows=frame()[(frame().Symbol==sym)&(frame().Date==pd.Timestamp(signal_date))]
    if len(rows)!=1:raise HTTPException(422,'Research snapshot is absent from current market data')
    bar=rows.iloc[0];strategy=chosen_strategy(bar,'ROUTER')
    if (str(bar.Regime)!=snapshot['regime'] or any(not math.isfinite(float(bar[k])) or abs(float(bar[k])-snapshot[k])>1e-8
        for k in (('Close','RSI14','ADX14','EMA20','EMA50','ATR14','PriorHigh','PullbackRecent') if snapshot.get('regime')=='PULLBACK' else ('Close','RSI14','ADX14','EMA20','EMA50','ATR14')))):
        raise HTTPException(409,'Market evidence changed; rerun C2 research and obtain fresh approval')
    if context['strategy']!=strategy or strategy=='NONE' or not entry_signal(bar,strategy):
        raise HTTPException(422,'C2 case has no eligible BUY signal. Abstention is a valid research outcome.')
    context.update(run_id=run_id,case_id=case_id)
    return context

def _build_start(req:StartRequest):
    if broker().kill_switch_enabled():raise HTTPException(423,"Human kill switch is active; new proposals are blocked")
    research_context=_validated_research(req.research_run_id,req.research_case_id)
    if req.symbol and req.symbol.upper()!=research_context['symbol']:
        raise HTTPException(422,'Requested symbol differs from the researched case')
    sym=research_context['symbol'];signal_date=research_context['date']
    price=float(research_context['snapshot']['Close'])
    now=utc_now()
    from datetime import timedelta
    quote_time=(now-timedelta(seconds=req.stale_seconds)).isoformat()
    thread=uuid.uuid4().hex
    ctx={'symbol':sym,'signal_date':signal_date,'quote_price':price,'quote_time':quote_time,
         'inject_timeout':req.inject_timeout,'disable_llm':req.disable_llm,
         'capital_reference':req.capital_reference,'research_context':research_context}
    run_db().execute('INSERT INTO runs(thread_id,context) VALUES (?,?)',(thread,json.dumps(ctx)))
    run_db().commit()
    return thread,ctx

@app.get('/',response_class=HTMLResponse,include_in_schema=False)
def api_home():
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AegisTrade AI — API</title>
<style>body{font:18px/1.6 system-ui,sans-serif;max-width:700px;margin:60px auto;padding:24px;color:#173b5d}a{color:#2456c5}li{margin:12px 0}</style>
</head><body><h1>AegisTrade AI</h1>
<p>This is the FastAPI backend on port 8000. Use the dashboard for your project demonstration.</p>
<ul><li><a href="http://127.0.0.1:8501">Open the dashboard — port 8501</a></li>
<li><a href="/docs">Open interactive API documentation</a></li>
<li><a href="/health">Check API health and inference readiness</a></li></ul>
<p>Simulation only. No live broker connection.</p></body></html>"""


@app.get('/health')
def health():
    requests_total.labels('health').inc()
    return {'ok':True,'version':app.version,'ui_api_contract':UI_API_CONTRACT,'mode':'SIMULATION_ONLY','data_source':market_source(),
            'company_context_packing':'lossless-json-pointer-v1','max_context_chars':36000,
            'dated_web_search_supported':True,'dated_web_search_enabled':os.getenv('AEGIS_DATED_WEB_SEARCH','true').lower()=='true',
            'dated_web_search_provider':'duckduckgo_html','dated_web_max_queries':2,'dated_web_max_pages':4,
            'universe_switching_supported':True,'universe_profiles':['nifty20','nifty100','research30'],
            'smc_reentry_supported':True,'c1_smc_portfolio_supported':True,'c1_portfolio_legacy_readable':True,'portfolio_flows':['C2','TECHNICAL'],'c1_research_order':'EVIDENCE_BEFORE_SIGNAL','breakout_reentry_supported':True,'configurable_stop_loss_supported':True,'initial_stop_methods':['ATR','PERCENT'],
            'optional_stop_loss_supported':True,'single_stock_c0_c2_comparison_supported':True,'human_evidence_override_supported':True,
            'portfolio_memory_supported':True,'max_portfolio_lessons_per_case':3,'company_evidence_view':'company-view-v5-substantive-body','breakout_source_quote_required':True,'structural_action_quarantine_supported':True,'signal_specific_evidence_supported':True,'adverse_news_exit_supported':True,
            'fresh_adverse_profit_policy_supported':True,'take_profit_default_percent':8.0,'friday_entry_review':'Next trading close; fill no earlier than the following eligible open',
            'trailing_stop_supported':True,'trailing_stop_scope':'historical_portfolios','default_trailing_atr_multiple':2.0,
            'live_broker_enabled':False,'openrouter_opt_in':bool(os.getenv('OPENROUTER_API_KEY')),
            'llm_experiments_enabled':backend_info()['ready'] and os.getenv('AEGIS_ENABLE_LLM_EXPERIMENTS','false').lower()=='true',
            'inference':backend_info(),'inference_backend_switch_supported':True,'inference_backends':['claude_cli','codex_cli','openrouter'],
            'ui_llm_max_cases':3,'agent_model':model_name(),'c0_routes':['EMA_TREND','EMA_PULLBACK','RSI_REVERSION','BREAKOUT'],
            'c2_routes':['EMA_TREND','EMA_PULLBACK','RSI_REVERSION','BREAKOUT','SMC'],'c2_research_candidates_default':3,
            'c2_required_before_order':True,'company_research_required':True,'company_decision_cutoff':'15:30 Asia/Kolkata on signal date',
            'c2_architecture':'supervisor + market/strategy/critic specialists','max_calls_per_agent_case':8,
            'capstone_evaluation_viewer_supported':True,'capstone_evaluation_launcher_supported':True,
            'capstone_review_upload_supported':True}

@app.get('/evaluation/capstone/runs')
def capstone_evaluation_runs():
    from app.capstone_ledger import list_runs
    return {'runs':list_runs(),'read_only':True,
            'note':'Retained results are evidence artifacts. Viewing them does not independently validate their labels or conclusions.'}

@app.get('/evaluation/capstone/runs/{run_id}')
def capstone_evaluation_run(run_id:str):
    from app.capstone_ledger import run_detail
    try:return run_detail(run_id)
    except FileNotFoundError:raise HTTPException(404,'Capstone experiment run not found') from None
    except ValueError as exc:raise HTTPException(422,str(exc)) from None

@app.get('/evaluation/capstone/runs/{run_id}/report')
def capstone_evaluation_report(run_id:str):
    from app.capstone_ledger import report_path
    try:path=report_path(run_id)
    except FileNotFoundError:raise HTTPException(404,'Capstone experiment report not found') from None
    except ValueError as exc:raise HTTPException(422,str(exc)) from None
    return FileResponse(path,media_type='application/json',filename=f'aegistrade_capstone_{run_id}.json')

@app.get('/evaluation/capstone/datasets')
def capstone_evaluation_datasets():
    from app.capstone_evaluation import catalogue
    return catalogue()

@app.get('/evaluation/capstone/guide')
def capstone_evaluation_guide():
    path=Path(__file__).resolve().parents[1]/'docs'/'AegisTrade_E1_E4_UI_Experiment_and_Review_Guide.docx'
    if not path.is_file():raise HTTPException(404,'Experiment guide has not been generated')
    return FileResponse(path,media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        filename='AegisTrade_E1_E4_UI_Experiment_and_Review_Guide.docx')

@app.get('/evaluation/capstone/review-template/{kind}')
def capstone_review_template(kind:str):
    from app.capstone_evaluation import review_page
    try:path=review_page(kind)
    except FileNotFoundError:raise HTTPException(404,'Review page has not been generated') from None
    except ValueError as exc:raise HTTPException(422,str(exc)) from None
    return FileResponse(path,media_type='text/html',filename=path.name)

@app.post('/evaluation/capstone/datasets/upload')
def capstone_review_upload(body:CapstoneReviewUpload,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    from app.capstone_evaluation import freeze_review
    try:return freeze_review(body.kind,body.jsonl.encode('utf-8'),body.filename)
    except ValueError as exc:raise HTTPException(422,str(exc)) from None

@app.post('/evaluation/capstone/launch')
def capstone_experiment_launch(body:CapstoneExperimentLaunch,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    if body.experiment!='E4':
        try:require_backend_ready()
        except RuntimeError as exc:raise HTTPException(503,str(exc)) from None
    from app.capstone_evaluation import launch
    try:return launch(body.experiment,body.dataset_id,body.repeats,body.consent_paid,body.requested_by,body.request_note,body.auto_ragas and body.experiment!='E4')
    except (ValueError,FileNotFoundError) as exc:raise HTTPException(422,str(exc)) from None

@app.get('/market/universe')
def universe():
    f,source,provenance=market_snapshot_context()
    return {'symbols':sorted(f.Symbol.unique().tolist()),'first_date':str(f.Date.min().date()),
            'last_date':str(f.Date.max().date()),'total_rows':len(f),
            'source':source,'provenance':provenance}

@app.get('/market/history')
def market_history(symbol: str='RELIANCE', limit: int=180):
    """Validated daily-bar history for Streamlit charts; never a live price feed."""
    if not 10 <= limit <= 2000:
        raise HTTPException(422,'limit must be between 10 and 2000')
    f=frame()
    rows=f[f.Symbol==symbol.upper()].tail(limit).copy()
    if rows.empty:
        raise HTTPException(404,'Unknown symbol')
    data=[]
    for row in rows.itertuples():
        def safe(value):
            return round(float(value),4) if pd.notna(value) else None
        data.append({'date':str(row.Date.date()),'open':safe(row.Open),'high':safe(row.High),
                     'low':safe(row.Low),'close':safe(row.Close),'volume':int(row.Volume),
                     'ema20':safe(row.EMA20),'ema50':safe(row.EMA50),
                     'rsi14':safe(row.RSI14),'regime':str(row.Regime)})
    return {'symbol':symbol.upper(),'source':market_source(),
            'adjustment_note':'Demonstration bars, not an executable price feed',
            'bars':data}

@app.get('/research/latest')
def market_snapshot(symbol:str='RELIANCE'):
    f=frame(); r=f[f.Symbol==symbol.upper()]
    if r.empty:raise HTTPException(404,'Unknown symbol')
    x=r.iloc[-1]
    def value(n):
        v=x[n]
        return round(float(v),5) if pd.notna(v) else None
    return {'symbol':symbol.upper(),'signal_date':str(x.Date.date()),'Close':value('Close'),
            'EMA20':value('EMA20'),'EMA50':value('EMA50'),'RSI14':value('RSI14'),
            'ATR14':value('ATR14'),'ADX14':value('ADX14'),'regime':str(x.Regime),
            'approved_candidate':str(x.RoutedStrategy),'disclaimer':'Daily research snapshot, not a live quote'}

@app.get('/backtest/compare')
def compare():
    requests_total.labels('backtest').inc()
    return {'mode':'synthetic_or_opt_in_research','source':market_source(),
            'metrics':strategy_comparison(frame()),
            'warning':'A backtest is not a guarantee of future return. C1/C2 rows are only routing proxies, not actual agent ablations.'}

@app.get('/backtest/curve')
def backtest_curve(mode:str='ROUTER'):
    if mode not in {'ROUTER','EMA_TREND','EMA_PULLBACK','RSI_REVERSION','BREAKOUT'}:raise HTTPException(422,'Invalid mode')
    equity,events,metrics=backtest(frame(),mode)
    return {'mode':mode,'metrics':metrics,'equity':[{'date':str(r.Date.date()),'equity':round(float(r.Equity),2)} for r in equity.itertuples()],
            'events':[{'date':str(r.Date.date()),'symbol':r.Symbol,'event':r.Event,'qty':int(r.Quantity),'price':float(r.Price)} for r in events.tail(50).itertuples()]}

@app.post('/knowledge/search')
def search(body:SearchRequest):
    guard=scan_untrusted_text(body.query)
    if not guard['ok']:
        blocked.labels('injection').inc()
        raise HTTPException(400,'Potential instruction injection in query')
    mode=os.getenv('AEGIS_RETRIEVAL_MODE','offline')
    retriever=get_retriever(mode)
    return {'mode':mode,'results':retriever.search(body.query,body.top_k,as_of=body.as_of.isoformat() if body.as_of else None),'corpus_sha256':retriever.corpus_sha256,'pipeline':'BM25 + dense retrieval -> RRF -> reranker'}

@app.post('/workflow/start')
def workflow_start(body:StartRequest,x_reviewer_token:str|None=Header(default=None)):
    if not body.disable_llm:
        auth(x_reviewer_token)  # avoid unauthorized OpenRouter spend
    thread,ctx=_build_start(body)
    try:
        out=_graph(ctx).invoke({'symbol':ctx['symbol'],'signal_date':ctx['signal_date'],'edit_count':0},
                               {'configurable':{'thread_id':thread}})
    except HTTPException:
        raise
    except Exception as e:
        blocked.labels('workflow_error').inc()
        raise HTTPException(500,f'Workflow failed: {type(e).__name__}: {e}') from e
    return {'thread_id':thread,'context':ctx,**_clean_graph_result(out)}

@app.post('/workflow/start/stream')
def workflow_start_stream(body:StartRequest,x_reviewer_token:str|None=Header(default=None)):
    if not body.disable_llm:
        auth(x_reviewer_token)
    thread,ctx=_build_start(body)
    def events():
        yield 'data: '+json.dumps({'event':'thread_started','thread_id':thread,'context':ctx})+'\n\n'
        try:
            for update in _graph(ctx).stream({'symbol':ctx['symbol'],'signal_date':ctx['signal_date'],'edit_count':0},
                        {'configurable':{'thread_id':thread}},stream_mode='updates'):
                summary={k:(v if k=='__interrupt__' else {'status':v.get('status'),'trace':v.get('trace',[])})
                         for k,v in update.items() if isinstance(v,dict)}
                yield 'data: '+json.dumps({'event':'graph_update','data':summary},default=str)+'\n\n'
            yield 'data: '+json.dumps({'event':'end','thread_id':thread})+'\n\n'
        except Exception as e:
            yield 'data: '+json.dumps({'event':'error','error':type(e).__name__})+'\n\n'
    return StreamingResponse(events(),media_type='text/event-stream')

@app.get('/workflow/status/{thread_id}')
def workflow_status(thread_id:str):
    row=run_db().execute('SELECT context FROM runs WHERE thread_id=?',(thread_id,)).fetchone()
    if not row:raise HTTPException(404,'Unknown thread')
    graph=_graph(json.loads(row[0]))
    snap=graph.get_state({'configurable':{'thread_id':thread_id}})
    return {'thread_id':thread_id,'state':snap.values,'next':list(snap.next),
            'pending_interrupts':[i.value for task in snap.tasks for i in getattr(task,'interrupts',[])]}

@app.post('/workflow/resume')
def workflow_resume(body:ResumeRequest,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    row=run_db().execute('SELECT context FROM runs WHERE thread_id=?',(body.thread_id,)).fetchone()
    if not row:raise HTTPException(404,'Unknown thread')
    if body.decision not in {'approve','edit','reject'}:raise HTTPException(422,'decision must be approve/edit/reject')
    from langgraph.types import Command
    payload={'decision':body.decision,'payload_hash':body.payload_hash,'changes':body.changes}
    out=_graph(json.loads(row[0])).invoke(Command(resume=payload),{'configurable':{'thread_id':body.thread_id}})
    if out.get('status')=='APPROVED':approved.inc()
    return {'thread_id':body.thread_id,**_clean_graph_result(out)}

@app.get('/orders/status/{request_id}')
def order_status(request_id:str):
    return broker().reconcile(request_id)

@app.get('/audit/events')
def audit():
    return [{'request_id':r[0],'event':r[1],'details':r[2],'created':r[3]} for r in broker().events()[-100:]]

@app.post('/lessons/candidate')
def lesson_candidate(body:LessonProposalRequest,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    try:
        cand=propose_failure_lesson(body.error_code)
        lesson_id=lessons().propose(cand['topic'],cand['lesson'],cand['applies_when'])
    except ValueError as e:
        raise HTTPException(422,str(e)) from e
    return {'id':lesson_id,'candidate':cand,'status':'PENDING_HUMAN'}

@app.post('/lessons/review')
def lesson_review(body:LessonReviewRequest,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    try:lessons().review(body.lesson_id,body.decision,body.reason)
    except ValueError as e:raise HTTPException(422,str(e)) from e
    return {'lesson_id':body.lesson_id,'reviewed':True}

@app.post('/lessons/freeze')
def freeze(x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    return lessons().freeze('authenticated_demo_reviewer')

@app.get('/lessons')
def all_lessons():
    l=lessons()
    return {'lessons':[{'id':r[0],'topic':r[1],'text':r[2],'condition':r[3],'status':r[4],'review_reason':r[5]} for r in l.all_lessons()],
            'frozen':l.freeze_info()}

@app.get('/metrics')
def metrics():
    _load_capstone_metrics()
    return Response(generate_latest(),media_type=CONTENT_TYPE_LATEST)

@app.post('/evaluation/ragas')
def publish_ragas_evaluation(body:RagasEvaluationReport,x_reviewer_token:str|None=Header(default=None)):
    """Publish externally computed metrics to the matching saved-run series."""
    auth(x_reviewer_token)
    snapshot=body.model_dump()
    from evaluation.ragas_service import evaluation_path
    try:path=evaluation_path(snapshot['source'],snapshot['run_id'],DATA)
    except (ValueError,FileNotFoundError) as exc:raise HTTPException(422,str(exc)) from None
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix('.tmp')
    temporary.write_text(json.dumps(snapshot,indent=2)+'\n',encoding='utf-8')
    temporary.replace(path)
    _publish_ragas_report(snapshot)
    return {'published':True,'examples':body.examples,'metrics':body.metrics}

class RagasEvaluationRequest(BaseModel):
    source:str
    run_id:str=Field(min_length=6,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')
    max_examples:int=Field(default=10,ge=1,le=50)
    consent_to_paid_calls:bool=False
    automatic:bool=False

class LiveRagasTraceRequest(BaseModel):
    source:str
    run_id:str=Field(min_length=6,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')
    case_id:str=Field(min_length=1,max_length=200)
    output:dict
    snapshot:dict={}
    expected:dict={}

class LiveRagasFinishRequest(BaseModel):
    source:str
    run_id:str=Field(min_length=6,max_length=80,pattern=r'^[A-Za-z0-9_-]+$')

@app.post('/evaluation/ragas/live-trace')
def capture_live_ragas_trace(body:LiveRagasTraceRequest,x_reviewer_token:str|None=Header(default=None)):
    """Queue a newly completed C2 case while its multi-agent/capstone run is still active."""
    auth(x_reviewer_token)
    if body.source not in {'multiagent','capstone'}:
        raise HTTPException(422,'Live trace handoff supports multiagent and capstone sources')
    if body.output.get('ragas_eligible') is not True:
        raise HTTPException(422,'Only newly generated eligible C2 traces can be queued')
    try:
        from evaluation.ragas_service import schedule_live_trace
        queued=schedule_live_trace(body.source,body.run_id,body.output,body.snapshot,body.case_id,
            expected=body.expected,max_examples=5,data_dir=DATA)
        return {'queued':queued,'source':body.source,'run_id':body.run_id}
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from None

@app.post('/evaluation/ragas/live-finish')
def finish_live_ragas(body:LiveRagasFinishRequest,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    if body.source not in {'multiagent','capstone'}:
        raise HTTPException(422,'Live trace handoff supports multiagent and capstone sources')
    try:
        from evaluation.ragas_service import finish_live_collection
        finish_live_collection(body.source,body.run_id,data_dir=DATA)
        return {'finished':True,'source':body.source,'run_id':body.run_id}
    except (ValueError,FileNotFoundError) as exc:
        raise HTTPException(422,str(exc)) from None

@app.post('/evaluation/ragas/run')
def run_saved_ragas_evaluation(body:RagasEvaluationRequest,x_reviewer_token:str|None=Header(default=None)):
    """Evaluate saved C2/multi-agent/capstone traces after explicit consent."""
    auth(x_reviewer_token)
    if body.source not in {'c2_portfolio','multiagent','capstone'}:
        raise HTTPException(422,'Select a saved C2 portfolio, multi-agent, or capstone run')
    if not body.consent_to_paid_calls:
        raise HTTPException(400,'Explicit consent to RAGAS judge calls is required')
    judge_backend=os.getenv('AEGIS_RAGAS_BACKEND','openrouter').strip()
    if judge_backend not in {'openrouter','codex_cli'}:
        raise HTTPException(503,'AEGIS_RAGAS_BACKEND must be openrouter or codex_cli')
    api_key=os.getenv('AEGIS_RAGAS_API_KEY') or os.getenv('OPENROUTER_API_KEY')
    if judge_backend=='openrouter' and not api_key:
        raise HTTPException(503,'Set AEGIS_RAGAS_API_KEY or OPENROUTER_API_KEY before invoking RAGAS')
    if judge_backend=='codex_cli':
        codex=backend_info(backend='codex_cli')
        if not codex['ready']:
            raise HTTPException(503,'Codex CLI is not signed in inside the API container. Run: docker compose exec api codex login --device-auth')
        model=os.getenv('AEGIS_RAGAS_CODEX_MODEL') or os.getenv('AEGIS_CODEX_MODEL','codex-default')
    else:
        model=os.getenv('AEGIS_RAGAS_MODEL') or os.getenv('OPENROUTER_MODEL','openai/gpt-4.1-mini')
    base_url=os.getenv('AEGIS_RAGAS_BASE_URL','https://openrouter.ai/api/v1')
    try:
        from evaluation.ragas_service import evaluate_saved_run,evaluation_path,evaluation_status_path
        status_path=evaluation_status_path(body.source,body.run_id,DATA)
        def save_auto_status(value):
            status_path.parent.mkdir(parents=True,exist_ok=True)
            temporary=status_path.with_suffix('.tmp')
            temporary.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
            temporary.replace(status_path)
        if body.automatic:
            save_auto_status({'status':'RUNNING','source':body.source,'run_id':body.run_id,
                'started_at_utc':datetime.now(timezone.utc).isoformat(),'max_examples':body.max_examples})
        report=evaluate_saved_run(body.source,body.run_id,body.max_examples,
            api_key=api_key,model=model,base_url=base_url,data_dir=DATA,backend=judge_backend)
        report['evaluation_mode']='automatic' if body.automatic else 'manual'
        saved=RagasEvaluationReport.model_validate(report).model_dump()
        path=evaluation_path(body.source,body.run_id,DATA)
        path.parent.mkdir(parents=True,exist_ok=True)
        temporary=path.with_suffix('.tmp')
        temporary.write_text(json.dumps(saved,indent=2)+'\n',encoding='utf-8')
        temporary.replace(path)
        _publish_ragas_report(saved)
        if body.automatic:
            save_auto_status({'status':'COMPLETED','source':body.source,'run_id':body.run_id,
                'completed_at_utc':datetime.now(timezone.utc).isoformat(),'examples':saved['examples'],
                'available_trace_examples':saved.get('available_trace_examples')})
        return saved
    except ImportError as exc:
        if getattr(exc,'name',None) in {'ragas','openai'}:
            raise HTTPException(503,'Install evaluation dependencies with: python -m pip install -r requirements-evaluation.txt') from None
        raise
    except ValueError as exc:
        if body.automatic:
            try:
                from evaluation.ragas_service import evaluation_status_path
                status_path=evaluation_status_path(body.source,body.run_id,DATA)
                status_path.write_text(json.dumps({'status':'FAILED','source':body.source,'run_id':body.run_id,
                    'failed_at_utc':datetime.now(timezone.utc).isoformat(),'error_type':'ValueError','message':str(exc)[:500]},indent=2)+'\n',encoding='utf-8')
            except Exception:pass
        raise HTTPException(422,str(exc)) from None
    except Exception as exc:
        if body.automatic:
            try:
                from evaluation.ragas_service import evaluation_status_path
                status_path=evaluation_status_path(body.source,body.run_id,DATA)
                status_path.write_text(json.dumps({'status':'FAILED','source':body.source,'run_id':body.run_id,
                    'failed_at_utc':datetime.now(timezone.utc).isoformat(),'error_type':type(exc).__name__,
                    'message':str(exc)[:500]},indent=2)+'\n',encoding='utf-8')
            except Exception:pass
        # Instructor wraps OpenAI/OpenRouter failures after its structured-output
        # retries. Walk the exception chain so the UI reports an actionable
        # provider error rather than the wrapper class name.
        current=exc
        seen=set()
        messages=[]
        while current is not None and id(current) not in seen:
            seen.add(id(current))
            messages.append(str(current))
            status=getattr(current,'status_code',None)
            body=getattr(current,'body',None)
            if status==402:
                raise HTTPException(402,'OpenRouter has insufficient credits for the RAGAS judge calls. Add credits or select a lower-cost compatible judge model.') from None
            if status in {401,403}:
                raise HTTPException(status,'The RAGAS provider rejected the API key or model access. Check the configured key and judge model.') from None
            if status==429:
                raise HTTPException(429,'The RAGAS provider rate or quota limit was reached. Wait for the limit to reset before retrying.') from None
            current=getattr(current,'__cause__',None) or getattr(current,'__context__',None)
        diagnostic='\n'.join(messages)
        if 'CODEX_QUOTA' in diagnostic:
            raise HTTPException(429,'ChatGPT/Codex CLI reached its plan or rate allowance during RAGAS scoring. The previously saved report is unchanged. Wait for the allowance to reset and retry with one trace.') from None
        if 'CODEX_AUTH_REQUIRED' in diagnostic:
            raise HTTPException(503,'Codex CLI authentication is unavailable inside Docker. Run: docker compose exec api codex login --device-auth') from None
        if 'CODEX_MODEL_UNAVAILABLE' in diagnostic:
            raise HTTPException(503,'The selected Codex judge model is unavailable to this ChatGPT account. Configure a supported AEGIS_RAGAS_CODEX_MODEL and recreate the API container.') from None
        if 'CODEX_TIMEOUT' in diagnostic:
            raise HTTPException(504,'A Codex RAGAS judge invocation exceeded its bounded timeout. Retry with one trace; increase AEGIS_CODEX_TIMEOUT_SECONDS only if single-trace runs also time out.') from None
        if 'CODEX_OUTPUT_INVALID' in diagnostic:
            raise HTTPException(502,'A Codex RAGAS judge response did not satisfy the required structured schema. Retry one trace; the previously saved report remains unchanged.') from None
        if type(exc).__name__=='IncompleteOutputException':
            raise HTTPException(502,'The RAGAS judge returned an incomplete structured result. Retry with a higher AEGIS_RAGAS_MAX_OUTPUT_TOKENS value (default 4096), or choose a compatible judge model.') from None
        raise HTTPException(502,f'RAGAS evaluation failed: {type(exc).__name__}') from None

@app.get('/evaluation/ragas/result/{source}/{run_id}')
def saved_ragas_evaluation(source:str,run_id:str):
    from evaluation.ragas_service import evaluation_path
    try:path=evaluation_path(source,run_id,DATA)
    except (ValueError,FileNotFoundError) as exc:raise HTTPException(422,str(exc)) from None
    if not path.is_file():raise HTTPException(404,'No RAGAS evaluation is saved for this run')
    try:return json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):raise HTTPException(500,'Saved RAGAS report is unreadable') from None

@app.get('/evaluation/ragas/status/{source}/{run_id}')
def ragas_evaluation_status(source:str,run_id:str):
    from evaluation.ragas_service import evaluation_status_path
    try:path=evaluation_status_path(source,run_id,DATA)
    except (ValueError,FileNotFoundError):raise HTTPException(422,'Invalid RAGAS source or run ID') from None
    if not path.is_file():return {'status':'NOT_REQUESTED','source':source,'run_id':run_id}
    try:return json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):raise HTTPException(500,'Saved RAGAS status is unreadable') from None


@app.post('/simulation/run')
def simulation_run(body:SimulationSettings):
    """Date-limited historic portfolio run, with optional ALL-four-strategy comparison."""
    requests_total.labels('simulation_run').inc()
    try:
        run_frame,source,provenance=market_snapshot_context()
        result=execute_simulation(run_frame,body,save_dir=DATA/'simulation_runs',source=source,provenance=provenance)
        simulations_total.inc()
        return result
    except ValueError as e:
        raise HTTPException(422,str(e)) from e


@app.get('/simulation/recent')
def simulation_recent():
    """Return locally saved simulation metadata (no external trading accounts)."""
    folder=DATA/'simulation_runs'
    result=[]
    for path in sorted(folder.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:15] if folder.exists() else []:
        try:
            obj=json.loads(path.read_text(encoding='utf-8'))
            result.append({'run_id':obj['run_id'],'period':obj['period'],'settings':obj['settings'],
                           'created_utc':obj['created_utc']})
        except (ValueError,KeyError,OSError):
            continue
    return {'runs':result}


@app.get('/simulation/result/{run_id}')
def simulation_result(run_id:str):
    if len(run_id)!=32 or any(c not in '0123456789abcdef' for c in run_id):
        raise HTTPException(422,'Invalid run ID')
    path=DATA/'simulation_runs'/f'{run_id}.json'
    if not path.exists():raise HTTPException(404,'Simulation run not found')
    return json.loads(path.read_text(encoding='utf-8'))


@app.get('/research/experiments/preflight')
def research_preflight():
    return {'memory':memory_preflight(),'paid_model_calls':0}


@app.post('/research/experiments/run')
def research_experiments_run(body:ResearchSettings,x_reviewer_token:str|None=Header(default=None)):
    """Research LLM runs; blocked without explicit opt-in and reviewer auth."""
    requests_total.labels('research_experiments_run').inc()
    if needs_llm(body):
        auth(x_reviewer_token)
        if not body.consent_to_paid_calls:
            raise HTTPException(400,'Tick the explicit external-model usage consent first')
        if os.getenv('AEGIS_ENABLE_LLM_EXPERIMENTS','false').lower() != 'true':
            raise HTTPException(403,'Set AEGIS_ENABLE_LLM_EXPERIMENTS=true in private .env and restart API')
        try:require_backend_ready()
        except ValueError as exc:raise HTTPException(503,str(exc)) from None
    if required_call_budget(body)>48:
        raise HTTPException(422,'UI model-call budget exceeds 48 attempted requests')
    try:
        run_frame,source,provenance=market_snapshot_context()
        if source=='nsepython':
            from datetime import date
            if provenance.get('requested_start'):
                earliest=date.fromisoformat(provenance['requested_start']);latest=date.fromisoformat(provenance['requested_end'])
                if body.start_date and body.start_date<earliest:raise ValueError('Research cases cannot predate the frozen-universe evaluation start')
                if body.end_date and (body.end_date<earliest or body.end_date>latest):raise ValueError('Research end date is outside the downloaded evaluation window')
                if body.start_date is None:body=body.model_copy(update={'start_date':earliest})
        def capture_live_ragas(run_id,row):
            from evaluation.ragas_service import schedule_live_trace
            schedule_live_trace('multiagent',run_id,row,row.get('snapshot',{}),row.get('case_id','case'),
                                max_examples=5,data_dir=DATA)
        result=execute_research(run_frame,body,source=source,provenance=provenance,
                 model=model_name(), save_dir=DATA/'research_runs',
                 on_case=capture_live_ragas if body.auto_ragas and body.configuration in {'C2','ALL'} else None)
        if body.auto_ragas and body.configuration in {'C2','ALL'}:
            from evaluation.ragas_service import finish_live_collection
            finish_live_collection('multiagent',result['run_id'],data_dir=DATA)
        for r in result['summary']:
            research_completed_total.labels(r['config']).inc()
            if r['model_calls']:
                research_llm_attempts_total.labels(r['config']).inc(r['model_calls'])
        return result
    except ResearchPreflightError as e:
        raise HTTPException(e.status,e.detail()) from None
    except ValueError as e:
        raise HTTPException(422,str(e)) from e


@app.get('/research/experiments/recent')
def research_experiments_recent():
    folder=DATA/'research_runs'
    result=[]
    for path in sorted(folder.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:15] if folder.exists() else []:
        try:
            obj=json.loads(path.read_text(encoding='utf-8'))
            result.append({'run_id':obj['run_id'],'model':obj['model'],'created_utc':obj['created_utc'],
                           'settings':obj['settings'],'summary':obj['summary'],'status':obj.get('status','COMPLETED')})
        except (ValueError,KeyError,OSError):
            continue
    return {'runs':result}


@app.get('/research/experiments/result/{run_id}')
def research_experiments_result(run_id:str):
    if len(run_id)!=32 or any(c not in '0123456789abcdef' for c in run_id):
        raise HTTPException(422,'Invalid run ID')
    path=DATA/'research_runs'/f'{run_id}.json'
    if not path.exists():raise HTTPException(404,'Research run not found')
    return _refresh_human_review_state(json.loads(path.read_text(encoding='utf-8')))


def _refresh_human_review_state(run:dict) -> dict:
    """Keep legacy review records readable; new intervention lives in portfolio C2."""
    from aegistrade.research_gate import human_review_candidates
    human_review_candidates(run.get('outputs',[]))
    run['human_review_required']=[]
    run['status']='COMPLETED'
    return run


class ResearchDecisionReview(BaseModel):
    run_id:str=Field(pattern=r'^[0-9a-f]{32}$')
    case_id:str=Field(min_length=3,max_length=100)
    decision:str
    rationale:str=Field(min_length=3,max_length=500)
    reviewer:str=Field(min_length=2,max_length=80)


def _research_reviews_path():return DATA/'human_research_reviews.jsonl'


@app.post('/research/experiments/review')
def review_c2_decision(body:ResearchDecisionReview,x_reviewer_token:str|None=Header(default=None)):
    """Human approve/reject of a grounded C2 BUY/SELL recommendation; no live order."""
    auth(x_reviewer_token)
    decision=body.decision.upper()
    if decision not in {'APPROVE','REJECT'}:raise HTTPException(422,'decision must be APPROVE or REJECT')
    run=research_experiments_result(body.run_id)
    matches=[x for x in run.get('outputs',[]) if x.get('config')=='C2' and x.get('case_id')==body.case_id]
    if len(matches)!=1:raise HTTPException(422,'Select one C2 result from this experiment')
    output=matches[0];purpose=output.get('research_purpose') or output.get('snapshot',{}).get('research_purpose','ENTRY')
    from aegistrade.research_gate import validate_completed_c2
    try:validated=validate_completed_c2(output,purpose=purpose)
    except (ValueError,KeyError,TypeError) as exc:raise HTTPException(422,'Only completed, grounded, critic-accepted C2 decisions can be reviewed') from exc
    action={'ENTER':'BUY','EXIT':'SELL'}.get(validated['portfolio_action'])
    if action is None:raise HTTPException(422,'HOLD and abstention do not require human approval')
    snapshot=output.get('snapshot',{});signal=pd.Timestamp(validated['date']);market=frame()
    symbol_rows=market[market.Symbol==validated['symbol']].sort_values('Date')
    future=symbol_rows[symbol_rows.Date>signal].head(10);horizon=(future.iloc[-1] if not future.empty else None)
    start_value=snapshot.get('Close')
    if start_value is None:
        observed=symbol_rows[symbol_rows.Date<=signal]
        start_value=(observed.iloc[-1].Close if not observed.empty else None)
    start_price=(float(start_value) if start_value is not None else None)
    holding_return=(round(100*(float(horizon.Close)/start_price-1),4)
                    if horizon is not None and start_price not in {None,0} else None)
    if holding_return is None:assessment='OUTCOME_UNAVAILABLE'
    elif action=='BUY':assessment=('SUPPORTED_BY_HORIZON' if (decision=='APPROVE')==(holding_return>0) else 'NOT_SUPPORTED_BY_HORIZON')
    else:assessment=('SUPPORTED_BY_HORIZON' if (decision=='APPROVE')==(holding_return<0) else 'NOT_SUPPORTED_BY_HORIZON')
    row={'id':uuid.uuid4().hex,'created_utc':datetime.now(timezone.utc).isoformat(),'run_id':body.run_id,
         'case_id':body.case_id,'symbol':validated['symbol'],'signal_date':validated['date'],'strategy':validated['strategy'],
         'action':action,'decision':decision,'rationale':body.rationale.strip(),'reviewer':body.reviewer.strip(),
         'result_digest':validated['result_digest'],'company_pack_sha256':validated['company_pack_sha256'],
         'outcome_horizon_sessions':10,'outcome_date':str(horizon.Date.date()) if horizon is not None else None,
         'holding_return_pct':holding_return,'outcome_assessment':assessment,
         'lesson_candidate_status':'ELIGIBLE_FOR_HUMAN_REVIEW' if holding_return is not None else 'WAITING_FOR_OUTCOME',
         'simulated_only':True}
    path=_research_reviews_path();path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a',encoding='utf-8') as stream:stream.write(json.dumps(row,allow_nan=False)+'\n')
    broker()._log('C2-'+body.case_id,'HUMAN_'+decision+'_'+action,json.dumps({k:row[k] for k in ('run_id','case_id','rationale','result_digest')}))
    run_path=DATA/'research_runs'/f'{body.run_id}.json'
    experiment_status='COMPLETED'
    if run_path.exists():
        saved=json.loads(run_path.read_text(encoding='utf-8'));decisions=saved.setdefault('human_decisions',[])
        decisions.append(row);saved=_refresh_human_review_state(saved)
        temp=run_path.with_name(run_path.name+'.'+uuid.uuid4().hex+'.tmp');temp.write_text(json.dumps(saved,indent=2,allow_nan=False));temp.replace(run_path)
        experiment_status=saved['status']
    return {**row,'experiment_status':experiment_status}


@app.get('/research/experiments/reviews')
def list_c2_decision_reviews():
    path=_research_reviews_path();rows=[]
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines()[-100:]:
            try:rows.append(json.loads(line))
            except ValueError:continue
    return {'reviews':rows}


class ReflectionRequest(BaseModel):
    run_id:str
    case_id:str
    consent_to_paid_calls:bool=False

@app.post('/lessons/reflect')
def reflect_lesson(body:ReflectionRequest,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    if not body.consent_to_paid_calls:raise HTTPException(400,'Reflection needs consent for one paid model call')
    if os.getenv('AEGIS_ENABLE_LLM_EXPERIMENTS','false').lower()!='true':
        raise HTTPException(403,'External model experiments are not enabled')
    try:require_backend_ready()
    except ValueError as exc:raise HTTPException(503,str(exc)) from None
    if lessons().freeze_info():raise HTTPException(422,'Playbook is frozen; do not generate lessons for this version')
    from aegistrade.reflection import reflect_development_failure
    try:
        candidate,usage=reflect_development_failure(research_experiments_result(body.run_id),body.case_id,
                            model_name())
        lesson_id=lessons().propose(candidate['topic'],candidate['lesson'],candidate['applies_when'])
        return {'id':lesson_id,'candidate':candidate,'usage':usage,'status':'PENDING_HUMAN',
                'source_run_id':body.run_id,'source_case_id':body.case_id}
    except ValueError as exc:raise HTTPException(422,str(exc)) from None
    except Exception:raise HTTPException(502,'Reflection failed; inspect provider access and response format') from None


class KillSwitchRequest(BaseModel):
    enabled:bool
    reason:str=Field(min_length=3,max_length=300)

@app.get('/controls')
def control_status():
    return {'kill_switch_enabled':broker().kill_switch_enabled(),'live_broker_enabled':False}

@app.post('/controls/kill-switch')
def change_kill_switch(body:KillSwitchRequest,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    return broker().set_kill_switch(body.enabled,body.reason)


def market_provenance():
    if market_source()!='nsepython':
        return {'provider':market_source(),'synthetic':market_source()=='synthetic'}
    path=nse_dataset_directory()/'manifest.json'
    details=json.loads(path.read_text())
    result={k:details.get(k) for k in ('provider','status','requested_start','requested_end','membership_mode',
        'membership_asof','survivorship_bias','price_adjustment','universe_selection','symbols','sha256','limitation','universe_id','universe_name','selection_bias','coverage_policy','history_availability_note')}
    try:result['dataset_dir']=str(nse_dataset_directory().resolve().relative_to(DATA.resolve()))
    except ValueError:result['dataset_dir']=str(nse_dataset_directory().resolve())
    result['universe_id']=details.get('universe_id') or market_config().get('universe_id','nifty20')
    return result

class SelectionRequest(BaseModel):
    asof:str|None=None
    reference_capital:float=Field(default=200000,ge=1000,le=100000000)

@app.post('/market/selection')
def stock_selection(body:SelectionRequest):
    from aegistrade.selection import prepare_selection_features,rank_candidates,SelectionPolicy
    from dataclasses import asdict
    run_frame,source,provenance=market_snapshot_context()
    f=prepare_selection_features(run_frame)
    try:
        if body.asof:f=f[f.Date<=pd.Timestamp(body.asof)]
    except ValueError:raise HTTPException(422,'Invalid as-of date') from None
    if f.empty:raise HTTPException(422,'No data on or before the selected date')
    when=f.Date.max()
    if provenance.get('requested_start') and when<pd.Timestamp(provenance['requested_start']):
        raise HTTPException(422,'Stock selection cannot predate the frozen-universe evaluation start')
    daily=f[f.Date==when]
    audit=rank_candidates(daily,equity=body.reference_capital,cash=body.reference_capital)
    return {'asof':str(when.date()),'reference_capital':body.reference_capital,
            'policy':asdict(SelectionPolicy()),'audit':audit,'provenance':provenance,
            'note':'Deterministic shortlist, not order approval. C2 research and human approval remain mandatory for supervised submissions.'}


@app.get('/market/datasets')
def market_datasets():
    from aegistrade.universes import catalogue
    from aegistrade.dataset_jobs import status
    active=nse_dataset_directory() if market_source()=='nsepython' else DATA/'__no_active_nse_dataset__'
    rows=catalogue(DATA,active,legacy=legacy_nse_directory())
    for row in rows:row['preparation']=status(DATA,row['id'])
    return {'datasets':rows,'generation_calls':0}


@app.get('/market/dataset')
def market_dataset_status(universe_id:str|None=None):
    from aegistrade.universes import folder
    from aegistrade.dataset_jobs import status
    key=universe_id or market_config().get('universe_id','nifty20')
    try:target=folder(DATA,key,legacy_nse_directory())
    except ValueError as exc:raise HTTPException(422,str(exc)) from None
    path=target/'manifest.json'
    return {'universe_id':key,'active_source':market_source(),
            'active':market_source()=='nsepython' and target.resolve()==nse_dataset_directory().resolve(),
            'available':path.exists(),'manifest':json.loads(path.read_text()) if path.exists() else None,
            'preparation':status(DATA,key),
            'cached_chunks':sum(1 for _ in (target/'chunks').glob('*/*.csv')) if target.exists() else 0}


class DatasetPreparation(BaseModel):
    universe_id:str
    start_date:date
    end_date:date

@app.post('/market/dataset/prepare')
def prepare_nse_dataset(body:DatasetPreparation,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    from aegistrade.dataset_jobs import prepare
    try:return prepare(DATA,body.universe_id,body.start_date,body.end_date,legacy=legacy_nse_directory())
    except ValueError as exc:raise HTTPException(422,str(exc)) from None


class InferenceBackendChoice(BaseModel):
    backend:str

@app.get('/inference/backends')
def inference_backends():
    """Readiness of every transport for the dashboard dropdown. Never returns keys or logins."""
    requests_total.labels('inference_backends').inc()
    listing=backend_options()
    for option in listing['options']:option.pop('binary',None)
    return listing

@app.post('/inference/backend')
def choose_inference_backend(body:InferenceBackendChoice,x_reviewer_token:str|None=Header(default=None)):
    """Switch Claude CLI / Codex CLI / OpenRouter without a restart. Saved runs stay bound to the backend they started on."""
    auth(x_reviewer_token)
    try:select_backend(body.backend)
    except ValueError as exc:raise HTTPException(422,str(exc)) from None
    info=backend_info();info.pop('binary',None)
    return {'selected':info['backend'],'inference':info,'agent_model':model_name(),
            'llm_experiments_enabled':info['ready'] and os.getenv('AEGIS_ENABLE_LLM_EXPERIMENTS','false').lower()=='true'}


class DatasetActivation(BaseModel):
    acknowledge_provisional_data:bool=False
    universe_id:str|None=None

@app.post('/market/dataset/activate')
def activate_nse_dataset(body:DatasetActivation,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    if not body.acknowledge_provisional_data:raise HTTPException(400,'Acknowledge dataset provenance and corporate-action limitations before activation')
    from aegistrade.nse_data import load_dataset
    from aegistrade.universes import folder,profile,validate_manifest
    key=body.universe_id or market_config().get('universe_id','nifty20')
    try:
        target=folder(DATA,key,legacy_nse_directory());data,manifest=load_dataset(target)
        validate_manifest(key,manifest)
        prepared=prepare_indicators(data)
    except (ValueError,FileNotFoundError,KeyError):raise HTTPException(422,'A complete validated dataset is required; prepare the selected universe first') from None
    global _frame
    with _market_lock:
        legacy=legacy_nse_directory()
        def stored(path):
            try:return str(path.resolve().relative_to(DATA.resolve()))
            except ValueError:return str(path.resolve())
        config={'source':'nsepython','universe_id':key,'dataset_dir':stored(target),'legacy_dataset_dir':stored(legacy)}
        tmp=DATA/('market_config.'+uuid.uuid4().hex+'.tmp');tmp.write_text(json.dumps(config,indent=2));tmp.replace(DATA/'market_config.json')
        _frame=prepared
    return {'activated':True,'source':'nsepython','universe_id':key,'universe_name':profile(key)['name'],'symbols':len(manifest['symbols']),'rows':len(data),
            'note':'New activity uses this dataset. Existing portfolio workers keep their captured input; saved runs retain original provenance.'}


@app.get('/market/ohlcv.csv')
def export_active_ohlcv():
    data=frame()[['Date','Symbol','Open','High','Low','Close','Volume']].copy()
    data['Date']=data.Date.dt.strftime('%Y-%m-%d')
    return StreamingResponse(iter([data.to_csv(index=False)]),media_type='text/csv',
        headers={'Content-Disposition':'attachment; filename="aegistrade_active_ohlcv.csv"'})


@app.get('/knowledge/status')
def knowledge_status():
    from aegistrade.corpus import corpus_info
    info=corpus_info();path=DATA/'rag'/'index_status.json'
    built=json.loads(path.read_text()) if path.exists() else None
    mode=os.getenv('AEGIS_RETRIEVAL_MODE','offline')
    expected_store='QdrantIndex' if os.getenv('AEGIS_QDRANT_URL') else 'ChromaIndex'
    verified=bool(built and built.get('mode')==mode and built.get('corpus',{}).get('sha256')==info['sha256'] and
                  (mode!='neural' or built.get('vector_store')==expected_store))
    return {'mode':mode,'corpus':info,'verified_index_for_current_corpus':verified,
            'index':built,'pipeline':'BM25 + MiniLM vectors + RRF + cross-encoder' if mode=='neural' else 'BM25 + TF-IDF surrogate + RRF + lexical rerank',
            'generation':'Retrieved passages feed C2 via MCP. This screen performs retrieval only, not paid answer generation.'}

class CompanyResearchRequest(BaseModel):
    symbol:str=Field(pattern=r'^[A-Z0-9][A-Z0-9_&-]{1,29}$')
    signal_date:date
    refresh:bool=False

@app.get('/company/research')
def company_research_status(symbol:str,signal_date:date):
    from aegistrade.company_research import read_company_research
    try:return read_company_research(symbol,signal_date.isoformat())
    except (ValueError,KeyError,TypeError,OSError):raise HTTPException(422,'Invalid or changed company evidence pack') from None

@app.post('/company/research/prepare')
def prepare_company_evidence(body:CompanyResearchRequest,x_reviewer_token:str|None=Header(default=None)):
    """Public archive download/extraction; no paid model request. Reviewer-authorized bounded work."""
    auth(x_reviewer_token)
    f=frame()
    if body.symbol not in set(f.Symbol) or not ((f.Symbol==body.symbol)&(f.Date.dt.date==body.signal_date)).any():
        raise HTTPException(422,'Select a symbol/session present in the active dataset')
    from aegistrade.company_research import prepare_company_research
    try:return prepare_company_research(body.symbol,body.signal_date.isoformat(),refresh=body.refresh)
    except Exception:raise HTTPException(502,'Public company archive unavailable or invalid; no model calls made. Retry preparation later.') from None

# C2 historical portfolio jobs: paid consent and reviewer auth precede all model work.
from aegistrade.c2_portfolio import C2PortfolioSettings,C1PortfolioSettings

def _paid_c2_portfolio_auth(token,consent):
    auth(token)
    if not consent:raise HTTPException(400,'Explicit paid-run consent is required')
    if os.getenv('AEGIS_ENABLE_LLM_EXPERIMENTS','false').lower()!='true':
        raise HTTPException(403,'Enable external model experiments in the private .env')
    try:require_backend_ready()
    except ValueError as exc:raise HTTPException(503,str(exc)) from None

@app.post('/simulation/c2/run')
def c2_portfolio_start(body:C2PortfolioSettings,x_reviewer_token:str|None=Header(default=None)):
    _paid_c2_portfolio_auth(x_reviewer_token,body.consent_to_paid_calls)
    from aegistrade.c2_portfolio import create_run,launch,status
    try:
        run_frame,source,provenance=market_snapshot_context()
        rid=create_run(run_frame,body,source=source,provenance=provenance)
        launch(rid,run_frame);return status(rid)
    except ValueError as e:raise HTTPException(422,str(e)) from None

@app.post('/simulation/c1/run')
def c1_portfolio_start(body:C1PortfolioSettings,x_reviewer_token:str|None=Header(default=None)):
    raise HTTPException(410,'C1 portfolio creation was retired. Use C2 portfolio; C1 remains only as the same-case single-agent baseline in AI Experiment. Existing C1 saved runs remain readable.')

@app.get('/simulation/c2/recent')
def c2_portfolio_recent():
    from aegistrade.c2_portfolio import root
    runs=[]
    for path in sorted(root().glob('*/state.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:20]:
        try:
            s=json.loads(path.read_text());runs.append({k:s[k] for k in ('run_id','created_utc','status','settings')})
        except (OSError,ValueError,KeyError):continue
    return {'runs':runs}


@app.get('/simulation/c2/notifications')
def c2_portfolio_notifications():
    """Small read-only inbox for runs paused at a human override checkpoint."""
    from aegistrade.c2_portfolio import root
    alerts=[]
    for path in sorted(root().glob('*/state.json'),key=lambda p:p.stat().st_mtime,reverse=True):
        try:
            state=json.loads(path.read_text());pending=state.get('pending_human_override')
            if state.get('status')!='PAUSED_HUMAN_OVERRIDE' or not pending:continue
            alerts.append({'notification_id':pending.get('notification_id',pending['override_id']),'override_id':pending['override_id'],'run_id':state['run_id'],
                'created_utc':pending.get('created_utc'),'symbol':pending.get('symbol'),
                'proposed_action':pending.get('proposed_action'),'signal_date':pending.get('signal_date'),
                'signal_close_price':pending.get('signal_close_price'),'entry_price':pending.get('entry_price'),
                'quantity':pending.get('quantity'),'gross_position_pnl_at_signal':pending.get('gross_position_pnl_at_signal'),
                'gross_position_return_pct_at_signal':pending.get('gross_position_return_pct_at_signal'),
                'review_trigger':pending.get('review_trigger','EVIDENCE_BLOCK'),
                'technical_strategy':pending.get('technical_strategy'),
                'message':pending.get('blocking_reason','Human review required')[:240]})
        except (OSError,ValueError,KeyError,TypeError):continue
    return {'count':len(alerts),'notifications':alerts[:20]}

@app.get('/simulation/c2/status/{run_id}')
def c2_portfolio_status(run_id:str):
    from aegistrade.c2_portfolio import status
    try:return status(run_id)
    except FileNotFoundError:raise HTTPException(404,'C2 portfolio run not found') from None
    except ValueError:raise HTTPException(422,'Invalid C2 portfolio run') from None

class C2PortfolioResume(BaseModel):
    additional_model_calls:int=Field(default=48,ge=0,le=2400)
    consent_to_paid_calls:bool=False
    auto_ragas:bool|None=None

class HumanEvidenceOverrideReview(BaseModel):
    override_id:str=Field(pattern=r'^[0-9a-f]{32}$')
    decision:str
    reviewer:str=Field(default='',max_length=80)
    rationale:str=Field(default='',max_length=500)

def frame_for_saved_portfolio(run_id):
    """Resolve original NSE data by checksum, not whichever universe is active now."""
    from aegistrade.c2_portfolio import load
    from aegistrade.universes import folder,PROFILES
    from aegistrade.nse_data import load_dataset
    state=load(run_id)
    if state.get('data_source')!='nsepython':return frame()
    provenance=state.get('data_provenance',{});expected=provenance.get('sha256')
    for key in PROFILES:
        target=folder(DATA,key,legacy_nse_directory());manifest=target/'manifest.json'
        if not manifest.exists():continue
        saved=json.loads(manifest.read_text())
        if expected and saved.get('sha256')==expected:
            data,_=load_dataset(target);return prepare_indicators(data)
    raise ValueError('Original frozen-universe dataset is missing or changed; restore it before resuming this portfolio')


@app.post('/simulation/c2/resume/{run_id}')
def c2_portfolio_resume(run_id:str,body:C2PortfolioResume,x_reviewer_token:str|None=Header(default=None)):
    _paid_c2_portfolio_auth(x_reviewer_token,body.consent_to_paid_calls)
    from aegistrade.c2_portfolio import resume,status
    try:resume(run_id,frame_for_saved_portfolio(run_id),body.additional_model_calls,auto_ragas=body.auto_ragas);return status(run_id)
    except FileNotFoundError:raise HTTPException(404,'C2 portfolio run not found') from None
    except ValueError as e:raise HTTPException(409,str(e)) from None

@app.post('/simulation/c2/pause/{run_id}')
def c2_portfolio_pause(run_id:str,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    from aegistrade.c2_portfolio import state_path
    try:
        path=state_path(run_id)
        if not path.exists():raise HTTPException(404,'C2 portfolio run not found')
        (path.parent/'cancel').touch();return {'pause_requested':True,'note':'Stops at the next safe boundary; an active provider request may finish.'}
    except ValueError:raise HTTPException(422,'Invalid run ID') from None

@app.post('/simulation/c2/human-override/{run_id}')
def c2_human_evidence_override(run_id:str,body:HumanEvidenceOverrideReview,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    from aegistrade.c2_portfolio import resolve_human_override,status
    try:
        resolve_human_override(run_id,frame_for_saved_portfolio(run_id),body.override_id,body.decision.upper(),body.reviewer,body.rationale)
        return status(run_id)
    except FileNotFoundError:raise HTTPException(404,'C2 portfolio run not found') from None
    except ValueError as exc:raise HTTPException(409,str(exc)) from None

@app.get('/simulation/c2/research/{run_id}/{decision_id}')
def c2_portfolio_research(run_id:str,decision_id:str):
    from aegistrade.c2_portfolio import state_path,valid_id
    try:path=state_path(run_id).parent/'research'/f'{valid_id(decision_id)}.json'
    except ValueError:raise HTTPException(422,'Invalid research ID') from None
    if not path.exists():raise HTTPException(404,'Research record not found')
    return json.loads(path.read_text())


class PortfolioLessonDraft(BaseModel):
    run_id:str
class PortfolioLessonReview(BaseModel):
    candidate_id:str
    decision:str
    reason:str
    lesson:str|None=None
    applies_when:str|None=None
class PortfolioLessonFreeze(BaseModel):
    candidate_ids:list[str]

@app.get('/portfolio-lessons')
def portfolio_lessons_get():
    from aegistrade import portfolio_memory as memory
    try:return {'candidates':memory.list_candidates(),'versions':memory.list_versions(),'model_calls':0}
    except ValueError as exc:raise HTTPException(422,str(exc)) from None

@app.post('/portfolio-lessons/draft')
def portfolio_lessons_draft(body:PortfolioLessonDraft,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    from aegistrade import portfolio_memory as memory
    try:return memory.draft_from_run(body.run_id)
    except ValueError as exc:raise HTTPException(422,str(exc)) from None

@app.post('/portfolio-lessons/review')
def portfolio_lessons_review(body:PortfolioLessonReview,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    from aegistrade import portfolio_memory as memory
    try:
        memory.review(body.candidate_id,body.decision,body.reason,body.lesson,body.applies_when)
        return {'ok':True,'model_calls':0}
    except ValueError as exc:raise HTTPException(422,str(exc)) from None

@app.post('/portfolio-lessons/freeze')
def portfolio_lessons_freeze(body:PortfolioLessonFreeze,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    from aegistrade import portfolio_memory as memory
    try:return memory.freeze(body.candidate_ids)
    except ValueError as exc:raise HTTPException(422,str(exc)) from None

# C1 and C2 share durable job controls; a run's frozen research_flow never changes.
app.add_api_route('/simulation/c1/recent',c2_portfolio_recent,methods=['GET'])
app.add_api_route('/simulation/c1/status/{run_id}',c2_portfolio_status,methods=['GET'])
app.add_api_route('/simulation/c1/resume/{run_id}',c2_portfolio_resume,methods=['POST'])
app.add_api_route('/simulation/c1/pause/{run_id}',c2_portfolio_pause,methods=['POST'])
app.add_api_route('/simulation/c1/research/{run_id}/{decision_id}',c2_portfolio_research,methods=['GET'])

# C0 completes synchronously. C1 and C2 use their existing durable workers.
from aegistrade.portfolio_comparison import ComparisonSettings

@app.post('/research/portfolio-comparison/run')
def portfolio_comparison_run(body:ComparisonSettings,x_reviewer_token:str|None=Header(default=None)):
    _paid_c2_portfolio_auth(x_reviewer_token,body.consent_to_paid_calls)
    try:
        from aegistrade.portfolio_comparison import create
        run_frame,source,provenance=market_snapshot_context()
        return create(run_frame,body,source=source,provenance=provenance)
    except ValueError as exc:raise HTTPException(422,str(exc)) from None

@app.get('/research/portfolio-comparison/status/{run_id}')
def portfolio_comparison_status(run_id:str):
    try:
        from aegistrade.portfolio_comparison import status
        return status(run_id)
    except FileNotFoundError:raise HTTPException(404,'Comparison run not found') from None
    except ValueError as exc:raise HTTPException(422,str(exc)) from None

@app.get('/research/portfolio-comparison/recent')
def portfolio_comparison_recent():
    from aegistrade.portfolio_comparison import recent
    return recent()

class ReviewedNewsletterImport(BaseModel):
    symbol:str=Field(pattern=r'^[A-Z0-9][A-Z0-9_&-]{1,29}$')
    signal_date:date
    reviewer:str=Field(min_length=3,max_length=100)
    jsonl:str=Field(min_length=100,max_length=12000)

@app.post('/company-research/import-news')
def import_reviewed_news(body:ReviewedNewsletterImport,x_reviewer_token:str|None=Header(default=None)):
    auth(x_reviewer_token)
    from aegistrade.c2_portfolio import root,active
    if any(active(p.parent.name) for p in root().glob('*/state.json')):
        raise HTTPException(409,'Pause portfolio workers before importing evidence')
    import tempfile
    from aegistrade.company_research import import_archived_news
    try:
        with tempfile.TemporaryDirectory(prefix='aegis-reviewed-news-') as tmp:
            path=Path(tmp)/'news.jsonl';path.write_text(body.jsonl)
            return import_archived_news(body.symbol,body.signal_date.isoformat(),path,reviewer=body.reviewer)
    except (ValueError,KeyError,TypeError) as exc:raise HTTPException(422,str(exc)) from None


@app.get('/company/evidence-library/status')
def company_evidence_library_status():
    from aegistrade.evidence_library import library_status
    return library_status()
