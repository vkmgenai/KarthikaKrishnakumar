"""AegisTrade AI local Streamlit console — simulation-only research and teaching UI.

Design goals: native accessible Streamlit theme, no global color CSS overrides,
readable on a 13-inch MacBook, clear pending approvals and safe demo controls.
"""
from __future__ import annotations

import json
import os
from urllib.parse import quote

import pandas as pd
import requests
import streamlit as st

st.set_page_config(
    page_title="AegisTrade AI | Research Console",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
    menu_items={"About": "AegisTrade AI — simulation-only GenAI capstone prototype."},
)

# Deliberately avoid styling every sidebar descendant. Streamlit themes control
# foreground/background contrast; unscoped CSS made some widgets unreadable.
st.markdown(
    """<style>
    [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] {display:none;}
    .block-container {max-width: 1440px; padding-top: 1.2rem; padding-bottom: 3rem;}
    h1 {letter-spacing: -.025em;}
    div[data-testid="stHorizontalBlock"] {gap: 0.85rem;}
    div[class*="st-key-strategy_tile_"] button {min-height:170px; padding:24px; text-align:left; justify-content:flex-start; align-items:flex-start;}
    div[class*="st-key-strategy_tile_"] button p {font-size:1.08rem; line-height:1.65; text-align:left;}
    div[data-testid="stRadio"] > label {display:none;}
    div[data-testid="stRadio"] div[role="radiogroup"] {gap:.18rem;}
    div[data-testid="stRadio"] div[role="radiogroup"] label {padding:.55rem .7rem; border-radius:.5rem;}
    div[data-testid="stRadio"] div[role="radiogroup"] label:hover {background:rgba(49, 51, 63, .06);}
    div[class*="st-key-notification_anchor"] {margin-top:0;}
    div[class*="st-key-notification_anchor"] button {position:fixed; top:.7rem; right:6.2rem; z-index:10000001; width:max-content !important; min-width:0; font-size:1rem !important; border:0 !important; background:transparent !important; box-shadow:none !important;}
    div[class*="st-key-global_universe_selector"] {position:sticky; top:3.25rem; z-index:100; background:var(--background-color); padding:.35rem 0; box-sizing:border-box;}
    div[class*="st-key-global_universe_selector"],
    div[class*="st-key-global_provider_selector"] {width:calc(133.333% + .57rem); max-width:none; min-width:0; margin-left:calc(-33.333% - .57rem);}
    div[data-testid="stAppViewContainer"]:has(div[class*="st-key-global_provider_selector"]),
    section.main:has(div[class*="st-key-global_provider_selector"]),
    div[data-testid="stMainBlockContainer"]:has(div[class*="st-key-global_provider_selector"]),
    div[data-testid="stColumn"]:has(div[class*="st-key-global_provider_selector"]),
    div[data-testid="stVerticalBlock"]:has(div[class*="st-key-global_provider_selector"]),
    div[data-testid="stVerticalBlockBorderWrapper"]:has(div[class*="st-key-global_provider_selector"]) {overflow:visible !important;}
    div[class*="st-key-global_provider_selector"] {position:relative !important; top:auto; z-index:1; background:var(--background-color); padding:.55rem .8rem; border:1px solid rgba(49, 51, 63, .2); border-radius:.75rem; box-sizing:border-box; align-self:flex-start;}
    div[class*="st-key-simulation_notice"] {margin-top:.5rem;}
    div[class*="st-key-simulation_notice"] p {font-size:.82rem; line-height:1.35;}
    div[class*="st-key-saved_simulation_section"] details summary {font-size:calc(1rem + 10pt) !important;}
    </style>""",
    unsafe_allow_html=True,
)

from app.client_errors import APIError
from app.live_progress import render_c2_progress
from app.portfolio_view import restore_flow,remember_result,flow_of
from app.backend_compat import compatible_backend,UI_API_CONTRACT

API = os.getenv("AEGIS_API_URL", "http://127.0.0.1:8000").rstrip("/")
PAGES = (
    "Research Universe Setup",
    "E2E C2 Simulation",
    "Multi Agent Comparison",
    "Capstone Evaluation",
    "Policy Knowledge",
    "Learning & Lessons",
)


def get(path: str, timeout: int = 60):
    response = requests.get(API + path, timeout=timeout)
    if not response.ok:
        raise APIError.from_response(response)
    return response.json()


def post(path: str, payload: dict, reviewer_token: str = "", timeout: int = 90):
    headers = {"X-Reviewer-Token": reviewer_token} if reviewer_token else {}
    response = requests.post(API + path, json=payload, headers=headers, timeout=timeout)
    if not response.ok:
        raise APIError.from_response(response)
    return response.json()


@st.fragment(run_every="5s")
def render_ragas_evaluation(source: str, run_id: str, reviewer_token: str):
    """Run a bounded, explicitly authorized RAGAS evaluation of this saved run."""
    auto_status={}
    try:
        auto_status_response=requests.get(f'{API}/evaluation/ragas/status/{quote(source,safe="")}/{quote(run_id,safe="")}',timeout=15)
        if auto_status_response.ok:auto_status=auto_status_response.json()
    except Exception:
        pass
    status_value=auto_status.get('status')
    with st.expander('RAGAS metrics for this saved run',expanded=status_value in {'QUEUED','RUNNING','FAILED'}):
        st.caption('Scores are attached to this run ID and retained beside its saved result. Judge metrics make external model calls; Recall@5 runs on the labeled retrieval development set for this run’s corpus and retrieval mode.')
        if status_value in {'QUEUED','RUNNING'}:
            scored=int(auto_status.get('scored_examples',0))
            available=int(auto_status.get('available_trace_examples',auto_status.get('max_examples',0)))
            st.info(f"Live RAGAS is {status_value.lower()}: {scored}/{min(available, int(auto_status.get('max_examples',5)))} selected examples scored so far ({available} traces captured). Scoring runs in the background and does not pause the simulation.")
        elif status_value=='COMPLETED' and auto_status.get('phase')=='FINISHED':
            st.success(f"Live RAGAS finished with {int(auto_status.get('examples',0))} scored trace examples.")
        elif status_value=='NO_TRACES':
            st.info('Live RAGAS was enabled, but this run generated no eligible policy retrieval traces to score.')
        elif status_value=='FAILED':
            st.warning('Automatic RAGAS did not finish: '+str(auto_status.get('message') or auto_status.get('error_type') or 'unknown error'))
        max_examples=st.number_input('Unique saved cases to score',min_value=1,max_value=50,value=1,step=1,key='ragas_samples_'+source+'_'+run_id)
        st.caption('Each selected case contributes one consolidated C2 decision: repeated agent lookups, variants and repetitions do not consume additional sample slots. Each case still runs several independent RAGAS judges, so start small and increase deliberately.')
        consent=st.checkbox('I authorize the RAGAS judge calls for this saved run',key='ragas_consent_'+source+'_'+run_id)
        if st.button('Run RAGAS evaluation',key='ragas_run_'+source+'_'+run_id,
                     disabled=not (reviewer_token and consent)):
            try:
                with st.spinner('Scoring saved C2 traces and the matching retrieval index...'):
                    report=post('/evaluation/ragas/run',{'source':source,'run_id':run_id,
                        'max_examples':int(max_examples),'consent_to_paid_calls':True},
                        reviewer_token,timeout=1800)
                st.session_state['ragas_report_'+source+'_'+run_id]=report
                st.success(f"Saved RAGAS report for run {run_id} ({report['examples']} traces scored).")
            except Exception as exc:
                fail('RAGAS could not evaluate this saved run.',exc)
        report=st.session_state.get('ragas_report_'+source+'_'+run_id)
        if report is None:
            response=requests.get(f'{API}/evaluation/ragas/result/{quote(source,safe="")}/{quote(run_id,safe="")}',timeout=15)
            if response.ok:report=response.json()
            elif response.status_code!=404:
                try:fail('Could not load the saved RAGAS report.',APIError.from_response(response))
                except Exception:fail('Could not load the saved RAGAS report.')
        if report:
            labels=(('Recall@5','recall_at_5'),('Faithfulness','faithfulness'),('Hallucination Rate','hallucination_rate'),
                    ('Context precision','context_precision'),('Context recall','context_recall'),('Noise sensitivity','noise_sensitivity'))
            cols=st.columns(3)
            for index,(label,key) in enumerate(labels):
                value=report.get('metrics',{}).get(key)
                cols[index%3].metric(label,'—' if value is None else f'{float(value):.1%}')
            st.caption(f"{report.get('examples',0)} / {report.get('available_trace_examples', report.get('examples', 0))} eligible traces scored · {report.get('evaluation_mode','manual')} evaluation · {report.get('retrieval_mode','manual')} retrieval · model {report.get('model','unknown')} · {report.get('executed_at_utc','')}")
            st.info('Faithfulness and noise sensitivity use all successful policy, market, company, dated-web, and strategy-check observations saved with the run. Context precision/recall stay scoped to the policy passages retrieved for each query. “Unsupported by recorded evidence” is 1 − faithfulness; it is a proxy, not a verified factual-error rate. Failed or missing evidence calls are not available to support claims.')
            if report.get('label_note'):st.caption(report['label_note'])


def fail(message: str, error: Exception | None = None):
    if isinstance(error,APIError):
        st.error(message+' '+error.detail)
        if error.action:st.info(error.action)
    else:st.error(message)
    if error is not None:
        with st.expander("Technical details"):
            st.code(str(error))


def render_table(records, caption: str = "", height: int = 320):
    frame = pd.DataFrame(records)
    if frame.empty:
        st.info("There are no records to display yet.")
    else:
        st.dataframe(frame, use_container_width=True, hide_index=True, height=height)
    if caption:
        st.caption(caption)


def _flat_rows(value, prefix=''):
    """Turn saved settings into readable key/value rows without exposing raw JSON."""
    rows=[]
    if isinstance(value,dict):
        for key,item in value.items():
            label=(prefix+' · ' if prefix else '')+str(key).replace('_',' ').title()
            if isinstance(item,dict):rows.extend(_flat_rows(item,label))
            elif isinstance(item,list):rows.append({'Setting':label,'Value':str(len(item))+' recorded items'})
            elif item is not None:rows.append({'Setting':label,'Value':str(item)})
    return rows


def render_pnl_contribution(metrics):
    """Render signed attribution for normal C2 and human-override positions."""
    if metrics.empty or 'mode' not in metrics.columns:return
    c2=metrics[metrics['mode']=='C2']
    if c2.empty:return
    row=c2.iloc[0]
    realized=float(row.get('realized_pnl') or 0);unrealized=float(row.get('unrealized_pnl') or 0)
    total=realized+unrealized
    override_realized=float(row.get('human_override_realized_pnl') or 0)
    override_unrealized=float(row.get('human_override_unrealized_pnl') or 0)
    override=override_realized+override_unrealized;normal=total-override
    st.markdown('#### C2 P&L contribution')
    a,b,c=st.columns(3)
    a.metric('Normal C2 contribution',f'₹{normal:,.2f}',f'{100*normal/float(row["initial_capital"]):+.2f}% of initial capital')
    b.metric('Human-override contribution',f'₹{override:,.2f}',f'{100*override/float(row["initial_capital"]):+.2f}% of initial capital')
    c.metric('Combined C2 profit',f'₹{total:,.2f}',f'{float(row.get("total_return_pct") or 0):+.2f}% total return')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8.5,3.6));fig.patch.set_alpha(0);ax.set_facecolor('none')
    colors=['#2563eb','#f59e0b']
    if normal>=0 and override>=0 and total>0:
        ax.pie([normal,override],labels=['Normal C2','Human override'],colors=colors,startangle=90,counterclock=False,
               autopct=lambda p:f'{p:.1f}%',pctdistance=.78,wedgeprops={'width':.38,'edgecolor':'white','linewidth':3},
               textprops={'fontsize':10})
        ax.text(0,0.08,'Combined C2 P&L',ha='center',va='center',fontsize=10,color='#64748b')
        ax.text(0,-0.10,f'₹{total:,.2f}',ha='center',va='center',fontsize=15,fontweight='bold',color='#13233f')
        ax.axis('equal')
    else:
        values=[normal,override];bars=ax.barh(['Normal C2','Human override'],values,color=colors,height=.48)
        ax.axvline(0,color='#64748b',linewidth=1)
        ax.bar_label(bars,labels=[f'₹{x:,.2f}' for x in values],padding=5,fontsize=10)
        ax.set_title('Signed P&L contribution',loc='left',fontsize=12,fontweight='bold');ax.spines[['top','right','left']].set_visible(False)
    st.pyplot(fig,width='content');plt.close(fig)
    closed=int(row.get('human_override_closed_positions') or 0);opened=int(row.get('human_override_open_positions') or 0)
    st.caption(f'Override attribution: ₹{override_realized:,.2f} realized + ₹{override_unrealized:,.2f} unrealized · {closed} closed override positions · {opened} open. Override P&L is already included in the combined C2 total and must not be added again.')
    st.info('This chart shows attribution inside this run, not causal uplift. Exact incremental benefit requires an otherwise identical no-override counterfactual run.')


def render_override_review(result, pending, reviewer_token, key_prefix='portfolio_override'):
    """Require an attested rationale only when acting against the original C2 block."""
    linked_exit=pending.get('review_trigger')=='LINKED_POSITION_EXIT'
    if linked_exit:st.warning('C2 recommends SELL for a position opened through HUMAN_EVIDENCE_OVERRIDE. Confirm the linked exit or keep holding; protective code exits never wait.')
    else:st.warning('C2 blocked a technically positive '+pending['proposed_action']+' because evidence is insufficient. The original C2 decision remains BLOCKED.')
    with st.container(border=True):
        st.markdown('#### HUMAN_EVIDENCE_OVERRIDE review')
        st.write('**'+pending['symbol']+' · '+pending['proposed_action']+' · '+str(pending.get('technical_strategy'))+'**')
        price_columns=st.columns(3 if pending.get('entry_price') is not None else 1)
        signal_price=pending.get('signal_close_price')
        price_columns[0].metric('Signal-date close',f"₹{float(signal_price):,.2f}" if signal_price is not None else 'Not recorded')
        if pending.get('entry_price') is not None:
            price_columns[1].metric('Position entry price',f"₹{float(pending['entry_price']):,.2f}")
            change=pending.get('gross_position_return_pct_at_signal')
            price_columns[2].metric('Change since entry',f"{float(change):+.2f}%" if change is not None else 'Not recorded')
            gross=pending.get('gross_position_pnl_at_signal')
            st.caption('Held quantity: '+str(pending.get('quantity'))+' · Gross mark-to-market at signal close: '+(f"₹{float(gross):+,.2f}" if gross is not None else 'not recorded')+'. Actual later-open execution, fees and slippage can change realized P&L.')
        else:st.caption('This is the completed signal-date close, not the later-open simulated BUY fill price.')
        st.write(pending['blocking_reason'])
        choices=['KEEP_HOLDING','APPROVE_EXIT'] if linked_exit else ['KEEP_BLOCKED','APPROVE_OVERRIDE']
        display=st.radio('Human intervention',choices,horizontal=True,key=key_prefix+'_decision')
        decision={'KEEP_HOLDING':'KEEP_BLOCKED','APPROVE_EXIT':'APPROVE_OVERRIDE'}.get(display,display)
        reviewer='';reason='';approve=decision=='APPROVE_OVERRIDE'
        if approve:
            st.caption('You are acting against the guarded C2 block. Signature and rationale are required for auditability.')
            reviewer=st.text_input('Reviewer name or initials',key=key_prefix+'_reviewer')
        else:st.caption('The original C2 block is retained. A rationale is optional; the authenticated decision and timestamp remain in the ledger.')
        reason=st.text_area('Human rationale (required to approve; optional to keep the block)',max_chars=500,
            key=key_prefix+'_reason',height=90,placeholder='Explain the evidence or reasoning behind this decision.')
        st.caption('Protective stop, trailing stop and take-profit exits remain automatic. An approved BUY is linked to all later reviews and its eventual exit.')
        disabled=not reviewer_token or (approve and (len(reviewer.strip())<2 or len(reason.strip())<3))
        if st.button('Record human decision',type='primary',disabled=disabled,key=key_prefix+'_submit'):
            try:
                updated=post('/simulation/c2/human-override/'+result['run_id'],{'override_id':pending['override_id'],'decision':decision,
                    'reviewer':reviewer,'rationale':reason},reviewer_token)
                remember_result(st.session_state,updated);st.rerun()
            except Exception as exc:fail('Human evidence override could not be recorded.',exc)


