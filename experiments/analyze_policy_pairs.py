"""Report all D-vs-A/B/C pairs so support claims retain contrary results."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiments.analyze_frozen_modes import measurements
from experiments.compare_model_baselines import paired_interval
from src.evaluation.analysis import read_run


def main():
    output=ROOT/'results/phase9'
    rows=[]
    for label in ['qwen_mode_baselines_v1','nemotron-3-nano_4b_mode_baselines_v1']:
        manifest=json.loads((ROOT/'results'/label/'manifest.json').read_text())
        model=manifest['configs']['nonthinking']['model']
        for mode,collection in manifest['collections'].items():
            path=Path(collection['path'])/'events.jsonl'
            header,episodes=read_run(path)
            assert len(episodes)==240 and all(e['status'] in ['completed','error'] for e in episodes)
            index={(e['task_id'],e['seed'],e['policy']):e for e in episodes}
            assert len(index)==240
            for reference in 'ABC':
                tasks={}
                totals={p:{k:0 for k in ['success','verifier_tokens','total_tokens','seconds']} for p in ['D',reference]}
                for task in header['config']['tasks']:
                    for seed in header['config']['seeds']:
                        d=measurements(index[task,seed,'D'])
                        other=measurements(index[task,seed,reference])
                        tasks.setdefault(task,[]).append({k:d[k]-other[k] for k in d})
                        for policy,value in [('D',d),(reference,other)]:
                            for key in value:
                                totals[policy][key]+=value[key]
                stats={metric:paired_interval(tasks,metric) for metric in totals['D']}
                rows.append(dict(model=model,mode=mode,comparison='D minus '+reference,planned_pairs=60,
                    totals=totals,paired=stats,
                    verifier_token_saving=1-totals['D']['verifier_tokens']/totals[reference]['verifier_tokens']
                        if totals[reference]['verifier_tokens'] else None,
                    total_token_saving=1-totals['D']['total_tokens']/totals[reference]['total_tokens']))
    (output/'policy_pair_comparisons.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    lines=['# Support and limits of the Phase9 claims','',
        'These comparisons retain all models,modes and baselines. D-versus-B and D-versus-C '
        'were specified in model_comparison_v1. D-versus-A is included as a secondary comparison. '
        'Intervals resample20 whole tasks2000 times at seed0,keeping all three paired fault seeds. '
        'They are nominal95% intervals,not multiplicity-adjusted tests.','',
        '| Model | Mode | Pair | D / reference passes | Verifier token saving | Total token saving | Success difference pp [95% interval] |',
        '| --- | --- | --- | --- | ---: | ---: | --- |']
    for row in rows:
        reference=row['comparison'][-1]
        s=row['paired']['success']
        saving=row['verifier_token_saving']
        v='not applicable' if saving is None else f'{100*saving:.1f}%'
        lines.append(f'| {row["model"]} | {row["mode"]} | D vs {reference} | '
            f'{int(row["totals"]["D"]["success"])}/{int(row["totals"][reference]["success"])} | '
            f'{v} | {100*row["total_token_saving"]:.1f}% | '
            f'{100*s["estimate"]:+.1f} [{100*s["ci95"][0]:.1f},{100*s["ci95"][1]:.1f}] |')
    qwen=next(r for r in rows if r['model']=='qwen3:8b' and r['mode']=='thinking' and r['comparison']=='D minus B')
    periodic=next(r for r in rows if r['model']=='qwen3:8b' and r['mode']=='thinking' and r['comparison']=='D minus C')
    cost=qwen['paired']['verifier_tokens']
    gain=periodic['paired']['success']
    lines+=['','## What is supported','',
        'For Qwen thinking,D reduced verifier tokens59.3% and total LLM tokens30.7%,with51/60 '
        'observed passes against B53/60. The paired success difference is-3.3pp with an interval '
        'from-11.7 to+6.7pp. This supports a workload-saving tradeoff;it does not establish '
        'equivalent or noninferior reliability. The interval still permits a meaningful loss.','',
        f'The paired verifier-token difference is{cost["estimate"]:,.1f} per planned episode '
        f'with95% interval[{cost["ci95"][0]:,.1f},{cost["ci95"][1]:,.1f}]. '
        'Token savings should be distinguished from unmeasured electricity or monetary costs.','',
        f'Against periodic C in Qwen thinking,D passed51/60 versus42/60. The paired success '
        f'difference is{100*gain["estimate"]:.1f}pp with95% interval '
        f'[{100*gain["ci95"][0]:.1f},{100*gain["ci95"][1]:.1f}]pp. '
        'D used more verifier tokens but only0.5% more observed total LLM tokens. This is '
        'supporting evidence for the adaptive approach in this benchmark,not proof of equal '
        'cost or general superiority. Phase10 isolates the trigger contributions.','',
        'Nemotron non-thinking failed under every policy,and thinking success remained low. '
        'Those results limit any universal reliability claim. Neither known development tasks '
        'nor one collection per deployment establishes held-out generalization. No noninferiority '
        'margin was declared,and a confidence interval containing zero does not prove equality.']
    (output/'claim_support.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print(json.dumps(dict(qwen_thinking_D_vs_B_verifier_tokens=cost,
                         qwen_thinking_D_vs_C_success=gain),indent=2))


if __name__=='__main__':
    main()
