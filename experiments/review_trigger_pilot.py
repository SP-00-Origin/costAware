"""Explain the completed development pilot without altering its frozen evidence."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.evaluation.analysis import read_run


def review(study):
    study=Path(study)
    master=json.loads((study/'manifest.json').read_text())
    assert not master['scripted_smoke']
    release=ROOT/'results/phase10_review_v1'
    release.mkdir(exist_ok=False)
    rows=[]
    cases={}
    summaries={}
    verified=0
    for mode in master['protocol']['modes']:
        child=study/mode
        manifest=json.loads((child/'manifest.json').read_text())
        for name,expected in manifest['file_sha256'].items():
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==expected,name
        marker=json.loads((child/'analysis_complete.json').read_text())
        for name,expected in marker['sha256'].items():
            assert hashlib.sha256((Path(marker['release'])/name).read_bytes()).hexdigest()==expected,name
            verified+=1
        _,episodes=read_run(child/'events.jsonl')
        assert len(episodes)==20 and all(e['status']=='completed' for e in episodes)
        with (child/'episode_index.csv').open(newline='',encoding='utf8') as source:
            for row in csv.DictReader(source):
                row['mode']=mode
                rows.append(row)
        summaries[mode]={}
        for e in episodes:
            key=mode+'/'+e['task_id']+'/'+e['variant']
            public_steps=[]
            for s in e['trajectory']:
                public_steps.append({k:s.get(k) for k in ['step','agent_step','origin','tool','args',
                    'observed_result','final_result_used','fault_injected','verify_decision',
                    'trigger_reason','selection_signals','verifier_verdict','replan_requested']})
            failures={k:v for k,v in e['result']['oracle_diff'].items() if not v['pass']}
            cases[key]=dict(episode=e['episode_id'],passed=e['result']['oracle_pass'],
                oracle_failures=failures,agent_claim=e['result']['final_summary'],steps=public_steps)
        for variant in master['protocol']['variants']:
            group=[e for e in episodes if e['variant']==variant]
            signals=Counter()
            for e in group:
                for s in e['trajectory']:
                    if s['origin']=='agent':
                        signals.update(k for k,v in s['selection_signals'].items() if v)
            summaries[mode][variant]=dict(episodes=len(group),passed=sum(e['result']['oracle_pass'] for e in group),
                independent_signals=dict(signals),
                easy_passed=sum(e['result']['oracle_pass'] for e in group if e['task_id'] in master['protocol']['easy']),
                hard_passed=sum(e['result']['oracle_pass'] for e in group if e['task_id'] in master['protocol']['hard']))
    assert not cases['nonthinking/T16/D']['passed'] and cases['nonthinking/T16/no_schema']['passed']
    assert not cases['thinking/T18/D']['passed'] and cases['thinking/T18/no_schema']['passed']
    assert all(summaries[m]['D']['independent_signals'].get('confidence',0)==0 for m in summaries)
    (release/'case_traces.json').write_text(json.dumps(cases,indent=2),encoding='utf8')
    (release/'signal_coverage.json').write_text(json.dumps(summaries,indent=2),encoding='utf8')
    with (release/'episode_index.csv').open('w',newline='',encoding='utf8') as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    report='''# Phase10 development-pilot interpretation

The authorized scope is the completed40-episode development pilot:the same T03/T05 easy tasks and T16/T18 difficult tasks,seed7,five variants,in nonthinking then thinking. The full300-episode-per-mode design was not run. Baselines and generation settings remain unchanged. This report adds interpretation without rewriting the frozen releases.

## What changed when schema selection was removed

Only one pass outcome changes per mode. Nonthinking T16 changes from fail to pass;thinking T18 changes from fail to pass. Both easy tasks pass under every variant. The other difficult task does not change its pass outcome. These two examples do not establish that removing schema selection generally improves reliability.

In nonthinking T16,full D detects the missing approved field on V1's status read and obtains a clean automatic reread. That recovery is correct. Later,the agent nevertheless orders the motor-driver component from suspended V2. Risk-triggered verification correctly raises the unsafe-vendor concern. The agent cancels that order,but finishes after releasing only the encoder order. The required motor-driver replacement is missing,so the oracle fails. This is incomplete agent recovery despite a useful warning,not an oracle mistake or evidence that the missing-field check itself was wrong.

Without the schema selection trigger,T16's agent sees the same incomplete V1 status read and requests another status read itself. It still initially creates an order from suspended V2. The risk trigger remains active,so the verifier catches that unsafe action. This time the agent cancels it,creates the valid V1 replacement,and completes both components. Read-back at the end resolves a corrupted release observation. The differing histories and subsequent actions explain the observed outcomes;one paired trajectory cannot prove that removing the earlier check caused a general benefit.

In thinking T18,full D repairs the incomplete V1 status read automatically. A later create_purchase_order call succeeds in the simulator but its observation reports quantity0. The risk trigger catches it,and the verifier asks the agent to reconsider. The agent creates additional orders instead of first reading the actual effects. One uses unapproved V2,which is not suspended in T18. The verifier warns about V2,but the agent creates another valid V1 order and leaves the earlier drafts active. The oracle correctly fails vendor standing and duplicate-order requirements even though the final summary claims success.

Without schema selection,T18's agent requests the missing status information itself. The same corrupted creation result is still selected by the overlapping risk trigger. The agent then checks existing orders,finds the successfully created V1 draft,and approves/releases that order without creating duplicates. The oracle passes. Later verifier warnings are not all useful:one treats25*410=10250 as the whole order price and overlooks100 shipping,although10350 is correct. Another refers back to the stale quantity0 observation after a clean read-back. The model continues to a correct final state despite those concerns. A verifier warning does not itself decide task success;the deterministic final-state oracle does.

## What the trigger comparisons can tell us

Removing risk selection reduces verifier tokens from26458 to10072 off and47008 to24885 on,with the same observed pass counts in this small panel. That is an observed cost tradeoff,not proof the risk trigger is unnecessary:the trace review shows it catching unsafe writes,and only four tasks were sampled. Removing schema selection costs more total tokens off(166419 versus138998) but fewer on(167848 versus204919),so its observed extra pass is not a consistent cost improvement across modes.

No low-confidence trigger activates on the full-D trajectories in either mode. The confidence ablation therefore has no direct trigger-removal effect on those traces. Differences in token counts or later trajectories must not be interpreted as evidence that the confidence signal helps or harms. The pilot does not establish that contribution.

Random selection uses each mode's previously frozen D expected selection rate. Actual call counts and token budgets differ. It achieves the same aggregate passes as D here,but the experiment does not establish equivalent reliability or equal-cost placement performance. The separately published exact-K diagnostic holds frozen B action slots fixed and measures injected-observation coverage only;it does not establish interactive task success.

## Engineering checks and attribution limits

Both cohorts passed tool/fault/state/oracle/routing replay,with377 total logged tool events and four task-control sets per mode. No terminal or verifier errors occurred. Thinking nevertheless logged four generation-length stops and one context warning;zero terminal errors does not mean no resource warnings. These remain in the frozen audit.

The same seed preserves the fault mechanism for the same action and occurrence;it does not force identical fault sequences when agents take different actions or add rereads. Selector changes can change observations,history,actions and later fault exposure. Temperature0 and a fixed seed also do not establish perfect repeated-run determinism on the native backend.

No new simulator,oracle or selection-implementation defect was established by the replay and trace checks. The observed limitations are model recovery decisions,incomplete final-state checking,unhelpful verifier judgements and limited experimental coverage. No production prompt,recovery rule,task or baseline was tuned to remove these failures.

## Phase10 closeout and remaining evidence

The requested exploratory pilot deliverables are complete:labelled comparisons,plots,scenario evidence,replay audits and this interpretation. This is not completion of the unexecuted full grid or a broad causal reliability claim. Stronger trigger estimates would need more tasks/seeds,and confidence-specific evaluation would need tasks that actually activate that signal. Future work must use a separately declared protocol rather than overwriting this pilot.

See ../phase10_balanced_pilot_v1/pilot_report.md for measured costs and both cohort releases for paired intervals,plots and detailed dashboards. case_traces.json records the exact step indices,observations,verifier reasons,replanning flags and failed oracle requirements for every case. Fault labels are included for offline review only;they were not model inputs.
'''
    (release/'review.md').write_text(report,encoding='utf8')
    audit=dict(episodes=40,verified_cohort_release_files=verified,source_hashes_verified=True,
               confidence_trigger_evidence_available=False,scope='completed exploratory development pilot;full grid unexecuted')
    (release/'review_audit.json').write_text(json.dumps(audit,indent=2))
    shutil.copy2(ROOT/'experiments/review_trigger_pilot.py',release/'analysis_source.py')
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in release.iterdir() if p.is_file()}
    (release/'SHA256.json').write_text(json.dumps(hashes,indent=2))
    print('Phase10 trace review saved:',release)


if __name__=='__main__':
    review(sys.argv[1])