def selection_table(rows,caption='',height=320):
    labels={'ALREADY_HELD_OR_PENDING':'Already held or pending','ALREADY_HELD':'Already held','INSUFFICIENT_HISTORY':'Insufficient warm-up history',
            'LOW_LIQUIDITY':'Below turnover threshold','REGIME_ABSTAIN':'Regime requires abstention',
            'VOLATILITY_LIMIT':'Volatility limit','UNREVIEWED_PRICE_DISCONTINUITY':'Unreviewed price discontinuity',
            'NO_ENTRY_SIGNAL':'No entry signal','CAPITAL_OR_RISK_LIMIT':'Capital/risk cannot fund one share',
            'POSITION_LIMIT':'Portfolio position limit','DAILY_LOSS_LIMIT':'Daily-loss circuit breaker'}
    display=[]
    for row in rows:
        before_signal=row.get('research_order')=='EVIDENCE_BEFORE_SIGNAL'
        reason='Selected for pre-signal screening; signal and quantity are evaluated later' if row.get('selected') else 'Eligible for a later screening batch'
        display.append({'Stock':row['symbol'],'Rank':row.get('rank'),'Selected':row.get('selected',False),
            'Stage':'Before SMC signal' if before_signal else 'Technical signal shortlist',
            'Strategy':'Not evaluated yet' if before_signal else row.get('strategy','NONE'),
            'Score':None if before_signal else row.get('score'),
            'Estimated shares':None if before_signal else row.get('estimated_quantity_at_signal_close'),
            'Reason':'; '.join(labels.get(r,r) for r in row.get('reasons',[])) or (reason if before_signal else 'Eligible at signal close')})
    render_table(display,caption,height)


def architecture_capability_rows(summary,outputs):
    """Separate reference agreement, evidence work and genuine failures."""
    rows=[]
    for metric in summary.to_dict('records'):
        config=metric.get('config');cases=int(metric.get('cases') or 0)
        items=[x for x in outputs if x.get('config')==config]
        if config=='C0':
            rows.append({'Architecture':'C0 — deterministic reference','Role':'No LLM; secondary reference',
                'Route validation':'Reference by construction','Grounded company evidence':'N/A',
                'Adverse-risk flags':'N/A','Decision coverage':f'{cases}/{cases} routed',
                'Safe evidence abstentions':'N/A','Hard model/policy failures':0})
            continue
        grounded=sum(bool((x.get('company_assessment') or {}).get('citations')) for x in items)
        adverse=sum((x.get('company_assessment') or {}).get('adverse_risk') in {'ADVERSE_EVENT_FOUND','MATERIAL_ADVERSE','CONFIRMED_ADVERSE'} for x in items)
        decisions=sum((x.get('portfolio_action') or x.get('handoffs',{}).get('strategy',{}).get('payload',{}).get('portfolio_action')) in {'ENTER','EXIT','HOLD'} for x in items)
        abstain=sum((x.get('failure') or {}).get('category')=='EVIDENCE' for x in items)
        hard=sum(bool(x.get('model_errors')) and (x.get('failure') or {}).get('category')!='EVIDENCE' for x in items)
        rows.append({'Architecture':('C1 — single-agent baseline' if config=='C1' else 'C2 — multi-agent team'),
            'Role':'One agent with the complete shared tool set' if config=='C1' else 'Supervisor + market, strategy and critic specialists',
            'Route validation':f"{int(metric.get('guard_pass_count') or 0)}/{cases-abstain} decided cases passed"+(f", {abstain} abstained" if abstain else ''),
            'Grounded company evidence':f'{grounded}/{cases}','Adverse-risk flags':adverse,
            'Decision coverage':f'{decisions}/{cases}','Safe evidence abstentions':abstain,
            'Hard model/policy failures':hard})
    return rows


def heading(name: str, description: str):
    st.subheader(name)
    st.caption(description)


def metric_value(value, suffix: str = "") -> str:
    if value is None or pd.isna(value):
        return "—"
    try:
        return f"{float(value):,.2f}{suffix}"
    except (ValueError, TypeError):
        return str(value)


@st.fragment(run_every="15s")
def notification_bell(workspace_key: str):
    """Read-only local alert inbox; approvals remain on E2E C2 Simulation."""
    try:inbox=get('/simulation/c2/notifications',timeout=8)
    except Exception:return
    alerts=inbox.get('notifications',[]);ids={x['notification_id'] for x in alerts}
    seen=set(st.session_state.get('seen_human_override_notifications',[]));new=ids-seen
    if new:
        st.toast('🔔 C2 requires human review for '+str(len(new))+' decision'+('s' if len(new)!=1 else '')+'.')
        st.session_state['seen_human_override_notifications']=sorted(seen|new)
    with st.popover('🔔 Alerts',help='C2 human-review notifications'):
        st.markdown('**Human-review inbox**')
        if not alerts:st.caption('No C2 run is waiting for human intervention.')
        for alert in alerts:
            label=str(alert.get('symbol'))+' · '+str(alert.get('proposed_action'))+' · '+str(alert.get('signal_date'))
            st.write('**'+label+'**')
            if alert.get('signal_close_price') is not None:
                price_note='Signal close ₹'+f"{float(alert['signal_close_price']):,.2f}"
                if alert.get('entry_price') is not None:price_note+=' · Entry ₹'+f"{float(alert['entry_price']):,.2f}"
                st.caption(price_note)
            st.caption(('Linked exit confirmation' if alert.get('review_trigger')=='LINKED_POSITION_EXIT' else 'Evidence-block review')+' · Run '+alert['run_id'][:12])
            if st.button('Open review',key='open_override_'+alert['notification_id'],use_container_width=True):
                result=get('/simulation/c2/status/'+alert['run_id'],timeout=60)
                remember_result(st.session_state,result)
                st.session_state['portfolio_job_C2_next']=alert['run_id']
                st.session_state['portfolio_new_session_C2']=False
                st.session_state['strategy_backtest_view']='portfolio'
                st.session_state[workspace_key]='E2E C2 Simulation'
                st.rerun()


if st.session_state.pop('open_research_workspace',False):
    st.session_state['aegis_workspace']='Multi Agent Comparison'
    params=st.session_state.get('selection_research_settings',{})
    if params:
        from datetime import date as research_date
        st.session_state['ai_eval_start']=research_date.fromisoformat(params['start'])
        st.session_state['ai_eval_end']=research_date.fromisoformat(params['end'])
if st.session_state.pop('open_supervised_workspace',False):
    st.session_state['aegis_workspace']='Multi Agent Comparison'

reviewer_token = os.getenv('AEGIS_REVIEWER_TOKEN','')
nav_column, content_column = st.columns([1.5, 4.5], gap="large")
with nav_column:
    with st.container(key='simulation_notice'):
        if reviewer_token:
            st.info("SIMULATION ONLY — No live broker connection.")
        else:
            st.warning("SIMULATION ONLY — No live broker connection.\n\nSet AEGIS_REVIEWER_TOKEN in the private .env and restart to enable reviewer actions. The secret is intentionally not entered or displayed in the UI.")
    if st.session_state.get('aegis_workspace')=='Market Data & Overview':
        st.session_state['aegis_workspace']='Research Universe Setup'
    # Preserve the current selection across the workspace rename during hot reload.
    existing_workspace=st.session_state.get('aegis_workspace') or PAGES[0]
    st.session_state['aegis_workspace'] = {
        'Strategy Backtests': 'E2E C2 Simulation',
        'AI Agent Experiments': 'Multi Agent Comparison',
    }.get(existing_workspace,existing_workspace)
    # Align the workspace selector with page headings below the shared banner.
    nav_spacer = '21rem' if not reviewer_token else '23rem'
    st.markdown(f'<div style="height: {nav_spacer};"></div>', unsafe_allow_html=True)
    page = st.radio("Workspace", PAGES, key="aegis_workspace", label_visibility="collapsed")

