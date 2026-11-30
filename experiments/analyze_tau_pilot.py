"""Audit and package external pilot scores separately from native evidence."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile,ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ['TAU2_DATA_DIR']=str(ROOT/'output/tau2_v2_source/data')
os.environ['LITELLM_LOCAL_MODEL_COST_MAP']='True'
from experiments.collect_frozen_modes import digest


def analyze(study):
    from loguru import logger
    logger.remove()
    logger.add(sys.stderr,level='ERROR')
    from tau2.domains.retail.environment import get_environment
    from tau2.data_model.tasks import Task
    from tau2.data_model.simulation import SimulationRun
    from tau2.evaluator.evaluator_env import EnvironmentEvaluator
    study=Path(study)
    manifest=json.loads((study/'manifest.json').read_text())
    for name,expected in manifest['source_sha256'].items():
        assert digest(ROOT/name)==expected,'Adapter changed after collection: '+name
    assert digest(study/'external_source.zip')==manifest['external_source_sha256']
    assert digest(study/'adapter_source.zip')==manifest['adapter_source_sha256']
    outcomes=json.loads((study/'outcomes.json').read_text())
    protocol=manifest['protocol']
    assert len(outcomes)==protocol['episodes']==4
    assert {(o['task_id'],o['policy']) for o in outcomes}=={(t,p) for t in protocol['task_ids'] for p in protocol['policies']}
    tasks={t['id']:Task.model_validate(t) for t in json.loads((study/'tasks.json').read_text())}
    controls=[]
    replay=[]
    traces=[]
    database=json.loads((ROOT/'output/tau2_v2_source/data/tau2/domains/retail/db.json').read_text())
    valid_orders=set(database['orders'])
    for key,task in tasks.items():
        assert hashlib.sha256(task.model_dump_json().encode()).hexdigest()==manifest['task_sha256'][key]
        from tau2.data_model.message import AssistantMessage,ToolCall
        env=get_environment()
        history=[]
        for i,action in enumerate(task.evaluation_criteria.actions):
            call=ToolCall(id=str(i),name=action.name,arguments=action.arguments)
            history.extend([AssistantMessage(role='assistant',tool_calls=[call]),env.get_response(call)])
        positive=EnvironmentEvaluator.calculate_reward(get_environment,task,history).reward
        empty=EnvironmentEvaluator.calculate_reward(get_environment,task,[]).reward
        assert positive==1 and empty==0
        controls.append(dict(task_id=key,reference=positive,empty=empty))
    for row in outcomes:
        if row['status']=='error':
            replay.append(dict(task_id=row['task_id'],policy=row['policy'],status='error retained;no completed simulation score to replay'))
            continue
        simulation=SimulationRun.model_validate_json((study/row['file']).read_text(encoding='utf8'))
        invalid=[]
        for index,message in enumerate(simulation.messages):
            if message.role!='assistant':
                continue
            for call in message.tool_calls or []:
                order=call.arguments.get('order_id')
                if order is not None and order not in valid_orders:
                    previous_user=any(m.role=='user' and order in (m.content or '') for m in simulation.messages[:index])
                    invalid.append(dict(order_id=order,tool=call.name,mentioned_by_user_before_call=previous_user))
        traces.append(dict(task_id=row['task_id'],policy=row['policy'],termination=simulation.termination_reason.value,
            invalid_order_id_calls=invalid,
            tool_errors=sum(m.role=='tool' and getattr(m,'error',False) for m in simulation.messages),
            tools=[c.name for m in simulation.messages if m.role=='assistant' for c in m.tool_calls or []]))
        score=EnvironmentEvaluator.calculate_reward(get_environment,tasks[row['task_id']],simulation.messages)
        assert simulation.reward_info.reward==row['reward']
        normal=simulation.termination_reason.value in ['agent_stop','user_stop']
        if normal:
            assert score.reward==row['reward']
        else:
            assert row['reward']==0,'Premature termination must not count as success'
        replay.append(dict(task_id=row['task_id'],policy=row['policy'],termination=simulation.termination_reason.value,
            recorded_reward=row['reward'],replayed_database_reward=score.reward,
            db_check=score.db_check.model_dump(mode='json') if score.db_check else None,
            messages=len(simulation.messages),strict_tool_output_replay=True))
    requests=[json.loads(line) for line in (study/'requests.jsonl').read_text().splitlines()]
    inputs=[json.loads(line) for line in (study/'model_inputs.jsonl').read_text().splitlines()]
    for request in inputs:
        if request['role']=='verifier':
            evidence=json.loads(request['messages'][-1]['content'])
            assert set(evidence)=={'domain_policy','latest_result','history'}
            for message in evidence['history']+[evidence['latest_result']]:
                assert set(message)<= {'role','content','tool_calls','id','name'}
    verdicts=[json.loads(line) for line in (study/'verdicts.jsonl').read_text().splitlines()] if (study/'verdicts.jsonl').exists() else []
    summaries={}
    for policy in protocol['policies']:
        case_rows=[r for r in outcomes if r['policy']==policy]
        events=[r for r in requests if r['case']['policy']==policy]
        finished=[r for r in events if r['event']=='request_finished']
        usage={}
        for role in ['agent','verifier','user_simulator']:
            group=[r for r in finished if r['role']==role]
            usage[role]=dict(calls=len(group),input_tokens=sum(r['usage']['input_tokens'] for r in group),
                output_tokens=sum(r['usage']['output_tokens'] for r in group),
                total_tokens=sum(r['usage']['total_tokens'] for r in group),
                length_stops=sum(r['metadata'].get('finish_reason')=='length' for r in group),
                context_warnings=sum(bool(r['metadata'].get('near_context_limit')) for r in group))
        summaries[policy]=dict(planned=len(case_rows),passed=sum(r['reward']==1 and r['status']=='completed' for r in case_rows),
            errors=sum(r['status']=='error' for r in case_rows),usage=usage,
            provider_errors=sum(r['event']=='request_error' for r in events),
            verifier_errors=sum(r['error'] is not None for r in verdicts if r['case']['policy']==policy),
            suspicious_verdicts=sum(r['verdict']['suspicious'] for r in verdicts if r['case']['policy']==policy))
    assert summaries['OFF']['usage']['verifier']['calls']==0
    audit=dict(task_controls=controls,replay=replay,recorded_request_inputs=len(inputs),
               source_archives_verified=True,verifier_evidence_allowlist_checked=True,
               external_reward_basis='DB only;official strict ENV replay',
               native_fault_confusion_matrix='not applicable;no injected fault labels')
    (study/'audit.json').write_text(json.dumps(audit,indent=2))
    (study/'summary.json').write_text(json.dumps(summaries,indent=2))
    (study/'trace_diagnostics.json').write_text(json.dumps(traces,indent=2))
    lines=['# Phase11 pinned external retail pilot','',
        'Official tau2-bench release v2.0.0,commit '+protocol['commit']+'. '
        'Base retail tasks33/34 are the two DB-only tasks;they were selected before inference '
        'to preserve deterministic scoring. This is a four-episode custom compatibility/performance pilot,not a text-v1 leaderboard evaluation.','',
        '| Variant | Passed / planned | Errors | Agent tokens | Verifier tokens | User-simulator tokens |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for policy,s in summaries.items():
        u=s['usage']
        lines.append(f'| {policy} | {s["passed"]}/{s["planned"]} | {s["errors"]} | {u["agent"]["total_tokens"]:,} | {u["verifier"]["total_tokens"]:,} | {u["user_simulator"]["total_tokens"]:,} |')
    lines+=['','The same Qwen3:8b checkpoint runs all three roles sequentially with thinking off,'
        '8192 context,4096 output tokens and model seed7. Official agent/user prompts,domain tools '
        'and database evaluator are retained;local transport is substituted. ON adds an '
        'observation-only verifier and uncertain concerns for replanning. It does not reproduce '
        'the native procurement selector or automatic read retry. No injected native faults '
        'or LLM-based reward judge are used.','',
        'All errors remain in planned denominators. Premature termination is not success even '
        'if a partial database effect happens to match. State replay and per-task reference/empty '
        'controls are in audit.json. Role-specific calls,resource warnings and verifier errors are '
        'in summary.json. Unknown usage from failed requests is not silently treated as measured zero.','',
        'Two closely related tasks and one local user simulator cannot establish generalization,'
        'equivalence or adaptive-Policy-D superiority. User generation can vary with agent history. '
        'No external scores are pooled with native scores. Native fault detection/selection confusion '
        'metrics are unavailable here because the external pilot has no seeded corruption labels.','',
        'A startup-only adapter failure occurred before any inference in the retained readiness '
        'record;the official user builder fixed the missing-user-tools assumption. No completed '
        'model outcome was replaced. The original costaware_env remains on Python3.11;this run '
        'uses the separate cloned Python3.12 environment with user-site imports disabled.']
    for r in replay:
        lines+=['',json.dumps(r)]
    lines+=['','## Conversation and termination review','',
        'The conversations must be reviewed alongside the rewards. Repeated requests,invalid '
        'order identifiers and the30-step interaction limit can prevent task completion. The '
        'local user simulator sometimes invents purchase information;the retained messages '
        'include an ORD123456 claim that is absent from the benchmark database. This undermines '
        'customer-simulation fidelity and prevents attributing failures solely to the agent or '
        'verification. No prompt was tuned after these outcomes.','',
        'trace_diagnostics.json lists invalid order-ID calls,which were mentioned by the user '
        'before the call,tool errors and tool sequences. Full messages and role-specific model '
        'inputs are retained in the frozen archive. This is a source-of-error diagnostic,not '
        'a ground-truth classification of every conversational error.']
    (study/'phase11_report.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    release=ROOT/'results/phase11_tau_retail_v1'
    release.mkdir(exist_ok=False)
    for name in ['manifest.json','summary.json','audit.json','outcomes.json','phase11_report.md','trace_diagnostics.json']:
        shutil.copy2(study/name,release/name)
    shutil.copy2(ROOT/'output/phase11_setup/environment_verified.json',release/'environment_setup.json')
    (release/'requirements_external.txt').write_text('\n'.join(n+'=='+v for n,v in sorted(manifest['packages'].items()) if n.lower()!='tau2')+'\n')
    (release/'README.md').write_text('# External pilot evidence\n\nRead phase11_report.md and trace_diagnostics.json before interpreting scores. '
        'The frozen ZIP contains official source,data,adapter source,all request inputs,usage,verdicts,simulation results and the analysis source. '
        'The benchmark source is pinned to commit989d3285ae669e49503324bdb9981bf14fccedeb(v2.0.0);its license is included in external_source.zip. '
        'Use costaware_tau312_env,Python3.12,with python -s to exclude user-site packages. '
        'environment_setup.json records the clone and preserved native versions;requirements_external.txt records additional-runtime package versions. '
        'The adapter and protocol are experiments/tau_adapter.py and experiments/protocols/phase11_tau_retail_pilot_v1.json. '
        'Run python -s experiments/run_tau_pilot.py --offline-check before starting a new separately labelled collection. '
        'Do not overwrite this release or pool these scores with native results.\n',encoding='utf8')
    shutil.copy2(ROOT/'experiments/analyze_tau_pilot.py',study/'analysis_source.py')
    startup=ROOT/'output/phase11_tau_pilot_ac5b23e6b9634bd6bf0fa0606bfba334/startup_failure.json'
    if startup.exists():
        shutil.copy2(startup,release/'readiness_startup_failure.json')
    (release/'dashboard.html').write_text('<!doctype html><meta charset="utf-8"><h1>Phase11 external pilot</h1><p>Two DB-only retail tasks;custom OFF/ON evaluation.</p><p><a href="phase11_report.md">Report</a></p><pre>'+__import__('html').escape(json.dumps(summaries,indent=2))+'</pre>',encoding='utf8')
    with ZipFile(release/'frozen_external_pilot.zip','w',ZIP_DEFLATED) as archive:
        for path in study.rglob('*'):
            if path.is_file():
                archive.write(path,path.relative_to(study))
    with ZipFile(release/'frozen_external_pilot.zip') as archive:
        assert archive.testzip() is None
    hashes={p.name:digest(p) for p in release.iterdir() if p.is_file()}
    (release/'SHA256.json').write_text(json.dumps(hashes,indent=2))
    (study/'analysis_complete.json').write_text(json.dumps(dict(release=str(release),sha256=hashes),indent=2))
    print('Audited external pilot release',release)


if __name__=='__main__':
    analyze(sys.argv[1])
