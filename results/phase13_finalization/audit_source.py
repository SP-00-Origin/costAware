"""Phase13 descriptive failure taxonomy and evidence inventory,without new inference."""
from collections import Counter
import csv
import json
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiments.collect_frozen_modes import digest
from src.evaluation.analysis import read_run


def main():
    release=ROOT/'results/phase13_finalization'
    release.mkdir(exist_ok=True)
    inventory=[]
    rows=[]
    failures={}
    for label in ['qwen_mode_baselines_v1','nemotron-3-nano_4b_mode_baselines_v1']:
        folder=ROOT/'results'/label
        for name,expected in json.loads((folder/'SHA256.json').read_text()).items():
            assert digest(folder/name)==expected
        manifest=json.loads((folder/'manifest.json').read_text())
        model=manifest['configs']['nonthinking']['model']
        for mode,collection in manifest['collections'].items():
            path=Path(collection['path'])/'events.jsonl'
            header,episodes=read_run(path)
            assert len(episodes)==240
            inventory.append(dict(model=model,mode=mode,run=header['run_id'],planned=240,log_sha256=digest(path)))
            groups={}
            for episode in episodes:
                result=episode['result']
                categories=[]
                if episode['status']=='error':
                    categories.append('runtime_or_provider_error')
                else:
                    for name,value in result['oracle_diff'].items():
                        if not value['pass']:
                            if name.startswith('order[') or name.startswith('order_state:'):
                                categories.append('required_order_state')
                            else:
                                categories.append(name)
                row=dict(model=model,mode=mode,policy=episode['policy'],task=episode['task_id'],seed=episode['seed'],
                    status=episode['status'],passed=bool(result.get('oracle_pass',False)) and episode['status']=='completed',
                    categories=sorted(set(categories)),stop=result.get('done_reason'),
                    invalid_calls=sum(bool(s.get('invalid_call')) for s in episode['trajectory']))
                rows.append(row)
                groups.setdefault(episode['policy'],Counter()).update(row['categories'])
            failures[model+'/'+mode]={p:dict(c) for p,c in groups.items()}
    assert len(rows)==960
    (release/'failure_taxonomy.json').write_text(json.dumps(dict(categories=failures,episodes=rows,
        interpretation='Nonexclusive final-requirement categories and explicit runtime errors;not causal blame labels for individual policy/verifier decisions.'),indent=2))
    with (release/'episode_failures.csv').open('w',newline='',encoding='utf8') as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows([dict(r,categories=';'.join(r['categories'])) for r in rows])
    tasks=[json.loads(line) for line in (ROOT/'tasks/tasks.jsonl').read_text().splitlines()]
    task_rows=[]
    for task in tasks:
        state=task['initial_state']
        task_rows.append(dict(id=task['id'],tier=task['tier'],family=task['family'],goal=task['goal'],
            reference_steps=len(task['reference_solution']),vendors=len(state['vendors']),quotes=len(state['quotes']),
            allocated_budget=sum(b['allocated'] for b in state['budgets']),
            negative_controls=len(task.get('negatives',[]))))
    (release/'task_inventory.json').write_text(json.dumps(task_rows,indent=2))
    (release/'evidence_inventory.json').write_text(json.dumps(inventory,indent=2))
    shutil.copy2(ROOT/'output/phase13_hardware.json',release/'hardware.json')
    shutil.copy2(ROOT/'experiments/final_audit.py',release/'audit_source.py')
    print('Audited960 episodes;failure categories and20-task inventory saved.')


if __name__=='__main__':
    main()