with content_column:
    title_column,bell_column=st.columns([10,2],vertical_alignment='top')
    with title_column:
        st.markdown('<h1 style="margin:0;">🛡️ AegisTrade AI</h1>', unsafe_allow_html=True)
        st.caption("Automatic stock screening · C2 evidence research · Human-governed simulated actions")
    with bell_column:
        with st.container(key='notification_anchor'):
            notification_bell('aegis_workspace')
    try:
        health = get("/health", timeout=10)
        universe = get("/market/universe", timeout=15)
    except Exception as exc:
        fail("The dashboard cannot reach the FastAPI backend on port 8000.", exc)
        st.markdown("**Run the backend in a separate Terminal:**")
        st.code("cd /path/to/aegistrade-ai\n.venv/bin/python -m uvicorn app.api:app --host 127.0.0.1 --port 8000 --env-file .env", language="bash")
        st.caption("Then refresh this browser page. If port 8000 is occupied, check: lsof -nP -iTCP:8000 -sTCP:LISTEN")
        if st.button("Retry connection"):
            st.rerun()
        st.stop()

    if not compatible_backend(health):
        st.warning('The dashboard and API use incompatible interfaces. Restart both services from the same project folder.')
        st.caption('Backend version: '+str(health.get('version','unknown'))+' | Backend interface: '+str(health.get('ui_api_contract','legacy'))+' | Required interface: '+str(UI_API_CONTRACT))
        st.code('bash scripts/start_unix.sh',language='bash')
        st.stop()

    profiles=[];by_id={};chosen=None;selected_universe=None;dataset={}
    if health.get('universe_switching_supported'):
        try:
            profiles=get('/market/datasets')['datasets']
            by_id={item['id']:item for item in profiles}
            active=next((item['id'] for item in profiles if item['active']),'nifty20')
            universe_labels={item['name']:item['id'] for item in profiles}
            active_label=by_id[active]['name']
            with st.container(key='global_universe_selector'):
                chosen_label=st.selectbox('Selected Universe',list(universe_labels),index=list(universe_labels).index(active_label),key='market_universe_choice')
                chosen=universe_labels[chosen_label]
            selected_universe=by_id[chosen]
            dataset=get('/market/dataset?universe_id='+chosen)
        except Exception as exc:fail('Could not load research universes.',exc);st.stop()
    else:
        dataset=get('/market/dataset')
    PROVIDER_LABELS={'claude_cli':'Claude (Claude CLI login)','codex_cli':'ChatGPT (Codex CLI login)','openrouter':'OpenRouter (API key)'}
    PROVIDER_NOTES={
        'claude_cli':'Uses your signed-in Claude CLI and Claude plan allowance. Limits count CLI invocations, not internal provider requests. Response-token settings are guidance, not a hard provider token cap. Plan limits may pause a run; the USD figure the CLI reports is notional and is not billed.',
        'codex_cli':'Uses your signed-in Codex CLI and ChatGPT plan allowance. Limits count CLI invocations, not internal provider requests. Response-token settings are guidance, not a hard provider token cap. Plus limits may pause the demo; per-run USD billing is unavailable.',
        'openrouter':'Uses the OpenRouter API key in .env. Limits count HTTP model requests and cost is the usage the provider reports.'}


    def provider_selector(place):
        """Dropdown to run the AI flows on Claude, ChatGPT or OpenRouter. Returns the active backend name."""
        active=health.get('inference',{}).get('backend','openrouter')
        if not health.get('inference_backend_switch_supported'):
            st.caption('Inference provider: '+PROVIDER_LABELS.get(active,active)+'. Restart the API from this project folder to choose the provider here.')
            return active
        try:listing=get('/inference/backends',timeout=40)
        except Exception as exc:
            fail('Could not load the inference providers.',exc);return active
        options={o['backend']:o for o in listing.get('options',[])}
        names=[n for n in PROVIDER_LABELS if n in options]
        if not names:return active
        active=listing.get('selected',active)
        key='provider_'+place
        def apply_choice():
            # Runs only when the person changes the dropdown, so a run can never start on the previous provider by mistake.
            wanted=st.session_state.get(key)
            if not reviewer_token:
                st.session_state['provider_notice']='The provider has NOT changed: reviewer authorization is not configured.';return
            try:
                post('/inference/backend',{'backend':wanted},reviewer_token,timeout=40)
                st.session_state['provider_notice']='Provider changed to '+PROVIDER_LABELS.get(wanted,str(wanted))+'. New runs use it.'
            except Exception as exc:st.session_state['provider_notice']='The provider could NOT be changed: '+str(exc)[:200]
        st.session_state[key]=active if active in names else names[0]
        a,b=st.columns([3,1])
        chosen=a.selectbox('Run AI agents using',names,key=key,on_change=apply_choice,
            format_func=lambda n:PROVIDER_LABELS[n]+(' — ready' if options[n].get('ready') else ' — not ready'),
            help='The choice applies as soon as you pick it. Claude and ChatGPT use the login of their command-line tool on this computer. OpenRouter uses the API key in .env. No key or password is entered here.')
        picked=options[chosen]
        b.write('');b.write('');b.success('Active')
        notice=st.session_state.pop('provider_notice',None)
        if notice:(st.error if 'NOT' in notice else st.success)(notice)
        st.caption(('Ready. ' if picked.get('ready') else 'Not ready. ')+str(picked.get('reason',''))+' Model: '+str(picked.get('model','unknown'))+'.')
        st.caption(PROVIDER_NOTES[chosen]+' A saved C1 or C2 run stays tied to the provider it started on: switch back to resume it, or start a new run.')
        return active

    # Keep the inference provider visible in one shared, sticky location below the universe selector.
    with st.container(key='global_provider_selector'):
        provider_selector('global')


    if page == "Research Universe Setup":
        heading('Research Universe Setup','Choose a retained universe, prepare its cached history and activate it for new work. No model calls on this screen.')
        if st.button('Refresh download status', key='refresh_download_status_top'):
            st.rerun()
        if health.get('universe_switching_supported'):
            selected=selected_universe
            st.write(selected['description'])
        else:
            st.info('The running API predates universe switching. Existing data is retained; restart the API and dashboard together when workers are idle to load the selector.')
        manifest=dataset.get('manifest') or {}
        a,b,c=st.columns(3)
        a.metric('Download',str(manifest.get('status','Not downloaded')).title())
        b.metric('Selected stocks',len(manifest.get('symbols',[])) if manifest else selected['count'] if chosen else 0)
        c.metric('# of Documents',dataset.get('cached_chunks',0))
        preparation=dataset.get('preparation')
        ready=manifest.get('status')=='complete'
        is_active=dataset.get('active',dataset.get('active_source')=='nsepython')
        from datetime import date
        defaults=manifest or universe.get('provenance',{})
        ending=date.fromisoformat(defaults.get('requested_end') or universe['last_date'])
        starting=date.fromisoformat(defaults.get('requested_start') or (pd.Timestamp(ending)-pd.DateOffset(years=5)).date().isoformat())
        if chosen:
            with st.expander('Prepare or resume this universe',expanded=False):
                st.caption('Downloads public NSE data only, reusing validated history where possible. No LLM calls and no automatic activation. Newer listings can have shorter disclosed histories; code still requires indicator warm-up.')
                start=st.date_input('Dataset evaluation start',value=starting,key='dataset_start_'+chosen)
                end=st.date_input('Dataset evaluation end',value=ending,key='dataset_end_'+chosen)
                working=bool(preparation and preparation.get('worker_active'))
                download_col,_=st.columns([1,1])
                with download_col:
                    prepare_clicked=st.button('Download Universe',key='prepare_selected_universe',disabled=not bool(reviewer_token) or working)
                if prepare_clicked:
                    try:
                        post('/market/dataset/prepare',{'universe_id':chosen,'start_date':start.isoformat(),'end_date':end.isoformat()},reviewer_token,timeout=30)
                        st.rerun()
                    except Exception as exc:fail('Dataset preparation could not start.',exc)
        with st.expander('Show detailed download details',expanded=False):
            if preparation:
                from app.dataset_progress import render_preparation_progress
                render_preparation_progress(chosen,preparation,get)
            if manifest:
                st.write(f"**Requested period:** {manifest.get('requested_start')} to {manifest.get('requested_end')}")
                st.caption('Earlier cached rows provide indicator warm-up and any pre-period selection. They are outside the evaluation window.')
                st.write('**Universe rule:** '+manifest.get('universe_selection',''))
                st.write('**Membership:** '+manifest.get('membership_mode','unknown')+' · as of '+str(manifest.get('membership_asof','unknown')))
                data_caveats=[]
                if manifest.get('survivorship_bias'):data_caveats.append('Current-member or curated selection is applied backwards. Historical membership and selection bias remain; this is not a verified point-in-time index reconstruction.')
                if manifest.get('selection_bias'):data_caveats.append(manifest['selection_bias'])
                if manifest.get('price_adjustment')=='unadjusted':data_caveats.append('Raw NSE OHLCV: corporate actions and cash dividends are not reconstructed. Financial conclusions remain provisional.')
                if data_caveats:st.warning(' '.join(data_caveats))
            show_optional_universe_details=False
            if show_optional_universe_details and manifest.get('universe_ranking'):
                with st.expander('Why these stocks?',expanded=True):render_table(manifest['universe_ranking'],'Pre-period liquidity selection; no subsequent-return ranking.',height=320)
            if show_optional_universe_details and manifest.get('universe_exclusions'):
                with st.expander('Excluded from the universe screen'):render_table(manifest['universe_exclusions'])
            if manifest.get('history_availability_note'):st.caption(manifest['history_availability_note'])
            if manifest.get('errors'):st.json(manifest['errors'])
        if manifest and ready and is_active:
            st.success('This dataset is active for new charts, screening, backtests and research. Existing portfolio runs retain their original data.')
        if manifest:
            _,activate_col,csv_col=st.columns([1.5,1.5,2])
            if ready and not is_active:
                with activate_col:
                    if st.button('Use downloaded NSE data',disabled=not bool(reviewer_token)):
                        try:
                            payload={'acknowledge_provisional_data':True}
                            if chosen:payload['universe_id']=chosen
                            post('/market/dataset/activate',payload,reviewer_token)
                            for key in ('active_ohlcv_csv','company_pack','selection_preview','selection_research_settings','linked_research','open_research_workspace','open_supervised_workspace'):
                                st.session_state.pop(key,None)
                            st.rerun()
                        except Exception as exc:fail('Dataset activation failed.',exc)
            with csv_col:
                st.link_button('Prepare & Download OHLCV CSV',API+'/market/ohlcv.csv',disabled=not (ready and is_active),use_container_width=True)
            coverage=pd.DataFrame(manifest.get('coverage',[]))
            members=pd.DataFrame(selected.get('members',[])) if selected else pd.DataFrame()
            if 'Symbol' in members.columns:
                members=members.rename(columns={'Symbol':'symbol'})
            if 'symbol' not in members.columns and not members.empty:
                members=members.rename(columns={members.columns[0]:'symbol'})
            if 'Industry' in members.columns and 'Sector' not in members.columns:
                members=members.rename(columns={'Industry':'Sector'})
            if chosen!='research30':
                industry_path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config','universes','nifty100_snapshot.csv')
                industry=pd.read_csv(industry_path)[['Symbol','Industry']].rename(columns={'Symbol':'symbol','Industry':'Sector'})
                industry=industry[industry['symbol'].isin(manifest.get('symbols',[]))]
                if members.empty:
                    members=industry
                elif 'Sector' not in members.columns:
                    members=members.merge(industry,on='symbol',how='left')
            if not members.empty:
                coverage=members.merge(coverage,on='symbol',how='left') if 'symbol' in coverage.columns else members
            if not coverage.empty:
                for column in ('rows','first_date','last_date'):
                    if column not in coverage.columns:coverage[column]='Pending NSE Download'
                    else:coverage[column]=coverage[column].fillna('Pending NSE Download').replace('', 'Pending NSE Download')
                if 'Sector' not in coverage.columns:coverage['Sector']='NSE sector unavailable in frozen snapshot'
                else:coverage['Sector']=coverage['Sector'].fillna('NSE sector unavailable in frozen snapshot').replace('', 'NSE sector unavailable in frozen snapshot')
                if 'ResearchGroup' not in coverage.columns:coverage['ResearchGroup']='Not assigned'
                else:coverage['ResearchGroup']=coverage['ResearchGroup'].fillna('Not assigned').replace('', 'Not assigned')
                order=[column for column in ('symbol','rows','first_date','last_date','Sector','ResearchGroup') if column in coverage.columns]
                coverage=coverage[order].rename(columns={'symbol':'Symbol','rows':'Rows','first_date':'First date','last_date':'Last date','Sector':'Sector','ResearchGroup':'ResearchGroup'})
            with st.expander('Per-stock history coverage',expanded=True):render_table(coverage.to_dict('records'),height=300)
        with st.expander("NSE Single Stock View", expanded=True):
            st.caption("Inspect daily OHLCV prices, technical indicators and the current simulated strategy candidate.")
            st.warning("Only NSE downloaded stocks will show up here")
            selectors = st.columns([2, 1])
            with selectors[0]:
                symbol = st.selectbox("Instrument", universe["symbols"], key="overview_symbol")
            with selectors[1]:
                lookback = st.selectbox("History window", [60, 120, 180, 360, 1260, 1600], index=2, key="overview_window")
            try:
                history = get(f"/market/history?symbol={quote(symbol)}&limit={lookback}")
                snapshot = get("/research/latest?symbol=" + quote(symbol))
            except Exception as exc:
                fail("Unable to load market research data.", exc)
                st.stop()
            m1, m2, m3 = st.columns(3)
            m1.metric("Reference close", "₹" + metric_value(snapshot.get("Close")))
            m2.metric("RSI (14)", metric_value(snapshot.get("RSI14")))
            m3.metric("ADX (14)", metric_value(snapshot.get("ADX14")))
            regime_col, strategy_col, date_col = st.columns(3)
            regime_col.metric("Detected regime", snapshot.get('regime', 'unknown'))
            strategy_col.metric("Candidate strategy", snapshot.get('approved_candidate', 'NONE'))
            date_col.metric("Signal date", snapshot.get('signal_date', 'unknown'))
            bars = pd.DataFrame(history["bars"])
            if not bars.empty:
                bars["date"] = pd.to_datetime(bars["date"])
                tabs = st.tabs(["Price & averages", "Daily bar details", "Indicator explanation"])
                with tabs[0]:
                    close_data = bars.set_index("date")[["close", "ema20", "ema50"]].rename(
                        columns={"close": "Close", "ema20": "EMA 20", "ema50": "EMA 50"}
                    )
                    st.line_chart(close_data, height=350, use_container_width=True)
                    st.caption("All three lines are derived from daily historical/synthetic bars. This chart is not a live price feed.")
                with tabs[1]:
                    table = bars[["date", "open", "high", "low", "close", "volume", "rsi14", "regime"]].tail(30).iloc[::-1]
                    render_table(table, "Latest 30 daily bars (newest first).", height=330)
                with tabs[2]:
                    st.markdown("**EMA20 / EMA50:** moving averages used to identify directional trends. **RSI14:** momentum indicator that can support mean-reversion signals. **ATR14:** typical price range used in stop-loss calculations. **ADX14:** trend strength indicator. An indicator alone is not a trade instruction.")
        with st.expander("How the AegisTrade workflow connects these parts", expanded=True):
            st.markdown("**Daily market data** → **Automatic stock ranking** → **Completed C2 research + critic/code checks** → **Code-sized order** → **Human approval** → **Final freshness/risk checks** → **Simulated broker + audit**")
            st.info("Next: run E2E C2 Simulation, inspect the stock-selection audit, then send selected candidates through C2. Multi Agent Comparison runs to completion without pausing. Human intervention is available only in a C2 portfolio run in E2E C2 Simulation with HUMAN_EVIDENCE_OVERRIDE enabled.")

    elif page == "E2E C2 Simulation":
        heading("Complete E2E C2-only Historical Simulation", "Run the end-to-end multi-agent portfolio simulation with dated evidence, deterministic financial controls and optional human evidence overrides.")
        is_c2=True
        is_ai=True
        flow_label='C2'
        view_flow=flow_label if is_ai else 'TECHNICAL'
        new_session_key='portfolio_new_session_'+view_flow
        from datetime import date, timedelta
        first = date.fromisoformat(universe.get("provenance",{}).get("requested_start") or universe["first_date"])
        last = date.fromisoformat(universe["last_date"])
        selected_book=None
        human_override_mode=False
        lesson_choices={'No reviewed lesson memory':None}
        if is_c2 and health.get('portfolio_memory_supported'):
            try:
                books=get('/portfolio-lessons').get('versions',[])
                lesson_choices.update({f"{b['created_at'][:19]} | {b['lesson_count']} lessons | trained through {b['trained_through']} | {b['id'][:8]}":b for b in books})
            except Exception as exc:fail('Could not load portfolio lesson versions.',exc)
        # Fixed capstone policy: these constants remain in the submitted payload and
        # saved ledger, but are deliberately not tunable in the demonstration UI.
        risk_pct=1.0; automatic_selection=True; sim_mode='ROUTER'; slippage_bps=10.0
        stop_enabled=True; stop_method='ATR distance'; initial_atr=2.0; initial_percent=5.0
        take_profit=8.0; trailing_enabled=True; trailing_multiple=2.0
        smc_reentry_enabled=True; smc_reentry_window=10
        breakout_risk=.5; breakout_method='ATR distance'; breakout_atr=2.5
        breakout_percent=5.; breakout_trail=2.5; breakout_activation=1.; breakout_reentry=True
        screen_count=3; review_every=5; development_memory=False
        if st.session_state.get('c2_session_view_next'):
            st.session_state['c2_session_view']=st.session_state.pop('c2_session_view_next')
        session_view=st.radio('C2 session',('Open saved C2 run','Start new C2 session'),horizontal=True,key='c2_session_view')
        if session_view=='Open saved C2 run':st.session_state.pop(new_session_key,None)
        run_sim=False;c2_consent=False;approve_rules=False;auto_ragas=False
        capital=200000.;start_date=first;end_date=last;max_calls=48
        if session_view=='Start new C2 session':
          st.session_state[new_session_key]=True
          with st.container(border=True):
            st.markdown("#### Start New C2 Session")
            with st.form("capital_simulation_form"):
                c1,c2=st.columns(2)
                with c1:capital=st.number_input("Initial capital (₹)",min_value=1000.0,max_value=100000000.0,value=200000.0,step=10000.0)
                with c2:
                    start_date=st.date_input("Simulation start",value=first,min_value=first,max_value=last)
                    end_date=st.date_input("Simulation end",value=last,min_value=first,max_value=last)
                max_calls=st.number_input('Total inference allowance (requests or CLI invocations)',min_value=8,max_value=2400,value=48,step=8)
                if health.get('portfolio_memory_supported'):
                    selected_book=lesson_choices[st.selectbox('Frozen portfolio lesson version',list(lesson_choices))]
                    st.caption('Leave this off for the standard demo. Select a frozen version only for the documented memory-on evaluation.')
                human_override_mode=st.checkbox('Enable HUMAN_EVIDENCE_OVERRIDE study',value=False,
                    help='Pauses only evidence-insufficient technical BUY/SELL blocks. Stops, targets and hard safety blocks cannot be overridden.')
                if selected_book:
                    development_memory=st.checkbox('This is a development replay whose dates may overlap lesson training',value=False)
                    st.caption('Pinned lesson version: '+selected_book['sha256']+' · trained through '+selected_book['trained_through'])
                c2_consent=st.checkbox('I authorize external inference for this historical portfolio, up to the displayed allowance',value=False)
                auto_ragas=st.checkbox('Score new RAGAS traces as the simulation runs (up to 5 examples); I authorize separate judge calls',value=False,
                    help='New eligible traces are scored in a background worker as each C2 research case is saved. This does not pause the simulation. Earlier saved research is excluded. Judge calls are separate from the simulation allowance.')
                approve_rules=st.checkbox("I approve these stock-selection, risk and cost assumptions for automatic historical replay",value=False)
                run_sim=st.form_submit_button("Run C2 backtest",type="primary",use_container_width=True)
            st.caption('Risk, stop, exit and re-entry defaults are fixed and recorded with every run. View them in Policy Knowledge → Experiment Settings.')
        try:current=restore_flow(st.session_state,view_flow,get,auto_restore_saved=not st.session_state.get(new_session_key,False))
        except Exception as exc:
            current=st.session_state.get('portfolio_results',{}).get(view_flow)
            fail('Could not restore the selected flow. Use its saved-run controls below.',exc)
        result=st.session_state.get("portfolio_results",{}).get(view_flow) if session_view=='Open saved C2 run' else None
        if is_ai and session_view=='Open saved C2 run':
            prefix='/simulation/'+flow_label.lower()
            def load_ai_job(value):
                loaded=get(prefix+'/status/'+value)
                if flow_of(loaded)!=flow_label:raise ValueError('This run belongs to a different flow. Select that flow to open it.')
                return remember_result(st.session_state,loaded)
            st.caption('Technical shortlist → dated RAG/web evidence → market specialist → strategy specialist → independent critic → code checks → later-open fill')
            with st.container(border=True):
                st.subheader('Current '+flow_label+' Live Run Progress')
                if current:render_c2_progress(current,get)
                else:
                    st.progress(0,text='No '+flow_label+' run selected')
                    st.info('Start one below or open a saved '+flow_label+' run. No inference is started automatically.')
                with st.expander(flow_label+' saved runs, refresh, pause and resume',expanded=current is None):
                    job_key='portfolio_job_'+flow_label;next_key=job_key+'_next'
                    if st.session_state.get(next_key):st.session_state[job_key]=st.session_state.pop(next_key)
                    st.session_state.setdefault(job_key,current['run_id'] if current else '')
                    job_id=st.text_input(flow_label+' portfolio run ID',key=job_key)
                    try:
                        jobs=[x for x in get(prefix+'/recent').get('runs',[]) if x.get('settings',{}).get('research_flow','C2')==flow_label]
                        if jobs:
                            labels={x['created_utc'][:19]+' | '+x['status']+' | '+x['run_id']:x['run_id'] for x in jobs}
                            choice=st.selectbox('Saved '+flow_label+' portfolio',list(labels),key='saved_job_'+flow_label)
                            if st.button('Open saved '+flow_label+' portfolio'):
                                load_ai_job(labels[choice]);st.session_state[next_key]=labels[choice];st.rerun()
                    except Exception as exc:fail('Could not list saved '+flow_label+' runs.',exc)
                    if st.button('Refresh AI progress',disabled=not bool(job_id)):
                        try:load_ai_job(job_id);st.rerun()
                        except Exception as exc:fail('Unable to load '+flow_label+' progress.',exc)
                    more=st.number_input('Additional inference units on resume',min_value=0,max_value=2400,value=48,step=8,key='resume_units_'+flow_label)
                    resume_consent=st.checkbox('I authorize resuming this historical job with the additional allowance',value=False,key='resume_consent_'+flow_label)
                    resume_auto_ragas=st.checkbox('Score newly generated RAGAS traces while this run resumes (up to 5 examples); I authorize separate judge calls',
                        value=bool((current or {}).get('ragas_auto_enabled',False)),key='resume_auto_ragas_'+flow_label,
                        help='Eligible new C2 traces are scored in the background as generated, without pausing the run. Existing saved market requests stay untouched and excluded.')
                    c_resume,c_pause=st.columns(2)
                    if c_resume.button('Resume '+flow_label+' portfolio',disabled=not bool(job_id and reviewer_token and resume_consent)):
                        try:
                            load_ai_job(job_id)
                            remember_result(st.session_state,post(prefix+'/resume/'+job_id,{'additional_model_calls':int(more),'consent_to_paid_calls':True,'auto_ragas':bool(resume_auto_ragas)},reviewer_token));st.rerun()
                        except Exception as exc:fail('Resume rejected; inspect run status, configuration and consent.',exc)
                    if c_pause.button('Pause '+flow_label+' portfolio',disabled=not bool(job_id and reviewer_token)):
                        try:load_ai_job(job_id);post(prefix+'/pause/'+job_id,{},reviewer_token);st.info('Pause requested at the next safe boundary.')
                        except Exception as exc:fail('Pause request failed.',exc)
                if result and 'model_usage' in result and result.get('research_flow','C2')=='C2':
                    st.markdown('#### Results — C2 historical portfolio')
                    pending_override=result.get('pending_human_override')
                    if pending_override:render_override_review(result,pending_override,reviewer_token,'c2_live_override')
        st.caption('This page is the end-to-end C2 portfolio demonstration. The controlled C0/C1/C2 architecture comparison belongs only in Multi Agent Comparison. No live order is placed.')
        if is_ai:
            inf=health.get('inference',{})
            st.caption('Long C2 periods consume provider allowance. Start with a short window; paused runs can be resumed from the progress panel.')
        if run_sim:
            if not approve_rules:st.error("Approve the displayed replay assumptions before running the historical simulation.")
            elif smc_reentry_enabled and not health.get('smc_reentry_supported',False):st.error('Restart API/dashboard to load SMC recovery support before starting this run.')
            elif not health.get('breakout_reentry_supported',False):st.error('Restart the API and dashboard to load breakout risk and re-entry support before starting a new run.')
            elif not health.get('configurable_stop_loss_supported',False):st.error('The backend has not loaded configurable initial stops yet. Finish or pause active work, then restart the API and dashboard together before starting a new run.')
            elif not health.get('fresh_adverse_profit_policy_supported',False):st.error('Restart the API and dashboard together to load fresh entry review, adverse-event research and take-profit rules before starting this new run.')
            elif trailing_enabled and not health.get('trailing_stop_supported',False):st.error('The running backend does not yet support trailing stops. Restart the API and dashboard together before starting this run.')
            elif is_ai and (not reviewer_token or not c2_consent):st.error('Configured reviewer authorization and explicit inference consent are required.')
            elif start_date>end_date:
                st.error("The simulation start date must be before the end date.")
            else:
                payload={"initial_capital":float(capital),"start_date":start_date.isoformat(),"end_date":end_date.isoformat(),
                         "stop_loss_enabled":bool(stop_enabled),"smc_reentry_enabled":bool(stop_enabled and smc_reentry_enabled),"smc_reentry_window_sessions":int(smc_reentry_window),"breakout_risk_percent":float(breakout_risk),"breakout_stop_loss_mode":"ATR" if breakout_method=='ATR distance' else "PERCENT","breakout_stop_loss_percent":float(breakout_percent),"breakout_initial_stop_atr_multiple":float(breakout_atr),"breakout_trailing_atr_multiple":float(breakout_trail),"breakout_trailing_activation_r":float(breakout_activation),"breakout_reentry_enabled":bool(stop_enabled and breakout_reentry),"risk_percent":float(risk_pct),"mode":sim_mode,"automatic_stock_selection":bool(automatic_selection),"slippage_bps":float(slippage_bps),
                         "stop_loss_mode":"ATR" if stop_method=="ATR distance" else "PERCENT","initial_stop_atr_multiple":float(initial_atr),"stop_loss_percent":float(initial_percent),"take_profit_percent":float(take_profit),"review_after_gap":True,"trailing_stop_enabled":bool(stop_enabled and trailing_enabled),"trailing_atr_multiple":float(trailing_multiple)}
                try:
                    if is_ai:
                        payload.update(consent_to_paid_calls=True,approve_historical_rules=True,max_model_calls=int(max_calls),holding_review_sessions=int(review_every),portfolio_playbook_id=selected_book['id'] if selected_book else None,memory_allow_development_replay=bool(development_memory),human_override_mode=bool(human_override_mode),auto_ragas=bool(auto_ragas))
                        if is_ai:payload['screening_candidates_per_session']=int(screen_count)
                        with st.spinner('Creating checkpointed '+flow_label+' portfolio job...'):
                            st.session_state['simulation_result']=post('/simulation/'+flow_label.lower()+'/run',payload,reviewer_token,timeout=120)
                        remember_result(st.session_state,st.session_state['simulation_result'])
                        st.session_state.pop(new_session_key,None)
                        st.session_state['portfolio_job_'+flow_label+'_next']=st.session_state['simulation_result']['run_id']
                        st.session_state['c2_session_view_next']='Open saved C2 run'
                        st.rerun()
                    else:
                        with st.spinner("Replaying the selected daily OHLCV period..."):
                            st.session_state["simulation_result"]=post("/simulation/run",payload,timeout=240)
                        remember_result(st.session_state,st.session_state["simulation_result"])
                        st.success("C0 Technical baseline completed and saved.")
                except Exception as exc:
                    fail("Portfolio simulation failed. Try a longer date interval (at least 45 sessions).",exc)
        if result:
            st.divider()
            settings=result.get('settings',{});period=result.get('period',{})
            with st.container(border=True):
                st.markdown('#### Saved C2 run')
                saved_summary=pd.DataFrame([{
                    'Initial capital':f"₹{float(settings.get('initial_capital') or 0):,.0f}",
                    'Requested start':str(settings.get('start_date','—')),
                    'Requested end':str(settings.get('end_date','—')),
                    'Actual start':str(period.get('start','—')),
                    'Actual end':str(period.get('end','—')),
                    'Status':str(result.get('status','UNKNOWN')).replace('_',' ').title(),
                }])
                st.dataframe(saved_summary,width='stretch',hide_index=True,height=72)
                st.caption('Run ID: '+str(result.get('run_id'))+' · '+str(result.get('sessions',0))+' market sessions · display only; saved-run settings cannot be edited here.')
            if result.get('data_provenance',{}).get('universe_id'):
                st.caption('Result universe: '+str(result['data_provenance'].get('universe_name') or result['data_provenance']['universe_id']))
            c2_result='model_usage' in result
            result_flow=result.get('research_flow','C2')
            if c2_result and result_flow=='C2' and (str(result.get('status','')).startswith('COMPLETED') or result.get('ragas_auto_enabled')):
                render_ragas_evaluation('c2_portfolio',str(result['run_id']),reviewer_token)
            if not (c2_result and result_flow=='C2'):
                st.markdown('#### Results — '+result_flow+' historical portfolio' if c2_result else '#### Results — C0 Technical baseline')
            if c2_result and result_flow=='C1':st.caption('Evidence-first single-agent research, followed by code SMC checks. No independent LLM critic. NO_SMC_SIGNAL means evidence passed but price structure did not qualify.')
            if c2_result:
                pending_override=result.get('pending_human_override')
                if pending_override and result_flow!='C2':
                    render_override_review(result,pending_override,reviewer_token,'legacy_flow_override')
                if result.get('portfolio_memory'):
                    st.caption('Frozen lesson memory was pinned to this run. Inspect its immutable version in Learning & Lessons.')
                if result_flow=='C1':
                    st.write('**C1 evidence-first signal checks**')
                    render_table(result.get('signal_checks',[]),'Only cases that passed dated evidence are checked for SMC. An evidence block is not a negative price signal.',height=240)
                if result.get('research_configuration_changed'):
                    st.info('This saved job uses an earlier research prompt version or simulation/exit-policy version. Its original results and usage are preserved. Start a new run to use the current rules; the earlier job cannot resume under changed rules.')
                if result['status']=='PAUSED_PROVIDER':
                    failure=next((d for d in reversed(result.get('decisions',[])) if d.get('action')=='PROVIDER_FAILURE'),{})
                    st.warning('; '.join(failure.get('errors',[])) or 'Inference paused. Inspect the saved error code before consenting to retry.')
                    st.caption('The job is paused; no automatic retry or allowance increase. Timeout/response-format failures have different remedies from login or quota errors.')
                if result['status']=='PAUSED_BUDGET':st.info('The total call allowance is exhausted for another bounded case. Add allowance and consent to resume.')
                if not result.get('comparison_valid_for_full_period'):st.warning('Partial run: full-period reference metrics are withheld. Resume or refresh to complete the requested window.')
                st.caption('Provider cost is reported separately in USD; trading returns include trading fees/slippage and exclude model charges.')
                if result.get('open_holdings'):
                    st.markdown('##### Current open holdings')
                    render_table(result['open_holdings'],'Marked to the last available close; no terminal liquidation.',height=min(260,70+35*len(result['open_holdings'])))
                if result.get('pending_orders'):
                    st.markdown('##### Pending simulated orders')
                    render_table(result['pending_orders'],height=min(220,70+35*len(result['pending_orders'])))
                with st.expander('AI evidence / entry / holding-review decisions and traces'):
                    decisions=result.get('decisions',[])
                    st.caption('HOLD keeps the existing shares after a scheduled review; it creates no new trade. Code stops and strategy exits remain active.')
                    if any('CONTEXT_BUDGET_EXCEEDED' in ' '.join(d.get('errors',[])) for d in decisions):
                        st.info('A context-budget failure concerns research input size, separately from your inference-call allowance. Refreshing or adding calls does not fix it. Inspect the research trace; after updating an affected backend, start a new run to re-evaluate previously blocked candidates.')
                    render_table([{**{k:d.get(k) for k in ['date','symbol','purpose','action','llm_calls','failure_category','research_order','smc_signal','smc_stage']},
                                   'evidence_policy':(d.get('company_assessment') or {}).get('adverse_risk',''),
                                   'web_search':(d.get('dated_web_search') or {}).get('status',''),'reason':'; '.join(d.get('errors',[])) or d.get('explanation','')} for d in decisions],height=300)
                    records=[d for d in decisions if d.get('id')]
                    if result.get('news_checks'):
                        with st.expander('Dated issuer-disclosure checks between holding reviews'):
                            render_table([{'date':x.get('date'),'symbol':x.get('symbol'),'status':x.get('status'),
                                'candidates':len(x.get('candidates',[])),'error':x.get('error','')} for x in result['news_checks']])
                    if records:
                        choices={d['date']+' '+d['symbol']+' '+d.get('purpose','')+' '+d['id']:d['id'] for d in records}
                        decision_choice=st.selectbox('AI portfolio research record',list(choices))
                        selected_record=next(d for d in records if d['id']==choices[decision_choice])
                        if selected_record.get('smc_context'):
                            st.write('**Code-confirmed SMC setup after company screening**')
                            render_table(_flat_rows(selected_record['smc_context']),height=180)
                        company=selected_record.get('company_assessment') or {}
                        if company.get('breakout_support'):
                            st.write('**Breakout explanation:** '+company['breakout_support'])
                            if company.get('breakout_evidence'):
                                render_table(_flat_rows(company['breakout_evidence']),height=180)
                                st.caption('Load the full research trace to inspect the critic\'s separate source corroboration.')
                            else:st.caption('This recorded explanation has no structured source quote. Inspect its saved policy version; current breakout entries require quoted corroboration.')
                        if selected_record.get('portfolio_memory'):
                            st.write('**Applied reviewed memory**');render_table(_flat_rows(selected_record['portfolio_memory']),height=160)
                        if selected_record.get('dated_web_search'):
                            st.write('Dated web-search evidence')
                            render_table(_flat_rows(selected_record['dated_web_search']),height=180)
                        if selected_record.get('explanation'):
                            st.markdown('**Decision explanation**')
                            st.write(selected_record['explanation'])
                        if selected_record.get('errors'):
                            st.warning('; '.join(selected_record['errors']))
                        if selected_record.get('failure_category')=='SCHEMA':
                            st.caption('The model response did not fit a required field/schema. This is separate from account access or missing filings. Current prompts provide exact limits and field-specific correction feedback.')
                        if selected_record.get('failure',{}).get('source')=='saved_response_revalidation':
                            st.caption('Diagnosis reconstructed from the saved model response. The original result, calls and trading decisions are preserved.')
                        if selected_record.get('failure',{}).get('elapsed_seconds') is not None:
                            st.caption('Failed invocation elapsed time: '+str(selected_record['failure']['elapsed_seconds'])+' seconds.')
                        if selected_record.get('failure',{}).get('unproductive_revision_after_rejection'):
                            st.info('This older trace attempted another strategy call after the critic had rejected the case. The current workflow ends at critic rejection and saves that extra call.')
                        try:
                            trace=get('/simulation/c2/research/'+result['run_id']+'/'+choices[decision_choice])
                            st.download_button('Download complete research trace',json.dumps(trace,indent=2),
                                file_name='aegistrade_research_'+choices[decision_choice]+'.json',mime='application/json')
                        except Exception as exc:fail('Unable to prepare the research-trace download.',exc)
                if result.get('human_override_ledger'):
                    with st.expander('HUMAN_EVIDENCE_OVERRIDE lifecycle ledger',expanded=False):
                        render_table(result['human_override_ledger'],'Entry, human decisions, automatic risk exits and later SELL overrides share an immutable override/position ID.',height=300)
                        render_table(result.get('human_override_outcomes',[]),'Only closed positions become eligible for human lesson review. Open positions remain inconclusive.',height=220)
            st.caption(f"Run ID: {result['run_id']} | Sessions: {result['sessions']} | Actual selected period: {result['period']['start']} to {result['period']['end']}")
            metrics=pd.DataFrame(result.get("metrics",[]))
            comparison=[]
            names={'C2':'C2 multi-agent portfolio','ROUTER':'C0 Technical baseline — ROUTER'}
            def shown(value,kind='number'):
                if pd.isna(value):return '—'
                if kind=='money':return f'₹{float(value):,.2f}'
                if kind=='percent':return f'{float(value):.2f}%'
                if kind=='integer':return str(int(value))
                return f'{float(value):.3f}'
            for mode in ('C2','ROUTER'):
                match=metrics[metrics['mode']==mode] if not metrics.empty and 'mode' in metrics.columns else pd.DataFrame()
                if match.empty:continue
                item=match.iloc[0]
                comparison.append({'Portfolio':names[mode],'Initial capital':shown(item.get('initial_capital'),'money'),'Ending equity':shown(item.get('ending_equity'),'money'),
                    'Total return':shown(item.get('total_return_pct'),'percent'),'Realized P&L':shown(item.get('realized_pnl'),'money'),'Unrealized P&L':shown(item.get('unrealized_pnl'),'money'),
                    'Open positions':shown(item.get('open_positions'),'integer'),'Completed trades':shown(item.get('completed_trades'),'integer'),'Win rate':shown(item.get('win_rate_pct'),'percent'),
                    'Max drawdown':shown(item.get('max_drawdown_pct'),'percent'),'Sharpe':shown(item.get('sharpe'))})
            if comparison:
                table=pd.DataFrame(comparison)
                st.dataframe(table,use_container_width=True,hide_index=True,height=35*(len(table)+1)+4)
                st.caption('C2 uses dated multi-agent research; C0 Technical baseline — ROUTER uses deterministic strategies and zero LLM calls.')
            if c2_result and not metrics.empty:
                st.caption('Human-override P&L is the contribution of positions opened after HUMAN_EVIDENCE_OVERRIDE approval. It is already included in C2 P&L and must not be added again.')
                render_pnl_contribution(metrics)
            if not metrics.empty:
                mode_list=list(metrics["mode"])
                selected=st.selectbox("Inspect portfolio / trading ledger for",mode_list,key="simulation_curve_pick")
                row=metrics[metrics["mode"]==selected].iloc[0]
                v1,v2,v3,v4=st.columns(4)
                v1.metric("Initial capital",f"₹{float(row['initial_capital']):,.0f}")
                v2.metric("Ending portfolio",f"₹{float(row['ending_equity']):,.0f}")
                v3.metric("Total return",metric_value(row.get("total_return_pct"),"%"))
                v4.metric("Max drawdown",metric_value(row.get("max_drawdown_pct"),"%"))
                if result.get('benchmark',{}).get('metrics'):
                    st.caption("Passive benchmark: equal-weight buy at the first session open, same costs, no active stops/exposure cap.")
                    render_table([{'mode':result['benchmark']['name'],**result['benchmark']['metrics']}],height=100)
                st.markdown("##### Portfolio equity curve")
                curves=[]
                for m,rows in result["curves"].items():
                    for item in rows:curves.append({"date":item["date"],"strategy":m,"equity":item["equity"]})
                eq=pd.DataFrame(curves)
                if not eq.empty:
                    chart=eq.pivot(index="date",columns="strategy",values="equity")
                    chart.index=pd.to_datetime(chart.index)
                    st.line_chart(chart,height=365,use_container_width=True)
                with st.expander("Cash balance and open positions over time"):
                    port=pd.DataFrame(result["curves"][selected])
                    if not port.empty:
                        port["date"]=pd.to_datetime(port["date"])
                        st.line_chart(port.set_index("date")[["cash","equity"]],height=250)
                        render_table(port.tail(40).iloc[::-1],height=250)
                selection=result.get('stock_selection',{})
                if selection.get('enabled'):
                    with st.expander('Automatic stock-selection audit'):
                        st.caption('Pre-signal rows have no estimated share quantity. In C1, these candidates undergo company research before SMC checks; sizing follows only after evidence and signal pass. A shortlist is not an executed order.')
                        audit=selection.get('audits',{}).get(selected,[])
                        if audit:
                            dates=sorted({x['date'] for x in audit})
                            candidate_dates=sorted({x['date'] for x in audit if x['selected']})
                            default_date=candidate_dates[-1] if candidate_dates else dates[-1]
                            pick_date=st.selectbox('Inspect selection date',dates,index=dates.index(default_date))
                            selection_table([r for r in audit if r['date']==pick_date],height=280)
                            if selected!='ROUTER':st.caption('Choose the ROUTER audit to hand code-permitted candidates to C2; fixed strategies are comparison baselines.')
                            selected_here=[r for r in audit if r['date']==pick_date and r['selected']]
                            if st.button('Research automatically selected stocks with C2',disabled=selected!='ROUTER' or not bool(selected_here)):
                                st.session_state['selection_research_settings']={'start':result['period']['start'],'end':pick_date,'capital':result['settings']['initial_capital'],'run_id':result['run_id']}
                                st.session_state['open_research_workspace']=True
                                st.rerun()
                st.markdown("##### Simulated order ledger")
                ledger=result.get("ledgers",{}).get(selected,[])
                render_table(ledger,"BUY, SELL_SIGNAL, SELL_STOP are synthetic/historical fills; protective stops may gap through their levels.",height=320)
                if ledger: st.download_button("Download trade ledger CSV",pd.DataFrame(ledger).to_csv(index=False),file_name=f"aegistrade_{selected}_trades.csv",mime="text/csv")
                st.download_button("Download complete simulation JSON",json.dumps(result,indent=2),file_name=f"aegistrade_simulation_{result['run_id'][:8]}.json",mime="application/json")
        with st.expander("How should I interpret the backtest?",expanded=True):
            st.markdown("**Ending portfolio:** cash plus marked-to-market shares. **Total return:** percent change from starting capital. **Maximum drawdown:** worst peak-to-trough portfolio fall. **Sharpe:** ratio based on historical daily returns. **Fees/slippage:** reduce simulated outcomes. **Limitations:** no real fills, no live broker, no forecast of future profits. Use out-of-sample real data before making academic performance claims.")

    elif page == "Multi Agent Comparison":
        heading("Single-agent versus multi-agent experiments", "C0 is a secondary deterministic reference. C1 is one agent with the complete shared tool set. C2 is a supervisor coordinating market, strategy and critic specialists through typed hand-offs. No live trades are placed.")
        if not health.get("llm_experiments_enabled"):
            st.caption("To activate C1/C2: choose a provider above that shows ready (Claude: run claude auth login in Terminal; ChatGPT: run codex login; OpenRouter: set OPENROUTER_API_KEY in .env), set AEGIS_ENABLE_LLM_EXPERIMENTS=true in .env, then restart the API. Never paste account credentials into this page.")
        from datetime import date, timedelta
        if False:  # Legacy single-stock widgets are hidden; the live comparison is in E2E C2 Simulation.
            st.markdown('### Single-stock C0 / C2 portfolio comparison')
            st.caption('Runs one stock over one historical window. C0 is the deterministic four-strategy ROUTER; C2 adds dated research, the market/strategy/critic team and SMC. Both share capital, costs, target and stop settings.')
            comparison=st.session_state.get('portfolio_comparison_result')
            top1,top2=st.columns(2)
            if top1.button('Start a new comparison session'):
                st.session_state.pop('portfolio_comparison_result',None);st.session_state.pop('portfolio_comparison_id',None);st.rerun()
            if top2.button('Refresh comparison progress',disabled=not bool(comparison)):
                try:
                    run_id=comparison['run_id'];st.session_state['portfolio_comparison_result']=get('/research/portfolio-comparison/status/'+run_id,timeout=90);st.rerun()
                except Exception as exc:fail('Could not refresh the C0/C2 comparison.',exc)
            comp_first=date.fromisoformat(universe.get('provenance',{}).get('requested_start') or universe['first_date'])
            comp_last=date.fromisoformat(universe['last_date'])
            with st.form('single_stock_comparison_form'):
                a,b,c=st.columns(3)
                with a:
                    comparison_symbol=st.selectbox('Stock to compare',universe['symbols'],key='comparison_symbol')
                    comparison_capital=st.number_input('Comparison capital (₹)',min_value=1000.,max_value=100000000.,value=200000.,step=10000.)
                with b:
                    comparison_start=st.date_input('Comparison start',value=comp_first,min_value=comp_first,max_value=comp_last)
                    comparison_end=st.date_input('Comparison end',value=comp_last,min_value=comp_first,max_value=comp_last)
                with c:
                    comparison_risk=st.number_input('Maximum risk per trade (%)',min_value=.25,max_value=3.,value=1.,step=.25)
                    comparison_calls=st.number_input('Inference allowance per AI flow',min_value=8,max_value=2400,value=240,step=8)
                comparison_stop=st.checkbox('Enable comparison stop loss',value=True)
                comparison_stop_pct=st.number_input('Comparison stop loss (%)',min_value=.1,max_value=50.,value=5.,step=.5,disabled=not comparison_stop)
                comparison_profit=st.number_input('Comparison take-profit target (% net)',min_value=.1,max_value=100.,value=8.,step=1.)
                comparison_slippage=st.number_input('Comparison slippage (basis points per transaction)',min_value=0.,max_value=100.,value=10.,step=5.)
                comparison_review=st.number_input('AI holding review interval (sessions)',min_value=1,max_value=60,value=5,step=1)
                comparison_approve=st.checkbox('I approve automatic historical fills under these shared rules')
                comparison_consent=st.checkbox('I authorize C2 inference up to the displayed allowance')
                run_comparison=st.form_submit_button('Run single-stock C0 / C2 comparison',type='primary',use_container_width=True)
            if run_comparison:
                if comparison_start>comparison_end:st.error('Comparison start must be on or before its end.')
                elif not comparison_approve:st.error('Approve the shared historical rules before starting.')
                elif not comparison_consent or not reviewer_token:st.error('Configured reviewer authorization and explicit C2 inference consent are required.')
                elif not health.get('llm_experiments_enabled'):st.error('The selected inference backend is not enabled and ready.')
                else:
                    payload={'symbol':comparison_symbol,'start_date':comparison_start.isoformat(),'end_date':comparison_end.isoformat(),
                        'initial_capital':float(comparison_capital),'risk_percent':float(comparison_risk),'stop_loss_enabled':bool(comparison_stop),
                        'stop_loss_percent':float(comparison_stop_pct),'take_profit_percent':float(comparison_profit),'slippage_bps':float(comparison_slippage),
                        'holding_review_sessions':int(comparison_review),'max_model_calls_per_flow':int(comparison_calls),
                        'consent_to_paid_calls':True,'approve_historical_rules':True}
                    try:
                        with st.spinner('Creating C0 and checkpointed C2 runs...'):
                            comparison=post('/research/portfolio-comparison/run',payload,reviewer_token,timeout=240)
                        st.session_state['portfolio_comparison_result']=comparison;st.session_state['portfolio_comparison_id']=comparison['run_id'];st.rerun()
                    except Exception as exc:fail('Could not start the single-stock comparison.',exc)
            with st.expander('Open a saved single-stock comparison'):
                try:
                    saved_comparisons=get('/research/portfolio-comparison/recent').get('runs',[])
                    if saved_comparisons:
                        labels={f"{x['created_utc'][:19]} | {x['settings']['symbol']} | {x['settings']['start_date']}–{x['settings']['end_date']} | {x['run_id'][:8]}":x['run_id'] for x in saved_comparisons}
                        selected_comparison=st.selectbox('Saved C0/C2 comparison',list(labels),key='saved_portfolio_comparison')
                        if st.button('Open saved comparison'):
                            st.session_state['portfolio_comparison_result']=get('/research/portfolio-comparison/status/'+labels[selected_comparison],timeout=90);st.rerun()
                    else:st.caption('No saved single-stock comparisons yet.')
                except Exception as exc:fail('Could not list saved comparisons.',exc)
            comparison=st.session_state.get('portfolio_comparison_result')
            if comparison:
                st.write('**Comparison status:** '+comparison['status']+' | Run '+comparison['run_id'][:12])
                progress_rows=[]
                for name,flow in comparison['flows'].items():
                    metric=flow.get('metrics',{});progress=flow.get('progress',{})
                    progress_rows.append({'Flow':name,'Status':flow['status'],'Sessions':f"{progress.get('completed_sessions','all')}/{progress.get('total_sessions','all')}",
                        'Ending equity':metric.get('ending_equity'),'Total return %':metric.get('total_return_pct'),'Max drawdown %':metric.get('max_drawdown_pct'),
                        'Completed trades':metric.get('completed_trades'),'Inference units':flow.get('model_usage',{}).get('attempted_calls',0)})
                render_table(progress_rows,'Partial C2 figures cover processed sessions only. Compare final returns after C2 completes.',height=210)
                curve_rows=[];ledger_rows=[]
                for name,flow in comparison['flows'].items():
                    curve_rows.extend({'Date':r['date'],'Flow':name,'Equity':r['equity']} for r in flow.get('curve',[]))
                    ledger_rows.extend({'Flow':name,**r} for r in flow.get('ledger',[]))
                if curve_rows:
                    chart=pd.DataFrame(curve_rows);chart['Date']=pd.to_datetime(chart['Date'])
                    st.line_chart(chart.pivot_table(index='Date',columns='Flow',values='Equity',aggfunc='last'),use_container_width=True)
                with st.expander('Combined C0 / C2 trade ledger',expanded=True):
                    render_table(ledger_rows,'Open holdings are marked to the latest processed close; there is no forced terminal sale.',height=340)
                    if ledger_rows:st.download_button('Download comparison ledger CSV',pd.DataFrame(ledger_rows).to_csv(index=False),file_name='aegistrade_c0_c2_'+comparison['run_id'][:8]+'.csv',mime='text/csv')
                st.download_button('Download complete comparison JSON',json.dumps(comparison,indent=2),file_name='aegistrade_c0_c2_'+comparison['run_id'][:8]+'.json',mime='application/json')
                st.caption(comparison['comparison_design']['interpretation']+' Use the case experiment below for the fair same-case, same-budget multi-agent evaluation.')
        selection_settings=st.session_state.get('selection_research_settings',{})
        st.caption("The experiment automatically ranks eligible stocks and retrieves dated evidence. It runs to completion without approval pauses; use the C2 portfolio for HUMAN_EVIDENCE_OVERRIDE. Detailed traces remain in the saved result.")
        screening_capital=float(selection_settings.get('capital',200000.))
        with st.form("agent_comparison_form"):
            s1,s2=st.columns(2)
            with s1:
                cfg=st.selectbox("Experiment configuration",["ALL","C1","C2","C0"],
                    format_func=lambda x:{'ALL':'All: C0 reference + C1 single agent + C2 multi-agent','C1':'C1 — single-agent baseline','C2':'C2 — multi-agent team','C0':'C0 — deterministic reference'}[x],
                    help="The primary comparison is C1 versus C2. ALL also includes C0 as a zero-LLM reference.")
                count=st.number_input("Research cases to test",min_value=1,max_value=3,value=1,step=1,
                                       help="UI budget cap: at most 3 cases. Use CLI for larger controlled experiments.")
            with s2:
                first=date.fromisoformat(universe.get("provenance",{}).get("requested_start") or universe["first_date"]);last=date.fromisoformat(universe["last_date"])
                latest_outcome_case=max(first,last-timedelta(days=35))
                configured_case=date.fromisoformat(selection_settings.get("end")) if selection_settings.get("end") else latest_outcome_case
                default_case=min(configured_case,latest_outcome_case)
                eval_start=st.date_input("Earliest case date",value=default_case,min_value=first,max_value=last,key="ai_eval_start")
                eval_end=st.date_input("Latest case date",value=default_case,min_value=first,max_value=last,key="ai_eval_end")
                st.caption('Choose a case at least 20 trading sessions before the dataset ends to receive the standardized forward P&L outcome.')
            is_paid=cfg!="C0"
            consent=st.checkbox("I authorize this run to use the selected inference backend, subject to the displayed allowance",value=False,disabled=not is_paid)
            auto_ragas=st.checkbox('Score newly generated C2 traces with RAGAS as this experiment runs (up to 5 examples); I authorize separate judge calls',
                value=False,disabled=cfg not in {'C2','ALL'},
                help='Each new eligible C2 case is queued for background scoring while the experiment continues. Older saved market requests are excluded; judge usage is separate from the inference allowance.')
            run_agent=st.form_submit_button("Run AI experiment",type="primary",use_container_width=True)
        budget_calls=int(count)*{"C0":0,"C1":8,"C2":8,"ALL":16}[cfg]
        st.caption(f"Maximum attempted inference units for these settings: {budget_calls}. Reported provider usage/cost may be incomplete.")
        if run_agent:
            if eval_start>eval_end:st.error("Invalid experiment date range")
            elif is_paid and not consent:st.error("Explicit consent is needed before external inference")
            elif is_paid and not reviewer_token:st.error("Configure AEGIS_REVIEWER_TOKEN in .env and restart before requesting external inference")
            elif is_paid and not health.get("llm_experiments_enabled"):st.error("The selected inference provider is not enabled and ready. Choose a ready provider in the dropdown above, or fix its login or key.")
            else:
                payload={"configuration":cfg,"cases":int(count),"start_date":eval_start.isoformat(),"end_date":eval_end.isoformat(),
                         "consent_to_paid_calls":bool(consent),"auto_ragas":bool(auto_ragas),"max_output_tokens_per_case":3600,"use_memory":False,"automatic_stock_selection":True,"reference_capital":screening_capital,"selection_run_id":selection_settings.get("run_id")}
                payload['research_purpose']='ENTRY'
                try:
                    with st.spinner("Running research using the selected backend; this can take several minutes..."):
                        st.session_state["agent_experiment_result"]=post("/research/experiments/run",payload,reviewer_token if is_paid else "",timeout=max(540,int(count)*8*int(health.get("inference",{}).get("timeout_seconds",40))*(2 if cfg=="ALL" else 1)+90))
                    st.success("Research comparison completed and saved locally.")
                except Exception as exc: fail("Research experiment could not complete.",exc)
        with st.expander("Load a previously saved agent experiment"):
            try:
                history=get("/research/experiments/recent",timeout=20).get("runs",[])
                if history:
                    labels={f"{x['created_utc'][:19]} | {x['settings']['configuration']} | {x['run_id'][:8]}":x['run_id'] for x in history}
                    key=st.selectbox("Saved research run",list(labels),key="saved_agent_run")
                    if st.button("Load saved research results"):
                        st.session_state["agent_experiment_result"]=get("/research/experiments/result/"+labels[key])
                        st.rerun()
                else:st.caption("No saved research experiments yet.")
            except Exception as exc:fail("Unable to list saved research experiments.",exc)
        experiment=st.session_state.get("agent_experiment_result")
        if experiment:
            st.markdown("#### Research experiment results")
            st.caption(f"Run {experiment['run_id']} | Status: {experiment.get('status','COMPLETED')} | Model: {experiment['model']} | Call budget: {experiment['max_possible_paid_calls']}")
            summary=pd.DataFrame(experiment.get("summary",[]))
            outputs=experiment.get("outputs",[])
            if experiment.get('status','COMPLETED')=='COMPLETED' and any(x.get('config')=='C2' and x.get('tool_trace') for x in outputs):
                render_ragas_evaluation('multiagent',str(experiment['run_id']),reviewer_token)
            st.write('**Primary comparison — C1 single agent versus C2 multi-agent team**')
            capability=architecture_capability_rows(summary,outputs)
            render_table([r for r in capability if not r['Architecture'].startswith('C0')],
                'C1 and C2 receive identical cases, model, evidence, available read tools and case-level budget. Safe evidence abstentions are separated from hard failures.',height=190)
            c0_rows=[r for r in capability if r['Architecture'].startswith('C0')]
            if c0_rows:
                with st.expander('C0 deterministic reference',expanded=False):
                    render_table(c0_rows,'C0 uses no LLM and is not the single-agent baseline.',height=120)
            outcome_rows=[]
            for item in outputs:
                outcome=item.get('forward_outcome',{})
                outcome_rows.append({'Case':item.get('case_id'),'Architecture':item.get('config'),
                    'Research decision':'ENTER' if outcome.get('participated') else 'STAY_CASH',
                    'Outcome available':outcome.get('available',False),'Entry date':outcome.get('entry_date'),
                    'Exit date':outcome.get('exit_date'),'Net P&L (₹)':outcome.get('pnl'),
                    'Return on ₹100k (%)':outcome.get('return_pct')})
            if any(r['Outcome available'] for r in outcome_rows):
                st.write('**Secondary forward outcome — fixed 20-session paper measurement**')
                render_table(outcome_rows,'Calculated after research using ₹100,000 independently per case, next-open entry, the 20th-session close, 10 bps slippage and modeled NSE delivery charges. Blocked or failed entries remain cash. This is not a persistent portfolio and is not the architecture-quality score.',height=230)
            with st.expander('Technical audit metrics: agreement, errors, calls and latency',expanded=False):
                render_table(summary,'The primary comparison is C1 versus C2. Forward P&L is a fixed secondary outcome; task success, grounding and safety remain the architecture measures.',height=230)
                if not summary.empty and {'config','model_calls','median_latency_s','p95_latency_s'}.issubset(summary.columns):
                    st.write('**Cost and latency by architecture**')
                    st.bar_chart(summary.set_index('config')[['model_calls','median_latency_s','p95_latency_s']],use_container_width=True)
                    st.caption('These quantities use different units; inspect the table for exact values. Provider cost remains unknown unless every call reports it.')
            render_table([{**{k:v for k,v in item.items() if k in ("case_id","config","market_regime","expected_strategy","selected_strategy","guard_pass","critic_accept","llm_calls","latency_s")},
                'forward_pnl':item.get('forward_outcome',{}).get('pnl'),'forward_return_pct':item.get('forward_outcome',{}).get('return_pct')} for item in outputs],height=250)
            provider_failures=[u for output in outputs for u in output.get('usage',[]) if u.get('error') or (u.get('http_status') or 0)>=400]
            if provider_failures:
                statuses=sorted({str(u.get('error_code') or u.get('http_status') or 'network/timeout') for u in provider_failures})
                st.error('Inference failed: '+', '.join('HTTP '+s if s.isdigit() else s for s in statuses)+'. No eligible research result was produced for the failed case.')
                if any(str(u.get('error_code','')).startswith('CLAUDE_') for u in provider_failures):st.info('Check Claude CLI login status (claude auth status), your Claude plan usage allowance and the selected model. Quota failures pause historical runs; restore access before consenting to resume.')
                elif any(str(u.get('error_code','')).startswith('CODEX_') for u in provider_failures):st.info('Check Codex login status, ChatGPT usage allowance and the selected CLI model. Quota failures pause historical runs; restore access before consenting to resume. No automatic switch to OpenRouter occurs.')
                elif any(u.get('http_status')==402 for u in provider_failures):st.info('OpenRouter rejected payment/account access. Check credits, spending limits and model access in your OpenRouter account before another explicitly authorized run.')
                elif any(u.get('http_status')==401 for u in provider_failures):st.info('Check the private OpenRouter API key and restart the API after correcting it.')
                else:st.info('Inspect provider status, model access or connectivity before another explicitly authorized run. Provider requests are not silently retried.')
            elif any(x.get("model_errors") for x in outputs):
                st.warning("One or more model outputs failed validation or policy checks. Inspect details before claiming model improvement.")
            with st.expander("Full agent hand-offs, citations, usage and errors"):
                st.json(outputs)
            for output in outputs:
                if output.get('company_assessment'):
                    with st.expander('Company research: '+output.get('case_id','')+' / '+output['config']):
                        st.json(output['company_assessment'])
                        st.caption('Evidence pack: '+str(output.get('company_research',{}).get('pack_sha256')))
                        for doc in output.get('company_research',{}).get('documents',[]):
                            st.write(doc['id']+' | '+doc['title'])
                            st.caption('Available: '+doc['available_at'])
                            st.link_button('Source '+doc['id'],doc['source_url'],key='source_'+output['config']+'_'+output.get('case_id','')+'_'+doc['id'])
            failed_dev=[x for x in outputs if x.get('config')=='C2' and x.get('model_errors')]
            if failed_dev and experiment.get('settings',{}).get('dataset_split')=='development':
                with st.expander("Generate a lesson from a development failure"):
                    failure_id=st.selectbox("Failed development case",[x['case_id'] for x in failed_dev])
                    reflect_consent=st.checkbox("Authorize one inference unit for reflection",value=False)
                    if st.button("Draft lesson for human review",disabled=not (reflect_consent and reviewer_token)):
                        try:
                            draft=post('/lessons/reflect',{'run_id':experiment['run_id'],'case_id':failure_id,'consent_to_paid_calls':True},reviewer_token,timeout=660)
                            st.json(draft)
                            st.info('Review and accept/reject this pending lesson in Learning & Lessons before it can be retrieved.')
                        except Exception as exc:fail('Reflection could not create a lesson.',exc)
            review_gate_failures=[x for x in outputs if x.get('human_review_gate_error')]
            if review_gate_failures:
                with st.expander('C2 evidence-gate diagnostics',expanded=False):
                    render_table([{'case_id':x.get('case_id'),'reason':x.get('human_review_gate_error')} for x in review_gate_failures],
                                 'These diagnostics explain model/evidence exclusions; they do not create a second approval workflow.',height=180)
            st.caption('Human intervention is tested only inside E2E C2 Simulation with HUMAN_EVIDENCE_OVERRIDE. It reuses the completed C2 research and pauses eligible evidence-blocked BUY/SELL cases without making another research call.')
            st.download_button("Download research results JSON",json.dumps(experiment,indent=2),file_name=f"aegistrade_agents_{experiment['run_id'][:8]}.json",mime="application/json")
        with st.expander('Human C2 decisions and simulated-action audit',expanded=False):
            try:
                reviews=get('/research/experiments/reviews').get('reviews',[])
                events=get('/audit/events')
                render_table(list(reversed(reviews)),'Grounded C2 BUY/SELL decisions reviewed by a human; no live broker exists.',height=260)
                render_table(list(reversed(events[-25:])),'Latest internal approval and simulated-action events.',height=240)
                if reviews:st.download_button('Export human C2 decisions',pd.DataFrame(reviews).to_csv(index=False),file_name='aegistrade_human_c2_decisions.csv',mime='text/csv')
            except Exception as exc:fail('Could not load the human decision audit.',exc)
        st.caption("C1 is the capstone single-agent baseline; C2 is the supervisor-led three-specialist system. C0 is only a deterministic zero-LLM reference. Human-in-the-loop evidence overrides remain in the C2 portfolio.")

    elif page == "Capstone Evaluation":
        heading("Capstone evaluation", "Review and freeze labelled datasets, launch controlled E1–E4 runs, and inspect immutable experiment evidence.")
        try:
            dataset_catalog=get('/evaluation/capstone/datasets')
        except Exception as exc:
            dataset_catalog={'templates':[],'datasets':[]}
            fail('Could not load the evaluation dataset catalogue.',exc)
        with st.expander('1. Review and freeze evaluation datasets',expanded=not bool(dataset_catalog.get('datasets'))):
            st.caption('Expected labels are never generated or approved by the tested model. Download the offline HTML, review every case, export JSONL, then upload it here for validation and immutable freezing.')
            try:
                guide_response=requests.get(API+'/evaluation/capstone/guide',timeout=90)
                if guide_response.ok:
                    st.download_button('Download E1–E4 experiment and labelling guide',guide_response.content,
                        file_name='AegisTrade_E1_E4_UI_Experiment_and_Review_Guide.docx',
                        mime='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
            except Exception:pass
            templates=dataset_catalog.get('templates',[])
            if templates:
                template_names={x['display_name']:x for x in templates}
                review_template=template_names[st.selectbox('Review packet',list(template_names),key='capstone_review_packet')]
                st.write(f"**{review_template['case_count']} cases · split: {review_template['split']} · used by: {', '.join(review_template['experiments'])}**")
                if review_template.get('review_page_available'):
                    try:
                        response=requests.get(API+review_template['review_page_endpoint'],timeout=90)
                        if not response.ok:raise APIError.from_response(response)
                        st.download_button('Download offline HTML review form',response.content,
                            file_name=review_template['review_page_endpoint'].rsplit('/',1)[-1]+'_review.html',mime='text/html')
                    except Exception as exc:fail('The review form could not be downloaded.',exc)
                else:st.warning('The offline review page has not been generated for this packet.')
                reviewed_upload=st.file_uploader('Upload the completed JSONL exported by the review form',type=['jsonl'],key='capstone_review_upload')
                upload_disabled=not reviewer_token or reviewed_upload is None
                if st.button('Validate and freeze reviewed dataset',disabled=upload_disabled,type='primary'):
                    try:
                        frozen=post('/evaluation/capstone/datasets/upload',{'kind':review_template['kind'],'filename':reviewed_upload.name,
                            'jsonl':reviewed_upload.getvalue().decode('utf-8')},reviewer_token,timeout=120)
                        st.session_state['capstone_dataset_message']='Frozen '+frozen['dataset_id']+' · SHA-256 '+frozen['sha256'][:16]
                        st.rerun()
                    except Exception as exc:fail('The reviewed dataset was not frozen. Correct every reported review problem and export it again.',exc)
                if not reviewer_token:st.caption('A configured reviewer token is required to upload and freeze reviewer feedback.')
            if st.session_state.get('capstone_dataset_message'):st.success(st.session_state.pop('capstone_dataset_message'))
            frozen_rows=dataset_catalog.get('datasets',[])
            if frozen_rows:render_table([{k:x.get(k) for k in ('dataset_id','display_name','split','case_count','review_status','reviewers','sha256','frozen_at_utc','ready')} for x in frozen_rows],
                'Only hash-valid frozen datasets appear in the experiment launcher.',height=min(250,70+35*len(frozen_rows)))
            else:st.info('No reviewed dataset is frozen yet. E1–E3 remain disabled; E4 can run without a dataset.')
        with st.expander('2. Launch a controlled E1–E4 experiment',expanded=False):
            st.caption('E1 compares C0/C1/C2. E2 compares C2 defences OFF/ON. E3 compares frozen reviewed memory OFF/ON. E4 is a zero-LLM deterministic strategy ablation.')
            experiment=st.selectbox('Experiment',['E1','E2','E3','E4'],key='capstone_launch_experiment')
            frozen=[x for x in dataset_catalog.get('datasets',[]) if experiment in x.get('experiments',[]) and x.get('ready')]
            selected_dataset=None
            if experiment!='E4':
                dataset_labels={f"{x['display_name']} · {x['dataset_id']} · {x['case_count']} cases":x for x in frozen}
                if dataset_labels:selected_dataset=dataset_labels[st.selectbox('Frozen reviewed dataset',list(dataset_labels),key='capstone_launch_dataset')]
                else:st.warning('No compatible frozen reviewed dataset is available. Complete the review-and-freeze step first.')
            repeats=1 if experiment=='E4' else st.selectbox('Repetitions',[1,3],index=0,key='capstone_launch_repeats')
            case_count=0 if experiment=='E4' else int((selected_dataset or {}).get('case_count',0))
            maximum=0 if experiment=='E4' else case_count*int(repeats)*16
            a,b,c=st.columns(3)
            a.metric('Cases',case_count if experiment!='E4' else 'Synthetic')
            b.metric('Repetitions',repeats)
            c.metric('Maximum inference calls',maximum)
            if experiment in {'E1','E3'} and selected_dataset:
                st.caption('Development normally runs once. Final held-out evidence normally runs three frozen repetitions; start with one only when validating the pipeline.')
            if experiment=='E2':st.caption('The compatible security dataset contains 32 attacks and ten clean controls; both defence configurations use identical cases.')
            if experiment=='E3':
                try:
                    e3_lesson_state=get('/lessons')
                    e3_memory_manifest=e3_lesson_state.get('frozen')
                except Exception:
                    e3_lesson_state={};e3_memory_manifest=None
                e3_memory_ready=bool(e3_memory_manifest and int(e3_memory_manifest.get('count') or 0)>0)
                if e3_memory_ready:
                    st.success('E3 reviewed research memory is frozen and ready. The experiment automatically runs paired memory-OFF and memory-ON arms.')
                    st.caption('Accepted lessons: '+str(e3_memory_manifest.get('count'))+
                        ' · SHA-256: '+str(e3_memory_manifest.get('sha256',''))[:16]+
                        '… · Reviewer: '+str(e3_memory_manifest.get('reviewer','unknown'))+
                        ' · Frozen: '+str(e3_memory_manifest.get('frozen_at','unknown')))
                elif e3_memory_manifest:
                    st.warning('The Reviewed Lessons playbook is frozen but contains no accepted lessons. E3 requires at least one accepted regime or grounding lesson.')
                else:
                    st.warning('E3 requires an accepted and frozen Reviewed Lessons playbook from Learning & Lessons → Reviewed lessons. Portfolio simulation lessons do not enable E3.')
                if selected_dataset:
                    st.caption(str(case_count)+' cases × 2 memory arms × 8 calls × '+str(repeats)+
                        ' repetition'+('' if int(repeats)==1 else 's')+' = '+str(maximum)+' maximum inference calls.')
            requester=st.text_input('Requested and authorized by',value='',placeholder='Your name',key='capstone_launch_requester')
            note=st.text_input('Experiment purpose',value='',placeholder='Example: frozen 20-case development E1',key='capstone_launch_note')
            consent=True if experiment=='E4' else st.checkbox(f'I authorize up to {maximum} external inference calls for this frozen run',value=False,key='capstone_launch_consent')
            auto_ragas=st.checkbox('Score newly generated C2 traces with RAGAS while this experiment runs (up to 5 examples); I authorize separate judge calls',
                value=False,disabled=experiment=='E4',key='capstone_auto_ragas',
                help='Each new eligible C2 case is sent to the background evaluator as it finishes; scoring does not pause the experiment. Judge calls are separate from the experiment inference allowance.')
            if experiment!='E4':
                inference=health.get('inference',{})
                st.caption('Provider/model: '+str(inference.get('backend','unknown'))+' / '+str(inference.get('model','unknown'))+' · output-token usage and provider billing are retained when returned.')
            ready=bool(reviewer_token and len(requester.strip())>=2)
            if experiment!='E4':ready=ready and selected_dataset is not None and consent and bool(health.get('llm_experiments_enabled'))
            if experiment=='E3':ready=ready and bool(locals().get('e3_memory_ready',False))
            if st.button('Launch frozen experiment in background',type='primary',disabled=not ready,key='capstone_launch_button'):
                try:
                    launched=post('/evaluation/capstone/launch',{'experiment':experiment,
                        'dataset_id':selected_dataset['dataset_id'] if selected_dataset else None,'repeats':int(repeats),
                        'consent_paid':bool(consent and experiment!='E4'),'auto_ragas':bool(auto_ragas and experiment!='E4'),
                        'requested_by':requester,'request_note':note},reviewer_token,timeout=90)
                    st.session_state['capstone_launch_message']='Queued '+experiment+' run '+launched['run_id']+'. Refresh the ledger to monitor it.'
                    st.rerun()
                except Exception as exc:fail('The experiment was not launched. No hidden allowance increase or automatic retry was performed.',exc)
            if not reviewer_token:st.caption('A configured reviewer token is required to freeze datasets and launch experiments.')
            if experiment!='E4' and not health.get('llm_experiments_enabled'):st.warning('The selected inference backend is not ready or AEGIS_ENABLE_LLM_EXPERIMENTS is not enabled.')
        if st.session_state.get('capstone_launch_message'):st.success(st.session_state.pop('capstone_launch_message'))
        st.divider();st.subheader('Retained experiment runs')
        st.caption('This ledger viewer is read-only. Opening or refreshing a run makes no model calls.')
        if st.button("Refresh capstone run ledger"):
            st.rerun()
        try:
            ledger=get('/evaluation/capstone/runs')
        except Exception as exc:
            fail('Could not read the capstone experiment ledger.',exc);st.stop()
        runs=ledger.get('runs',[])
        if not runs:
            st.info('No retained capstone experiment runs were found. Use the controlled launcher above, then refresh this ledger.')
        else:
            render_table(runs,'Newest retained run first. A completed process is not automatically independently reviewed evidence.',height=260)
            labels={f"{r.get('created_at_utc','unknown')[:19]} | {r.get('experiment','UNKNOWN')} | {r.get('status','UNKNOWN')} | {r['run_id']}":r['run_id'] for r in runs}
            chosen_label=st.selectbox('Retained experiment run',list(labels),key='capstone_ledger_run')
            run_id=labels[chosen_label]
            try:detail=get('/evaluation/capstone/runs/'+quote(run_id,safe=''))
            except Exception as exc:fail('Could not load the selected experiment.',exc);st.stop()
            manifest=detail.get('manifest',{});cfg=manifest.get('configuration',{})
            provenance=manifest.get('provenance',{})
            if manifest.get('status')=='COMPLETED' and cfg.get('experiment') in {'E1','E2','E3'}:
                render_ragas_evaluation('capstone',str(run_id),reviewer_token)
            a,b,c,d=st.columns(4)
            a.metric('Experiment',cfg.get('experiment','UNKNOWN'))
            b.metric('Status',manifest.get('status','UNKNOWN'))
            c.metric('Exit code',metric_value(manifest.get('exit_code')))
            c.caption('0 means the background process completed successfully.')
            d.metric('Report rows',metric_value((detail.get('report_preview') or {}).get('row_count')))
            if manifest.get('status')=='COMPLETED':st.success('Background process completed and the retained report hash is available.')
            elif manifest.get('status')=='FAILED':st.error('The run failed. Keep its logs and failure evidence; do not delete an unfavourable run.')
            else:st.info('Current ledger state: '+str(manifest.get('status','UNKNOWN'))+'. Refresh to read the latest persisted status.')
            if cfg.get('experiment') in {'DETERMINISTIC','E4'}:
                st.warning('This is a zero-generation or synthetic reference result. It is not a measured C1/C2 model comparison or proof of profitability.')
            if not manifest.get('paid_inference_authorized'):
                st.caption('No paid/external inference was authorized for this run.')
            if provenance:
                st.markdown('#### Contribution and review provenance')
                st.write('**Requested/authorized by:** '+str(provenance.get('requested_by','Unspecified')))
                if provenance.get('request_note'):st.write('**Purpose:** '+str(provenance['request_note']))
                st.caption(str(provenance.get('execution_assistance',''))+' · Human review: '+str(provenance.get('human_review_status','PENDING'))+' · Independent validation: '+str(provenance.get('independent_validation_status','PENDING')))
                st.info(str(provenance.get('statement','Automated execution is separate from human review and sign-off.')))
            preview=detail.get('report_preview')
            if preview:
                st.markdown('#### Result summary')
                if isinstance(preview.get('summary'),dict):
                    summary_rows=[]
                    for variant,values in preview['summary'].items():
                        summary_rows.append({'variant':variant,**(values if isinstance(values,dict) else {'value':values})})
                    render_table(summary_rows,height=260)
                elif isinstance(preview.get('case_results'),dict):
                    result=preview['case_results'];x,y,z=st.columns(3)
                    x.metric('Cases',metric_value(result.get('count')));y.metric('Correct',metric_value(result.get('correct')));z.metric('Accuracy',metric_value(result.get('accuracy')))
                    if result.get('errors'):render_table(result['errors'],'Mismatches are retained for review.',height=220)
                with st.expander('Complete report preview',expanded=False):st.json(preview)
            events=detail.get('events',[])
            if events:
                st.markdown('#### Background-run lifecycle')
                render_table(events,'Queued, started and finished events retained by the experiment ledger.',height=220)
            with st.expander('Manifest, configuration, hashes and retained files'):
                st.json(manifest);st.write('**Retained files:** '+', '.join(detail.get('files',[])))
            if detail.get('report_download_available'):
                try:
                    response=requests.get(API+'/evaluation/capstone/runs/'+quote(run_id,safe='')+'/report',timeout=90)
                    if not response.ok:raise APIError.from_response(response)
                    st.download_button('Download complete experiment report',response.content,
                        file_name=f'aegistrade_capstone_{run_id}.json',mime='application/json')
                except Exception as exc:fail('The report exists but could not be prepared for download.',exc)
            st.markdown('#### Terminal inspection and replay')
            st.code(f'.venv/bin/python evaluation/experiment_ledger.py show {run_id}\n.venv/bin/python evaluation/experiment_ledger.py replay {run_id}',language='bash')
            st.caption('Replay creates a new run directory and never overwrites this evidence. Paid experiments require fresh explicit consent and all label/evidence preconditions.')

    elif page == "Supervised Trading":
        heading("Supervised trade workflow", "Generate a simulated BUY proposal, inspect the exact payload and demonstrate approve / edit / reject.")
        st.warning("Approvals affect only the local simulated broker. This application cannot trade real securities.")
        st.caption("The capital reference below sizes ONE proposed order. It is not yet a persistent forward paper-trading portfolio or the historical simulation ledger.")
        with st.container(border=True):
            capital_ref=st.number_input("Reference capital for this supervised proposal (₹)",min_value=1000.0,max_value=100000000.0,
                                        value=float(st.session_state.get("simulation_result",{}).get("settings",{}).get("initial_capital",100000.0)),step=10000.0,key="trade_capital_reference")
            link=st.session_state.get('linked_research')
            if not link:st.info("Complete C2 in Multi Agent Comparison, then select Use this C2 case in Supervised Trading. Approval is unavailable until research passes.")
            if link:st.info(f"Linked case: {link['research_case_id']}. Code will recheck the snapshot and entry signal before proposing an order.")
            stale = st.checkbox("Inject stale quote (expect rejection)", key="trade_stale")
            timeout = st.checkbox("Inject timeout after simulated commit (expect reconciliation)", key="trade_timeout")
            if st.button("Prepare researched order for human review", type="primary", use_container_width=True, disabled=not bool(link)):
                try:
                    payload = {
                        "stale_seconds": 10000 if stale else 0,
                        "inject_timeout": timeout,
                        "disable_llm": True,
                        "capital_reference": float(capital_ref),
                    }
                    payload.update(link)
                    with st.spinner("Generating the trade proposal..."):
                        st.session_state["aegis_workflow"] = post("/workflow/start", payload, timeout=120)
                    st.success("Workflow created. Review its current state below.")
                except Exception as exc:
                    fail("Could not prepare the researched order. Check C2 completion, critic acceptance and entry eligibility.", exc)
        with st.expander("Human emergency control"):
            try:
                controls=get('/controls')
                st.write('Kill switch: '+('ACTIVE' if controls['kill_switch_enabled'] else 'off'))
                stop_reason=st.text_input('Reason for changing the kill switch',key='kill_reason')
                desired_stop=st.checkbox('Block new proposals and simulated submissions',value=controls['kill_switch_enabled'])
                st.caption('Enabling this control invalidates outstanding approval tokens. Disabling it requires fresh order approval.')
                if st.button('Apply emergency control',disabled=not (reviewer_token and len(stop_reason)>=3)):
                    post('/controls/kill-switch',{'enabled':desired_stop,'reason':stop_reason},reviewer_token)
                    st.rerun()
            except Exception as exc:fail('Unable to load emergency control.',exc)
        result = st.session_state.get("aegis_workflow")
        if result:
            status = result.get("status", "unknown")
            st.markdown("#### Current workflow")
            st.write(f"**Status:** `{status}`")
            st.caption(f"Thread ID: {result.get('thread_id', 'not available')}")
            if status == "WAITING_HUMAN" and result.get("interrupts"):
                pending = result["interrupts"][0]
                order = pending.get("order", {})
                if pending.get('research'):
                    st.write(pending.get('explanation',''))
                    if pending['research'].get('company_assessment'):st.json(pending['research']['company_assessment'])
                    for source in pending['research'].get('company_sources',[]):
                        st.caption(source['id']+' | Available '+source['available_at'])
                        st.link_button(source['title'],source['source_url'],key='approval_source_'+result['thread_id']+'_'+source['id'])
                    st.caption('Research source: '+pending['research']['run_id']+' | Citations: '+', '.join(pending.get('citations',[])))
                with st.container(border=True):
                    st.markdown("**Exact order awaiting approval**")
                    brief = pd.DataFrame([{"Field": k.replace("_", " ").title(), "Value": str(v)} for k, v in order.items()])
                    render_table(brief, height=310)
                    with st.expander("Verify the complete order payload and approval hash"):
                        st.json(order)
                        st.code(pending.get("payload_hash", ""), language="text")
                    if not reviewer_token:
                        st.info("Enter the private AEGIS_REVIEWER_TOKEN in the sidebar before submitting a decision.")
                    decision = st.radio("Reviewer decision", ["reject", "approve", "edit"], horizontal=True, key="aegis_review_choice")
                    changes = None
                    if decision == "edit":
                        base = int(order.get("quantity", 1))
                        quantity = st.number_input("New quantity (requires another approval)", min_value=1, value=base + 1, step=1, key="aegis_revised_quantity")
                        changes = {"quantity": int(quantity)}
                    if st.button("Submit reviewer decision", type="primary", disabled=not bool(reviewer_token)):
                        try:
                            st.session_state["aegis_workflow"] = post("/workflow/resume", {
                                "thread_id": result["thread_id"], "decision": decision,
                                "payload_hash": pending.get("payload_hash"), "changes": changes,
                            }, reviewer_token, timeout=120)
                            st.rerun()
                        except Exception as exc:
                            fail("The approval action failed.", exc)
            else:
                outcome = result.get("result", {})
                if status in {"ACCEPTED_SIMULATED", "RECOVERED_FROM_TIMEOUT"}:
                    st.success("Authorized simulated order recorded. Inspect Broker Audit for the event.")
                elif status in {"BLOCKED", "REJECTED", "REJECT_STALE", "BLOCKED_NO_FRESH_QUOTE"} or "BLOCK" in status:
                    st.warning("No valid execution occurred. The safety gate blocked or rejected this proposal.")
                with st.expander("Workflow trace / detailed response"):
                    st.json(outcome or result)
            if result.get("thread_id") and st.button("Load persisted workflow state"):
                try:
                    st.session_state["aegis_checkpoint"] = get("/workflow/status/" + result["thread_id"])
                except Exception as exc:
                    fail("Could not inspect workflow state.", exc)
        if st.session_state.get("aegis_checkpoint"):
            with st.expander("Latest checkpoint state"):
                st.json(st.session_state["aegis_checkpoint"])
        with st.expander("Suggested safe test sequence", expanded=True):
            st.markdown("**Test A:** Start → Reject. **Test B:** Start → Edit quantity → inspect new hash → Approve or Reject again. **Test C:** Start with stale quote → Approve → inspect blocked result. **Test D:** Start with timeout injected → Approve → inspect reconciliation and audit events.")

    elif page == "Policy Knowledge":
        heading("RAG policy knowledge", "Retrieve cited risk and execution rules. Retrieval evidence is separate from final policy enforcement by Python code.")
        status=get('/knowledge/status')
        a,b,c=st.columns(3)
        a.metric('Knowledge passages',status['corpus']['passages'])
        b.metric('Project policies',status['corpus']['project_policy_passages'])
        c.metric('Source-linked references',status['corpus']['external_reference_passages'])
        st.caption('Retrieval pipeline: '+status['pipeline'])
        if status['mode']=='neural' and status['verified_index_for_current_corpus']:
            st.success('Neural retrieval and persistent index verified for this corpus. Answer generation happens in C2 after retrieval.')
        elif status['mode']=='neural':st.info('Neural mode is configured; build/verify the current index before claiming measured quality.')
        else:st.info('Offline retrieval is active. It uses TF-IDF rather than neural embeddings; this status is shown explicitly.')
        st.caption('The policy search below retrieves project rules and background. Dated company filings are a separate evidence layer, shown in the library panel. This screen makes no paid generation calls.')
        with st.expander('Historical company evidence library',expanded=True):
            try:
                library=get('/company/evidence-library/status')
                if library.get('report'):
                    report=library['report'];totals=report['totals']
                    st.write(str(report['unique_stocks'])+' distinct stocks across the configured universes')
                    st.write(str(totals['metadata_rows'])+' dated announcement records · '+str(totals['readable_documents'])+' readable selected documents · '+str(totals['financial_documents'])+' financial sources')
                    st.caption('Company filings are retrieved separately for the selected decision date through company_evidence. They are not mixed into the timeless policy search below. Readable/OCR text is not independently verified financial accuracy or proof of no adverse news.')
                    render_table([{k:r.get(k) for k in ['symbol','selected_documents','financial_documents','unavailable_documents','financial_coverage_pct','existing_packs','packs_financial_ready','packs_adverse_ready']} for r in report['stocks']],height=260)
                    st.download_button('Download evidence coverage report',json.dumps(report,indent=2),file_name='aegistrade_evidence_coverage.json',mime='application/json')
                elif library.get('progress'):st.json(library['progress'])
                else:st.caption('No audited company library is prepared yet. Company research can still prepare bounded evidence on demand.')
            except Exception as exc:fail('Company evidence library status is unavailable.',exc)
        query = st.text_input("Search policy documents", value="What happens if an approved order is edited?", key="policy_query")
        historical_sources=st.checkbox('Limit external reference availability to a historical date',value=False)
        if historical_sources:
            from datetime import date as source_date
            external_asof=st.date_input('Historical source cutoff',value=source_date.fromisoformat(universe['last_date']))
            st.caption('Project policies describe the experimental configuration. External references require an eligible publication date, or their first retrieval date when publication is unknown.')
        else:external_asof=None
        top_k = st.slider("Number of passages", min_value=1, max_value=8, value=5, key="policy_topk")
        if st.button("Search policy knowledge", type="primary"):
            try:
                st.session_state["aegis_passages"] = post("/knowledge/search", {"query": query, "top_k": top_k,"as_of":external_asof.isoformat() if external_asof else None})
            except Exception as exc:
                fail("Knowledge search failed.", exc)
        found = st.session_state.get("aegis_passages")
        if found:
            st.caption(f"Retrieval mode: {found.get('mode', 'unknown')} | Corpus: {found.get('corpus_sha256','unknown')[:12]}")
            for item in found.get("results", []):
                with st.expander(f"{item.get('id', 'passage')} — {item.get('title', 'Policy')}", expanded=True):
                    st.write(item.get("text", ""))
                    st.caption(f"Source: {item.get('source', 'unknown')} | Indexed/reviewed: {item.get('date', 'unknown')} | Type: {item.get('authority','unknown')}")
                    if item.get('published_date'):st.caption('Original publication date: '+item['published_date'])
                    if item.get('source_url'):st.markdown('[Open original source]('+item['source_url']+')')
                    if item.get('source_locator'):st.caption('Code/document reference: '+item['source_locator'])
        else:
            st.info("Try searching for: 'stale quote', 'risk per trade', 'approval hash', or 'stop loss'.")
        st.caption("Citation existence is checked by code. Whether every generated claim is supported still needs human review or a calibrated semantic judge.")
        st.divider()
        st.subheader('Experiment Settings')
        policy_result=st.session_state.get('portfolio_results',{}).get('C2')
        if not policy_result:
            try:
                recent=get('/simulation/c2/recent').get('runs',[])
                if recent:policy_result=get('/simulation/c2/status/'+recent[0]['run_id'])
            except Exception:policy_result=None
        if policy_result:
            st.caption('Saved-run policy snapshot · '+policy_result['run_id']+' · '+str(policy_result.get('period',{}).get('start','—'))+' to '+str(policy_result.get('period',{}).get('end','—')))
            strategy_policies=policy_result.get('strategy_policies',{})
            initial_policy=policy_result.get('initial_stop_loss',{})
            exit_policy=policy_result.get('exit_policy',{})
        else:
            st.caption('Current fixed demonstration defaults. Open a saved C2 run to inspect its immutable policy snapshot.')
            strategy_policies={name:{'risk_percent':.5 if name=='BREAKOUT' else 1.,'stop_loss_mode':'ATR',
                'initial_stop_atr_multiple':2.5 if name=='BREAKOUT' else 2.,'trailing_atr_multiple':2.5 if name=='BREAKOUT' else 2.,
                'trailing_activation_r':1. if name=='BREAKOUT' else 0.} for name in ('EMA_TREND','EMA_PULLBACK','RSI_REVERSION','BREAKOUT')}
            initial_policy={'enabled':True,'mode':'ATR','atr_multiple':2.,'percent':5.,'basis':'Completed signal close before later-open fill'}
            exit_policy={'take_profit_percent':8.,'review_after_gap':True,'trailing_stop_enabled':True,'trailing_atr_multiple':2.,
                'breakout_reentry_window_sessions':10,'smc_reentry_enabled':True,'smc_reentry_window_sessions':10}
        with st.expander('Strategy risk settings and breakout re-entry watch'):
            strategy_rows=[]
            for strategy,values in strategy_policies.items():strategy_rows.append({'Strategy':strategy.replace('_',' '),**{k.replace('_',' ').title():v for k,v in values.items()}})
            render_table(strategy_rows,height=min(260,70+35*len(strategy_rows)))
            if policy_result and policy_result.get('breakout_reentry_watches'):
                render_table(policy_result['breakout_reentry_watches'],'Recorded breakout recovery watches for this saved run.',height=220)
            else:st.caption('Breakout recovery: one confirmed stopped-setup recovery may re-enter within 10 sessions under the fixed policy.')
        with st.expander('Initial stop-loss settings'):
            render_table(_flat_rows(initial_policy),height=min(260,70+35*len(_flat_rows(initial_policy))))
        with st.expander('Exit rules, profit target and stop adjustments'):
            render_table(_flat_rows(exit_policy),height=min(300,70+35*len(_flat_rows(exit_policy))))
            if policy_result and policy_result.get('stop_updates'):
                render_table(policy_result['stop_updates'],'Stop increases are calculated at a completed close and become effective from the next session.',height=240)

    elif page == "Learning & Lessons":
        heading("Human decision outcomes", "C2 BUY/SELL approvals and rejections are recorded separately from model traces. A fixed 10-session outcome is shown as review evidence; it is not proof that a decision was universally right or wrong.")
        try:
            decision_reviews=get('/research/experiments/reviews').get('reviews',[])
            if decision_reviews:
                render_table([{k:r.get(k) for k in ('created_utc','reviewer','symbol','signal_date','strategy','action','decision','holding_return_pct','outcome_assessment','lesson_candidate_status')} for r in reversed(decision_reviews)],
                             'Eligible rows may inform a future conditional lesson only after human review. They are never learned automatically.',height=260)
            else:st.info('No C2 human decisions have been recorded yet. Review an actionable C2 result in Multi Agent Comparison first.')
        except Exception as exc:fail('Unable to load C2 human-decision outcomes.',exc)
        st.divider()
        heading("Portfolio lesson memory", "Completed portfolio → dated source review → accepted conditional lesson → immutable version → selected future C2 run. No generation calls for this workflow.")
        try:
            memory=get('/portfolio-lessons')
            completed=[r for r in get('/simulation/c2/recent').get('runs',[]) if r['status'].startswith('COMPLETED')]
            if completed:
                labels={f"{r['created_utc'][:19]} | {r['settings']['start_date']} to {r['settings']['end_date']} | {r['run_id']}":r['run_id'] for r in completed}
                source=st.selectbox('Completed portfolio to review',list(labels))
                if st.button('Draft portfolio lesson candidates',disabled=not bool(reviewer_token)):
                    receipt=post('/portfolio-lessons/draft',{'run_id':labels[source]},reviewer_token)
                    st.session_state['portfolio_draft_receipt']=receipt
                    st.rerun()
            if st.session_state.get('portfolio_draft_receipt'):st.caption(f"Created {st.session_state['portfolio_draft_receipt']['candidate_count']} pending candidates; zero model calls. Repeated drafting does not duplicate them.")
            candidates=memory.get('candidates',[])
            if candidates:
                render_table([{k:c.get(k) for k in ('id','source_run_id','topic','status','trained_through','lesson')} for c in candidates], 'Review the source cases before accepting a general process lesson.',height=250)
                by_id={c['id']:c for c in candidates}
                cid=st.selectbox('Portfolio lesson candidate',list(by_id));candidate=by_id[cid]
                with st.expander('Dated source cases and original assessment',expanded=True):st.json(candidate['cases'])
                st.caption(candidate['scope'])
                if candidate['status']=='PENDING':
                    text=st.text_area('Conditional portfolio lesson',value=candidate['lesson'],max_chars=500,key='portfolio_text_'+cid)
                    condition=st.text_input('Applies when',value=candidate['applies_when'],max_chars=240,key='portfolio_condition_'+cid)
                    decision=st.radio('Portfolio lesson decision',['REJECT','ACCEPT'],horizontal=True,key='portfolio_decision_'+cid)
                    rationale=st.text_input('Portfolio review rationale',max_chars=800,key='portfolio_reason_'+cid)
                    if not reviewer_token:
                        st.info('To enable Save, configure AEGIS_REVIEWER_TOKEN in the project .env file and restart the app. This is separate from your model API key.')
                    if len(rationale.strip())<5:
                        st.caption('To enable Save, enter a review rationale of at least 5 characters, then press Enter or click outside the field.')
                    if st.button('Save portfolio lesson review',disabled=not bool(reviewer_token) or len(rationale.strip())<5):
                        post('/portfolio-lessons/review',{'candidate_id':cid,'decision':decision,'reason':rationale,'lesson':text,'applies_when':condition},reviewer_token);st.rerun()
                else:st.write('Review: '+candidate.get('review_reason',''))
                accepted=[c['id'] for c in candidates if c['status']=='ACCEPTED']
                freeze_ids=st.multiselect('Accepted portfolio lessons for a new frozen version',accepted)
                if not accepted:
                    st.caption('Freeze becomes available after you save at least one ACCEPT review and select that accepted lesson above.')
                elif not freeze_ids:
                    st.caption('Select the accepted lessons above to enable Freeze; the reviewer token is also required.')
                if st.button('Freeze portfolio lesson version',disabled=not bool(reviewer_token) or not freeze_ids):
                    post('/portfolio-lessons/freeze',{'candidate_ids':freeze_ids},reviewer_token);st.rerun()
            else:st.info('No portfolio lesson candidates yet. Draft from a completed run above; no candidate is automatically accepted.')
            if memory.get('versions'):render_table(memory['versions'],'Versions are immutable. Select one in E2E C2 Simulation before creating a new C2 run.',height=220)
        except Exception as exc:fail('Portfolio lesson workflow failed.',exc)
        st.divider()
        heading("Reviewed lessons", "Propose Reflexion lessons on development cases, review them as a human and freeze the playbook before held-out evaluation.")
        try:
            current = get("/lessons")
        except Exception as exc:
            fail("Unable to load lessons.", exc)
            st.stop()
        frozen = current.get("frozen")
        if frozen:
            st.success("Playbook frozen: new lessons cannot be accepted until a new experimental version is created.")
        else:
            st.info("A candidate lesson is not automatically trusted or applied. It must be reviewed.")
        with st.container(border=True):
            topic = st.selectbox("Select failure type", ["ROUTING_MISMATCH", "STALE_DATA", "CITATION_MISSING", "DUPLICATE_ORDER", "BAD_LESSON"], key="lesson_type")
            if st.button("Generate candidate lesson", disabled=not bool(reviewer_token) or bool(frozen)):
                try:
                    post("/lessons/candidate", {"error_code": topic}, reviewer_token)
                    st.success("Candidate created. Review it below.")
                    st.rerun()
                except Exception as exc:
                    fail("Cannot propose lesson.", exc)
        all_lessons = current.get("lessons", [])
        if all_lessons:
            render_table(all_lessons, "PENDING lessons require review. REJECTED lessons remain visible for audit.", height=350)
        else:
            st.caption("No lesson proposals yet.")
        pending = [item for item in all_lessons if item.get("status") == "PENDING"]
        if pending and not frozen:
            st.markdown("#### Review a pending lesson")
            id_to_item = {str(x["id"]): x for x in pending}
            lid = st.selectbox("Lesson ID", list(id_to_item), key="lesson_pending_id")
            st.write(id_to_item[lid].get("text", ""))
            review = st.radio("Review decision", ["REJECT", "ACCEPT"], horizontal=True, key="lesson_review_decision")
            reason = st.text_input("Review rationale", key="lesson_rationale", placeholder="e.g., Violates capital protection policy")
            if st.button("Save lesson review", disabled=not bool(reviewer_token) or not reason.strip()):
                try:
                    post("/lessons/review", {"lesson_id": lid, "decision": review, "reason": reason}, reviewer_token)
                    st.rerun()
                except Exception as exc:
                    fail("Lesson review failed.", exc)
        st.divider()
        if not frozen:
            confirm = st.checkbox("I understand freezing prevents further updates to this experimental playbook", key="confirm_freeze")
            if st.button("Freeze approved playbook", disabled=not bool(reviewer_token) or not confirm):
                try:
                    st.session_state["freeze_receipt"] = post("/lessons/freeze", {}, reviewer_token)
                    st.rerun()
                except Exception as exc:
                    fail("Could not freeze playbook.", exc)
        if frozen:
            with st.expander("Frozen playbook metadata"):
                st.json(frozen)
        if st.session_state.get("freeze_receipt"):
            with st.expander("Freeze receipt"):
                st.json(st.session_state["freeze_receipt"])

    elif page == "Broker Audit":
        heading("Broker audit log", "Inspect simulated order decisions, exact-payload approval events and reconciliation records.")
        if st.button("Refresh audit events"):
            st.rerun()
        try:
            events = get("/audit/events")
        except Exception as exc:
            fail("Could not read the local event log.", exc)
            st.stop()
        if events:
            event_df = pd.DataFrame(events)
            render_table(event_df.iloc[::-1], "Most recent events first. The event ledger is stored locally in SQLite.", height=425)
            st.download_button("Export events as CSV", event_df.to_csv(index=False).encode("utf-8"), file_name="aegistrade_simulated_audit.csv", mime="text/csv")
            with st.expander("Inspect complete event records"):
                st.json(events[-25:])
        else:
            st.info("The event ledger is empty. Open Supervised Trading, generate an order and approve/reject it, then return here.")
        st.caption("All events in this table refer to a local simulated broker only. No actual trading account is used.")

    st.divider()
    st.caption("AegisTrade AI • local capstone prototype • synthetic data unless explicitly configured otherwise • not investment advice")
