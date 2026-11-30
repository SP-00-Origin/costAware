"""Audit the two complete frozen collections and publish their comparison bundle."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from random import Random
import shutil
import sys
from zipfile import ZipFile, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiments.audit_phase8 import main as audit_collection
from experiments.collect_frozen_modes import configs_match, digest
from src.evaluation.analysis import read_run


def percentile(values, fraction):
    values=sorted(values)
    position=(len(values)-1)*fraction
    low=int(position)
    high=min(low+1,len(values)-1)
    return values[low]+(values[high]-values[low])*(position-low)


def measurements(episode):
    result=episode['result']
    agent=result.get('agent_usage',{})
    verifier=result.get('verifier_usage',{})
    return dict(success=float(episode['status']=='completed' and bool(result.get('oracle_pass'))),
                verifier_tokens=sum(verifier.values()), total_tokens=sum(agent.values())+sum(verifier.values()),
                seconds=result.get('wall_time_s',0))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study',type=Path)
    args=parser.parse_args()
    study=args.study.resolve()
    manifest=json.loads((study/'manifest.json').read_text())
    assert all(c['status']=='complete' for c in manifest['collections'].values())
    for name,sha in manifest['file_sha256'].items():
        assert digest(ROOT/name)==sha, 'Frozen file changed: '+name
    assert digest(study/'source.zip')==manifest['source_archive_sha256']
    configs_match(manifest['configs']['nonthinking'],manifest['configs']['thinking'])
    collections={}
    for mode,collection in manifest['collections'].items():
        folder=Path(collection['path'])
        config=folder/'config.json'
        freeze=json.loads((folder/'freeze.json').read_text())
        assert digest(config)==freeze['effective_config_sha256']
        audit_collection(folder/'events.jsonl',config)
        header,episodes=read_run(folder/'events.jsonl')
        assert len(episodes)==240 and all(e['status'] in ['completed','error'] for e in episodes)
        collections[mode]=dict(header=header,episodes=episodes,summary=json.loads((folder/'summary.json').read_text()))
    first,second=collections['nonthinking'],collections['thinking']
    assert first['header']['runtime']==second['header']['runtime']
    assert first['header']['task_snapshots']==second['header']['task_snapshots']
    indices={}
    for mode,collection in collections.items():
        index={}
        for episode in collection['episodes']:
            key=episode['task_id'],episode['seed'],episode['policy']
            assert key not in index
            index[key]=episode
        indices[mode]=index
    assert indices['nonthinking'].keys()==indices['thinking'].keys()
    tasks=manifest['configs']['thinking']['tasks']
    seeds=manifest['configs']['thinking']['seeds']
    random=Random(0)
    draws=[random.choices(tasks,k=len(tasks)) for _ in range(2000)]
    differences={}
    for policy in 'ABCD':
        task_values={}
        for task in tasks:
            values=[]
            for seed in seeds:
                key=task,seed,policy
                a=measurements(indices['nonthinking'][key])
                b=measurements(indices['thinking'][key])
                values.append({name:b[name]-a[name] for name in a})
            task_values[task]=values
        differences[policy]={}
        for metric in ['success','verifier_tokens','total_tokens','seconds']:
            estimate=sum(v[metric] for values in task_values.values() for v in values)/60
            samples=[]
            for draw in draws:
                samples.append(sum(v[metric] for task in draw for v in task_values[task])/60)
            differences[policy][metric]=dict(estimate=estimate,ci95=[percentile(samples,.025),percentile(samples,.975)])
    requests=[json.loads(line) for line in (study/'requests.jsonl').read_text().splitlines()]
    telemetry={}
    for mode in ['nonthinking','thinking']:
        calls=[r for r in requests if r['mode']==mode]
        finished=[r for r in calls if r['event']=='request_finished']
        telemetry[mode]=dict(finished_requests=len(finished),request_errors=sum(r['event']=='request_error' for r in calls),
            length_stops=sum(r['metadata'].get('finish_reason')=='length' for r in finished),
            near_context_requests=sum(bool(r['metadata'].get('near_context_limit')) for r in finished),
            repeated_administrative_attempts=sorted({r['episode_id'] for r in calls if r['attempt']>1}))
    model=manifest['configs']['thinking']['model']
    lines=[f'# {model} matched thinking and nonthinking baselines','',
        'Protocol model_comparison_v1 was frozen before collection. Both modes use8192 context,4096 generated tokens per request for each role,30 original actions and600-second request timeouts. '
        'Each mode contains20 tasks, policiesA-D and fault seeds7/12/23 at probability0.25:240 planned episodes. '
        f'The same {model} checkpoint serves both roles. These known development benchmark tasks are not held out.','',
        '| Mode | Policy | Pass /60 | Verifier tokens | Total tokens | Verifier calls | Runtime errors | Verifier errors |',
        '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for mode,collection in collections.items():
        for policy in 'ABCD':
            row=collection['summary'][policy]
            verifier=sum(row['verifier_usage'].values())
            total=verifier+sum(row['agent_usage'].values())
            lines.append(f'| {mode} | {policy} | {row["passed"]}/60 | {verifier:,} | {total:,} | {row["verifier_calls"]} | {row["errors"]} | {row["verifier_errors"]} |')
    lines+=['','## Adaptive cost and reliability','']
    for mode,collection in collections.items():
        summary=collection['summary']
        b,d=summary['B'],summary['D']
        bt,dt=sum(b['verifier_usage'].values()),sum(d['verifier_usage'].values())
        saving=1-dt/bt if bt else None
        lines.append(f'{mode}: D used{dt:,} verifier tokens versus B{bt:,}, a{saving:.1%} reduction. '
            f'Passes were D{d["passed"]}/60 and B{b["passed"]}/60. '
            'The per-mode audit supplies task-cluster uncertainty and comparisons with periodic C. A cost reduction is not evidence of equivalent reliability.')
        lines.append('')
    lines+=['## Paired thinking minus nonthinking differences','',
        '| Policy | Success difference pp and95% interval | Verifier tokens per episode difference | Total tokens per episode difference |',
        '| --- | --- | ---: | ---: |']
    for policy,metrics in differences.items():
        s=metrics['success']
        lines.append(f'| {policy} | {100*s["estimate"]:.1f} [{100*s["ci95"][0]:.1f},{100*s["ci95"][1]:.1f}] | {metrics["verifier_tokens"]["estimate"]:.1f} | {metrics["total_tokens"]["estimate"]:.1f} |')
    lines+=['','All intervals resample whole tasks2000 times, retaining all seeds and paired conditions, with resampling seed0. '
        'No noninferiority margin was declared; an interval containing zero does not establish equivalence. '
        'The original Phase8 baseline used smaller output caps and remains a separate historical collection.','',
        '## Execution and limits','',json.dumps(telemetry,indent=2),'',
        'Preserve all ordinary failures, runtime errors, verifier errors and generation-limit outcomes. '
        'The oracle judges true final state; a verifier warning or finish claim is not proof of success. '
        'Reported tokens include repeated input histories and generated reasoning. Failed requests can have unknown usage. '
        'Any administrative partial attempts are retained in raw_episodes and request telemetry and must be disclosed separately from primary completed outcomes. '
        'Local energy and monetary costs were not measured. Fixed execution order, inference repeat variability and this single task domain limit claims.']
    comparison=dict(protocol_sha256=manifest['protocol_sha256'],study=str(study),
                    run_ids={m:c['run_id'] for m,c in manifest['collections'].items()},
                    paired_thinking_minus_nonthinking=differences,telemetry=telemetry)
    (study/'comparison.json').write_text(json.dumps(comparison,indent=2),encoding='utf8')
    (study/'comparison_report.md').write_text('\n'.join(lines),encoding='utf8')
    label='qwen' if model=='qwen3:8b' else re.sub(r'[^A-Za-z0-9_.-]+','_',model)
    release=ROOT/'results'/(label+'_mode_baselines_v1')
    if release.exists():
        raise ValueError('Release already exists; do not overwrite a frozen release')
    release.mkdir(parents=True)
    for mode,collection in manifest['collections'].items():
        target=release/mode
        target.mkdir()
        for name in ['summary.json','paired.json','audit.json','episode_index.csv','episode_review.md','collection_report.md','dashboard.html']:
            path=Path(collection['path'])/name
            if path.exists():
                shutil.copy2(path,target/name)
    for name in ['protocol.json','readiness.json','manifest.json','comparison.json','comparison_report.md']:
        shutil.copy2(study/name,release/name)
    (release/'dashboard.html').write_text('<!doctype html><html><meta charset="utf-8"><title>Matched mode baselines v1</title><h1>Matched mode baselines</h1><p>240 episodes per mode under the frozen shared resource settings.</p><p><a href="nonthinking/dashboard.html">Non-thinking baseline</a></p><p><a href="thinking/dashboard.html">Thinking baseline</a></p></html>',encoding='utf8')
    bundle=release/'frozen_baselines.zip'
    with ZipFile(bundle,'w',ZIP_DEFLATED) as archive:
        for path in study.rglob('*'):
            if path.is_file():
                archive.write(path,'study/'+path.relative_to(study).as_posix())
        for mode,collection in manifest['collections'].items():
            for path in Path(collection['path']).iterdir():
                if path.is_file():
                    archive.write(path,'collections/'+mode+'/'+path.name)
    with ZipFile(bundle) as archive:
        assert archive.testzip() is None
    hashes={p.relative_to(release).as_posix():digest(p) for p in release.rglob('*') if p.is_file()}
    (release/'SHA256.json').write_text(json.dumps(hashes,indent=2),encoding='utf8')
    (study/'analysis_complete.json').write_text(json.dumps(dict(release=str(release),bundle_sha256=digest(bundle)),indent=2),encoding='utf8')
    print('\n'.join(lines[:18]))
    print('FROZEN RELEASE '+str(release),flush=True)


if __name__=='__main__':
    main()
