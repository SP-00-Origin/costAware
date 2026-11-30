"""Compare two complete checkpoint studies under protocol model_comparison_v1."""
import argparse
import copy
import csv
import hashlib
import json
from pathlib import Path
from random import Random
import shutil
import sys

sys.path.insert(0,str(Path.cwd()))

from experiments.analyze_frozen_modes import measurements, percentile
from src.evaluation.analysis import read_run


def paired_interval(task_rows, metric):
    tasks = sorted(task_rows)
    values = [row[metric] for task in tasks for row in task_rows[task]]
    estimate = sum(values)/len(values)
    rng = Random(0)
    samples = []
    for _ in range(2000):
        draw = rng.choices(tasks, k=len(tasks))
        rows = [row[metric] for task in draw for row in task_rows[task]]
        samples.append(sum(rows)/len(rows))
    return dict(estimate=estimate, ci95=[percentile(samples,.025),percentile(samples,.975)])


def index_episodes(episodes):
    index = {}
    for episode in episodes:
        key = episode['task_id'],episode['seed'],episode['policy']
        if key in index or episode['status'] not in ['completed','error']:
            raise ValueError('Duplicate or unfinished episode')
        index[key] = episode
    if len(index)!=240:
        raise ValueError('Expected240 episodes')
    return index


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    folders = dict(reference=args.reference,candidate=args.candidate)
    manifests = {k:json.loads((p/'manifest.json').read_text()) for k,p in folders.items()}
    analyses = {k:json.loads((p/'analysis_complete.json').read_text()) for k,p in folders.items()}
    a,b = manifests['reference'],manifests['candidate']
    assert a['protocol_sha256']==b['protocol_sha256']
    assert a['file_sha256']==b['file_sha256'], 'Frozen source/config differs'
    assert a['backend']==b['backend']
    for mode in ['nonthinking','thinking']:
        left,right = copy.deepcopy(a['configs'][mode]),copy.deepcopy(b['configs'][mode])
        for config in [left,right]:
            config.pop('model')
            config.pop('verifier_model')
        assert left==right, 'Non-model setting differs'
    models = {k:m['configs']['nonthinking']['model'] for k,m in manifests.items()}
    result = dict(reference=models['reference'],candidate=models['candidate'],
                  protocol_sha256=a['protocol_sha256'], paired_candidate_minus_reference={})
    table = []
    case_rows = []
    for mode in ['nonthinking','thinking']:
        data = {}
        headers = {}
        for side,manifest in manifests.items():
            path = Path(manifest['collections'][mode]['path'])/'events.jsonl'
            headers[side],episodes = read_run(path)
            data[side] = index_episodes(episodes)
        assert headers['reference']['task_snapshots']==headers['candidate']['task_snapshots']
        assert data['reference'].keys()==data['candidate'].keys()
        left,right = copy.deepcopy(headers['reference']['runtime']),copy.deepcopy(headers['candidate']['runtime'])
        for runtime in [left,right]:
            runtime.pop('agent_model')
            runtime.pop('verifier_model')
        assert left==right, 'Runtime/dataset/source differs'
        result['paired_candidate_minus_reference'][mode] = {}
        for policy in 'ABCD':
            differences = {}
            totals = {side:{metric:0 for metric in ['success','verifier_tokens','total_tokens','seconds']} for side in data}
            for key in sorted(data['reference']):
                task,seed,code = key
                if code!=policy:
                    continue
                values = {side:measurements(index[key]) for side,index in data.items()}
                for side in data:
                    for metric in totals[side]:
                        totals[side][metric] += values[side][metric]
                differences.setdefault(task,[]).append({metric:values['candidate'][metric]-values['reference'][metric]
                                                       for metric in totals['reference']})
                row = dict(mode=mode,task=task,seed=seed,policy=policy)
                for side,index in data.items():
                    row[side+'_pass'] = int(values[side]['success'])
                    row[side+'_failed_requirements'] = json.dumps([k for k,v in index[key]['result'].get('oracle_diff',{}).items() if not v['pass']])
                case_rows.append(row)
            result['paired_candidate_minus_reference'][mode][policy] = {
                metric:paired_interval(differences,metric) for metric in totals['reference']}
            for side in data:
                table.append(dict(mode=mode,model=models[side],policy=policy,**totals[side]))
    output = args.output
    output.mkdir(parents=True,exist_ok=False)
    result['totals'] = table
    (output/'comparison.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    with (output/'case_comparison.csv').open('w',newline='',encoding='utf8') as out:
        writer = csv.DictWriter(out,fieldnames=list(case_rows[0]))
        writer.writeheader()
        writer.writerows(case_rows)
    lines = ['# Frozen checkpoint comparison','',
             '| Mode | Checkpoint | Policy | Pass /60 | Verifier tokens | Total tokens | Mean seconds |',
             '| --- | --- | --- | ---: | ---: | ---: | ---: |']
    for row in table:
        lines.append(f'| {row["mode"]} | {row["model"]} | {row["policy"]} | {int(row["success"])}/60 | {row["verifier_tokens"]:,} | {row["total_tokens"]:,} | {row["seconds"]/60:.1f} |')
    lines += ['',f'Paired changes below are {models["candidate"]} minus {models["reference"]}.','',
              '| Mode | Policy | Success change pp | Task-cluster95% interval pp | Verifier tokens per episode change |',
              '| --- | --- | ---: | --- | ---: |']
    for mode,policies in result['paired_candidate_minus_reference'].items():
        for policy,metrics in policies.items():
            s=metrics['success']
            lines.append(f'| {mode} | {policy} | {100*s["estimate"]:+.1f} | [{100*s["ci95"][0]:.1f},{100*s["ci95"][1]:.1f}] | {metrics["verifier_tokens"]["estimate"]:+.1f} |')
    lines += ['', 'The resource settings,task snapshots,source hashes and backend version match. '
              'All60 planned cases per policy/mode remain in each denominator,including runtime errors. '
              'Intervals resample whole tasks2000 times at seed0,retaining all three fault seeds and pairing checkpoints. '
              'No noninferiority margin was declared;an interval spanning zero does not establish equivalence.','',
              'These are comparisons of deployments,not isolated effects of model family or parameter count. '
              'The checkpoints differ in size,architecture,native templates/defaults and tokenization. '
              'Token counts are resource proxies,not measured energy,FLOPs or monetary cost. '
              'Inference timing is sequential and affected by caching,hardware activity and thermal conditions. '
              'Qwen had recorded administrative cooling pauses and a concurrent model download;partial attempts '
              'remain in its raw telemetry. Review the separate per-mode reports for error/cap/context counts. '
              'The20 benchmark tasks were already examined during development;they are not held out.','',
              'Granite readiness failed and is reported separately in results/granite_compatibility. '
              'Its four readiness failures are not pooled into this baseline comparison.']
    (output/'comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    provenance = dict(studies={k:str(p) for k,p in folders.items()},analyses=analyses,
                      models={k:m['model'] for k,m in manifests.items()})
    (output/'provenance.json').write_text(json.dumps(provenance,indent=2),encoding='utf8')
    shutil.copy2(Path(__file__),output/'analysis_source.py')
    hashes = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in output.iterdir() if p.is_file()}
    (output/'SHA256.json').write_text(json.dumps(hashes,indent=2))
    (args.candidate/'cross_model_comparison_complete.json').write_text(json.dumps(dict(release=str(output),sha256=hashes),indent=2))
    print('Cross-model comparison saved:',output,flush=True)


if __name__=='__main__':
    main()
