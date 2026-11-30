"""Replay,audit and publish the complete labelled Phase10 ablation grid."""
import copy
from collections import Counter
import csv
import hashlib
import html
import json
from pathlib import Path
from random import Random
import shutil
import sys
from zipfile import ZipFile,ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiments import audit_phase8 as base_audit
from experiments.ablation_routes import decide,signals
from experiments.analyze_frozen_modes import measurements,percentile
from experiments.collect_frozen_modes import digest
from src.environment.tasks import Task,get_task
from src.evaluation.analysis import read_run,write_report
from src.evaluation.validate import validate_all


def interval(task_rows,metric):
    tasks=sorted(task_rows)
    values=[row[metric] for task in tasks for row in task_rows[task]]
    rng=Random(0)
    draws=[]
    for _ in range(2000):
        sampled=rng.choices(tasks,k=len(tasks))
        rows=[row[metric] for task in sampled for row in task_rows[task]]
        draws.append(sum(rows)/len(rows))
    return dict(estimate=sum(values)/len(values),ci95=[percentile(draws,.025),percentile(draws,.975)])


def fixed_trace_diagnostic(mode='nonthinking'):
    release=ROOT/'results/qwen_mode_baselines_v1/manifest.json'
    manifest=json.loads(release.read_text())
    path=Path(manifest['collections'][mode]['path'])/'events.jsonl'
    if not path.exists():
        return dict(available=False,reason='Original frozen B trajectory log not found;do not fabricate the diagnostic')
    header,episodes=read_run(path)
    rows=[]
    for episode in episodes:
        if episode['policy']!='B':
            continue
        history=[]
        original=[]
        selected=[]
        for step in episode['trajectory']:
            if step['origin']=='agent':
                action=dict(tool=step['tool'],args=step['args'],confidence=step.get('action_confidence'))
                choice=decide('D',action,step['observed_result'],history,step['agent_step'],config=header['config']['policy_config'])[0]
                original.append(step)
                selected.append(choice)
            history.append(step)
        n=len(original)
        k=sum(selected)
        faulty=sum(bool(s.get('fault_injected')) for s in original)
        captured=sum(choice and bool(step.get('fault_injected')) for choice,step in zip(selected,original))
        rows.append(dict(task=episode['task_id'],seed=episode['seed'],original_slots=n,
                         selected_slots=k,injected_faults=faulty,D_covered=captured,
                         exact_K_random_expected_covered=k*faulty/n if n else 0))
    grouped={}
    for row in rows:
        grouped.setdefault(row['task'],[]).append({'delta':row['D_covered']-row['exact_K_random_expected_covered']})
    return dict(available=True,run_id=header['run_id'],rows=rows,
                total_selected_slots=sum(r['selected_slots'] for r in rows),
                D_covered=sum(r['D_covered'] for r in rows),
                exact_K_random_expected_covered=sum(r['exact_K_random_expected_covered'] for r in rows),
                mean_coverage_difference=interval(grouped,'delta'),
                scope='Identical B traces and exactly K selection slots;offline corruption coverage,not interactive oracle success or equal token expenditure.')


def historical_control(fresh,mode='nonthinking'):
    manifest=json.loads((ROOT/'results/qwen_mode_baselines_v1/manifest.json').read_text())
    path=Path(manifest['collections'][mode]['path'])/'events.jsonl'
    if not path.exists():
        return dict(available=False,reason='Historical D trajectory log not found')
    header,episodes=read_run(path)
    previous={(e['task_id'],e['seed']):e for e in episodes if e['policy']=='D'}
    pairs=[]
    grouped={}
    for episode in fresh:
        old=previous[episode['task_id'],episode['seed']]
        a,b=measurements(old),measurements(episode)
        grouped.setdefault(episode['task_id'],[]).append({'success':b['success']-a['success']})
        pairs.append(dict(task=episode['task_id'],seed=episode['seed'],historical_pass=bool(a['success']),fresh_pass=bool(b['success'])))
    return dict(available=True,historical_run=header['run_id'],pairs=pairs,
                historical_passed=sum(r['historical_pass'] for r in pairs),
                fresh_passed=sum(r['fresh_pass'] for r in pairs),
                agreeing_outcomes=sum(r['historical_pass']==r['fresh_pass'] for r in pairs),
                fresh_minus_historical=interval(grouped,'success'),
                scope='Repeat variability only;historical outcomes are not pooled into the fresh ablation control.')


def analyze(study):
    study=Path(study)
    manifest=json.loads((study/'manifest.json').read_text())
    config,protocol=manifest['config'],manifest['protocol']
    for name,sha in manifest['file_sha256'].items():
        assert digest(ROOT/name)==sha,'Frozen file changed: '+name
    assert digest(study/'source.zip')==manifest['source_archive_sha256']
    header,episodes=read_run(study/'events.jsonl')
    assert header['config']==config and header['plan']==manifest['plan']
    assert len(episodes)==len(manifest['plan'])
    assert all(e['status'] in ['completed','error'] for e in episodes)
    keys=[(e['task_id'],e['seed'],e['variant']) for e in episodes]
    assert len(keys)==len(set(keys))==len(config['tasks'])*len(config['seeds'])*len(protocol['variants'])
    snapshots={name:Task.model_validate(value) for name,value in header['task_snapshots'].items()}
    assert snapshots=={name:get_task(name) for name in config['tasks']}
    controls=validate_all(list(snapshots.values()))
    assert not any(controls.values()),controls
    rows=[]
    original=base_audit.should_verify
    try:
        for episode in episodes:
            def route(policy,action,result,history,step,**kwargs):
                assert policy=='D'
                return decide(episode['variant'],action,result,history,step,
                    task_id=episode['task_id'],fault_seed=episode['seed'],
                    random_seed=protocol['random_control']['random_seed'],
                    random_rate=protocol['random_control']['probability'],**kwargs)
            base_audit.should_verify=route
            row=base_audit.audit_episode(episode,snapshots[episode['task_id']],config)
            row['variant']=episode['variant']
            for step in episode['trajectory']:
                if step['origin']=='agent':
                    expected=signals(dict(tool=step['tool'],confidence=step.get('action_confidence')),
                                     step['observed_result'],config['policy_config'])
                    assert expected==step['selection_signals'],'Signal diagnostic mismatch'
            rows.append(row)
    finally:
        base_audit.should_verify=original
    variants={}
    grouped={v:[e for e in episodes if e['variant']==v] for v in protocol['variants']}
    expected=len(config['tasks'])*len(config['seeds'])
    for variant,group in grouped.items():
        assert len(group)==expected
        folder=study/'variants'/variant
        folder.mkdir(parents=True,exist_ok=True)
        data=copy.deepcopy(header)
        data.update(run_id=manifest['run_id']+'_'+variant,ablation_variant=variant,
                    plan=[item for item in header['plan'] if item['variant']==variant])
        records=[dict(event='run_started',**{k:v for k,v in data.items() if k!='event'})]
        for episode in group:
            records.append(dict(event='episode_started',episode_id=episode['episode_id'],goal=episode.get('goal','')))
            records.extend(dict(event='step',episode_id=episode['episode_id'],step=step) for step in episode['trajectory'])
            records.append(dict(event='episode_finished',episode_id=episode['episode_id'],status=episode['status'],result=episode['result']))
        records.append(dict(event='run_finished'))
        log=folder/'events.jsonl'
        log.write_text(''.join(json.dumps(r)+'\n' for r in records),encoding='utf8')
        summary=write_report(log)['D']
        dashboard=folder/'dashboard.html'
        text=dashboard.read_text(encoding='utf8')
        text=text.replace('<body>','<body><p>Phase10 selection variant: '+html.escape(variant)+'. Internal policy code D is shared;this label defines the intervention.</p>',1)
        dashboard.write_text(text,encoding='utf8')
        task_values={}
        for episode in group:
            task_values.setdefault(episode['task_id'],[]).append(measurements(episode))
        variants[variant]=dict(summary=summary,marginal={m:interval(task_values,m) for m in ['success','verifier_tokens','total_tokens','seconds']})
    reference={(e['task_id'],e['seed']):e for e in grouped['D']}
    for variant,group in grouped.items():
        differences={}
        for episode in group:
            a,b=measurements(reference[episode['task_id'],episode['seed']]),measurements(episode)
            differences.setdefault(episode['task_id'],[]).append({m:b[m]-a[m] for m in a})
        variants[variant]['paired_minus_D']={m:interval(differences,m) for m in ['success','verifier_tokens','total_tokens','seconds']}
    overlaps=Counter('+'.join(name for name,value in step['selection_signals'].items() if value) or 'none'
                     for e in grouped['D'] for step in e['trajectory'] if step['origin']=='agent')
    telemetry=[]
    if (study/'requests.jsonl').exists():
        telemetry=[json.loads(line) for line in (study/'requests.jsonl').read_text().splitlines()]
    finished=[r for r in telemetry if r['event']=='request_finished']
    audit=dict(episodes=len(episodes),replayed_tool_events=sum(len(e['trajectory']) for e in episodes),
               reference_and_negative_controls=len(controls),runtime_errors=sum(e['status']=='error' for e in episodes),
               length_stops=sum(r['metadata'].get('finish_reason')=='length' for r in finished),
               context_warnings=sum(bool(r['metadata'].get('near_context_limit')) for r in finished),
               provider_request_errors=sum(r['event']=='request_error' for r in telemetry),
               D_signal_overlaps=dict(overlaps),frozen_hashes_verified=True)
    (study/'audit.json').write_text(json.dumps(audit,indent=2))
    (study/'summary.json').write_text(json.dumps(variants,indent=2))
    export=[{**row,'oracle_failures':json.dumps(row['oracle_failures']),'trigger_reasons':json.dumps(row['trigger_reasons'])} for row in rows]
    base_audit.write_csv(study/'episode_index.csv',export)
    ledgers=[]
    for episode,row in zip(episodes,rows):
        ledgers.append('Variant: '+episode['variant']+'\n\n'+base_audit.episode_ledger(episode,row))
    (study/'episode_review.md').write_text('# Phase10 episode evidence\n\n'+'\n\n'.join(ledgers),encoding='utf8')
    mode=protocol.get('mode','nonthinking')
    diagnostic=fixed_trace_diagnostic(mode)
    (study/'fixed_trace_random.json').write_text(json.dumps(diagnostic,indent=2))
    repeat=historical_control(grouped['D'],mode)
    (study/'historical_D_repeat.json').write_text(json.dumps(repeat,indent=2))
    lines=['# Phase10 selection-trigger ablations','',
        f'Fresh Qwen3:8b {mode} D control and four selector variants;all other settings remain fixed. '
        +protocol['primary_scope'],'',
        '| Variant | Pass / planned | Verifier tokens | Selected / original actions | Checks | Terminal errors | Verifier errors |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for variant,data in variants.items():
        s=data['summary']
        lines.append(f'| {variant} | {s["passed"]}/{expected} | {sum(s["verifier_usage"].values()):,} | {s["verify_triggered"]}/{s["steps"]} | {s["verifier_calls"]} | {s["errors"]} | {s["verifier_errors"]} |')
    lines+=['','| Variant minus fresh D | Success difference pp and95% interval | Verifier tokens per episode difference and95% interval |',
             '| --- | --- | --- |']
    for variant,data in variants.items():
        s,t=data['paired_minus_D']['success'],data['paired_minus_D']['verifier_tokens']
        lines.append(f'| {variant} | {100*s["estimate"]:+.1f} [{100*s["ci95"][0]:.1f},{100*s["ci95"][1]:.1f}] | {t["estimate"]:+.1f} [{t["ci95"][0]:.1f},{t["ci95"][1]:.1f}] |')
    lines+=['',f'Random probability is{protocol["random_control"]["selected_original_actions"]}/{protocol["random_control"]["original_actions"]}={protocol["random_control"]["probability"]:.6f},calibrated before this collection from frozen D. '
        'This matches an expected selection rate,not exact realized selections,calls or tokens. '
        'The fixed-trace diagnostic separately uses exactly K selection slots on identical frozen B trajectories;'
        'it measures corruption coverage only,not interactive success or equal token cost.','',
        'Intervals resample whole tasks2000 times at seed0,retaining all seeds and paired variants. '
        'Every planned episode,including errors,remains in the denominator. No noninferiority margin '
        'or equivalence claim is declared. Removing a trigger does not remove overlapping triggers '
        'or the verifier diagnostics. Fault exposure may diverge with actions even under aligned seeds. '
        'These are known development tasks;no held-out claim is made.','',json.dumps(audit,indent=2)]
    if diagnostic['available']:
        lines+=['',f'On fixed B traces,D covers{diagnostic["D_covered"]} injected observations;uniform exactly-K selection expects{diagnostic["exact_K_random_expected_covered"]:.2f},using{diagnostic["total_selected_slots"]} slots in either selector. '
                'Uncorrupted actions may still require verification for workflow safety.']
    if repeat['available']:
        lines+=['',f'Fresh D passes{repeat["fresh_passed"]}/{len(repeat["pairs"])} versus historical D{repeat["historical_passed"]}/{len(repeat["pairs"])} on matched cases;'
                f'{repeat["agreeing_outcomes"]} outcomes agree.Historical cases remain separate repeat-variability evidence.']
    (study/'phase10_report.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    names=list(variants)
    fig,axes=plt.subplots(1,2,figsize=(11,4.5))
    for ax,metric,label,scale in [(axes[0],'success','Oracle success (%)',100),(axes[1],'verifier_tokens','Verifier tokens per planned episode',1)]:
        values=[variants[v]['marginal'][metric] for v in names]
        means=[x['estimate']*scale for x in values]
        errors=[[max(0,(x['estimate']-x['ci95'][0])*scale) for x in values],
                [max(0,(x['ci95'][1]-x['estimate'])*scale) for x in values]]
        ax.bar(range(len(names)),means,yerr=errors,capsize=3,color=['black']+['0.6']*4)
        ax.set_xticks(range(len(names)),names,rotation=25,ha='right')
        ax.set_ylabel(label)
    axes[0].set_ylim(0,100)
    axes[1].set_ylim(bottom=0)
    fig.tight_layout()
    fig.savefig(study/'ablation_results.png',dpi=200)
    fig.savefig(study/'ablation_results.svg',metadata={'Date':None})
    plt.close(fig)
    if manifest['scripted_smoke']:
        (study/'analysis_complete.json').write_text(json.dumps(dict(scripted_smoke=True,audit=audit),indent=2))
        print('Offline ablation smoke audited:',study,flush=True)
        return
    release=ROOT/'results'/protocol.get('release_name','phase10_trigger_ablations_v1')
    release.mkdir(exist_ok=False)
    for name in ['phase10_report.md','audit.json','summary.json','episode_index.csv','episode_review.md','fixed_trace_random.json','historical_D_repeat.json','ablation_results.png','ablation_results.svg','manifest.json']:
        shutil.copy2(study/name,release/name)
    for variant in variants:
        target=release/variant
        target.mkdir()
        for name in ['dashboard.html','summary.json','paired.json']:
            shutil.copy2(study/'variants'/variant/name,target/name)
    index=['<!doctype html><meta charset="utf-8"><title>Phase10 ablations</title><h1>Phase10 selection ablations</h1>']
    index += [f'<p><a href="{v}/dashboard.html">{html.escape(v)} scenario dashboard</a></p>' for v in variants]
    (release/'dashboard.html').write_text('\n'.join(index),encoding='utf8')
    with ZipFile(release/'frozen_ablations.zip','w',ZIP_DEFLATED) as archive:
        for path in study.rglob('*'):
            if path.is_file():
                archive.write(path,path.relative_to(study))
    with ZipFile(release/'frozen_ablations.zip') as archive:
        assert archive.testzip() is None
    hashes={p.relative_to(release).as_posix():digest(p) for p in release.rglob('*') if p.is_file()}
    (release/'SHA256.json').write_text(json.dumps(hashes,indent=2))
    (study/'analysis_complete.json').write_text(json.dumps(dict(release=str(release),sha256=hashes,audit=audit),indent=2))
    (study/'status.json').write_text(json.dumps(dict(state='complete',episodes=len(episodes))))
    print('PHASE10 FROZEN RELEASE',release,flush=True)


if __name__=='__main__':
    analyze(Path(sys.argv[1]))
