"""Run the same balanced task panel sequentially in both thinking modes."""
import argparse
import html
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiments.collect_frozen_modes import api,digest


def save(path,data):
    temporary=path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data,indent=2),encoding='utf8')
    temporary.replace(path)


def publish(study,manifest):
    rows=[]
    for mode in manifest['protocol']['modes']:
        child=study/mode
        summary=json.loads((child/'summary.json').read_text())
        for variant,data in summary.items():
            s=data['summary']
            rows.append(dict(mode=mode,variant=variant,passed=s['passed'],planned=s['planned'],
                verifier_tokens=sum(s['verifier_usage'].values()),
                total_tokens=data['marginal']['total_tokens']['estimate']*s['planned'],
                errors=s['errors'],verifier_errors=s['verifier_errors']))
    save(study/'comparison.json',rows)
    lines=['# Balanced Phase10 pilot','',
        'The same two easy and two difficult development tasks were run in both modes. '
        'Each variant/mode has four episodes and one fault seed. '
        'This is an exploratory pilot,not the full ablation or held-out validation.','',
        '| Mode | Variant | Pass / planned | Verifier tokens | Total tokens | Runtime errors |',
        '| --- | --- | ---: | ---: | ---: | ---: |']
    for row in rows:
        lines.append(f'| {row["mode"]} | {row["variant"]} | {row["passed"]}/{row["planned"]} | '
            f'{row["verifier_tokens"]:,} | {row["total_tokens"]:,.0f} | {row["errors"]} |')
    lines+=['','The modes run sequentially. Agent and verifier thinking change together;'
        'this pilot does not isolate which role causes a difference. All other settings are fixed. '
        'Random selection matches the mode-specific frozen D expected selection rate,not exact tokens. '
        'Overlapping triggers remain active when one trigger is removed. '
        'Report actual selections,errors and token costs alongside passes;do not infer equal reliability.','',
        'Each cohort release contains the full replay audit,per-episode evidence,variant dashboards,'
        'paired differences and frozen source/raw logs. The original full-grid design remains unexecuted.']
    (study/'pilot_report.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    if manifest['scripted_smoke']:
        save(study/'analysis_complete.json',dict(scripted_smoke=True,episodes=sum(r['planned'] for r in rows)))
        return
    release=ROOT/'results/phase10_balanced_pilot_v1'
    release.mkdir(exist_ok=False)
    for name in ['comparison.json','pilot_report.md','manifest.json']:
        shutil.copy2(study/name,release/name)
    links=['<!doctype html><meta charset="utf-8"><title>Balanced Phase10 pilot</title>',
           '<h1>Balanced Phase10 pilot:40 episodes</h1><p>Four development tasks;one seed;exploratory results.</p>']
    for mode in manifest['protocol']['modes']:
        links.append(f'<p><a href="../phase10_balanced_{mode}_pilot_v1/dashboard.html">{html.escape(mode)} scenarios</a></p>')
    links.append('<p><a href="pilot_report.md">Comparison report</a></p>')
    (release/'dashboard.html').write_text('\n'.join(links),encoding='utf8')
    hashes={p.name:digest(p) for p in release.iterdir() if p.is_file()}
    save(release/'SHA256.json',hashes)
    save(study/'analysis_complete.json',dict(release=str(release),sha256=hashes,episodes=40))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume',type=Path)
    parser.add_argument('--scripted-smoke',action='store_true')
    parser.add_argument('--stop-server-pid',type=int)
    args=parser.parse_args()
    path=ROOT/'experiments/protocols/phase10_balanced_pilot_v1.json'
    protocol=json.loads(path.read_text())
    assert len(protocol['easy'])==len(protocol['hard'])==2
    assert set(protocol['easy']).isdisjoint(protocol['hard'])
    assert set(protocol['tasks'])==set(protocol['easy']+protocol['hard'])
    if args.resume:
        study=args.resume.resolve()
        manifest=json.loads((study/'manifest.json').read_text())
        assert manifest['protocol']==protocol and manifest['scripted_smoke']==args.scripted_smoke
    else:
        study=ROOT/'output'/('phase10_balanced_smoke_' if args.scripted_smoke else 'phase10_balanced_pilot_')
        study=study.with_name(study.name+uuid4().hex)
        study.mkdir()
        names=['experiments/run_balanced_ablation_pilot.py',str(path.relative_to(ROOT))]
        for cohort in protocol['cohort_protocols'].values():
            data=json.loads((ROOT/cohort).read_text())
            config=json.loads((ROOT/data['base_config']).read_text())
            assert config['tasks']==protocol['tasks'] and config['seeds']==protocol['seeds']
            names.extend([cohort,data['base_config']])
        manifest=dict(protocol=protocol,scripted_smoke=args.scripted_smoke,
                      file_sha256={n:digest(ROOT/n) for n in names})
        save(study/'manifest.json',manifest)
    (ROOT/'output/phase10_balanced_path.txt').write_text(str(study))
    print('BALANCED PHASE10 STUDY '+str(study),flush=True)
    try:
        for mode in protocol['modes']:
            for name,sha in manifest['file_sha256'].items():
                assert digest(ROOT/name)==sha,'Frozen file changed: '+name
            child=study/mode
            if (child/'analysis_complete.json').exists():
                marker=json.loads((child/'analysis_complete.json').read_text())
                if not args.scripted_smoke:
                    for name,sha in marker['sha256'].items():
                        assert digest(Path(marker['release'])/name)==sha
                continue
            save(study/'status.json',dict(state='running',mode=mode,child=str(child)))
            command=[sys.executable,'experiments/run_trigger_ablations.py','--protocol',protocol['cohort_protocols'][mode]]
            command+=['--resume' if (child/'manifest.json').exists() else '--study-output',str(child)]
            if args.scripted_smoke:
                command.append('--scripted-smoke')
            subprocess.run(command,cwd=ROOT,check=True)
            assert (child/'analysis_complete.json').exists()
        if not (study/'analysis_complete.json').exists():
            publish(study,manifest)
        save(study/'status.json',dict(state='complete',scripted_smoke=args.scripted_smoke))
    finally:
        if not args.scripted_smoke:
            api('generate',{'model':'qwen3:8b','keep_alive':0})
            assert not api('ps')['models']
            if args.stop_server_pid:
                command=f"$p=Get-Process -Id {args.stop_server_pid} -ErrorAction SilentlyContinue; if ($p -and $p.ProcessName -eq 'ollama') {{ Stop-Process -Id {args.stop_server_pid} -ErrorAction Stop }}"
                subprocess.run(['powershell','-NoProfile','-Command',command],check=True)
                time.sleep(2)
                with socket.socket() as connection:
                    assert connection.connect_ex(('127.0.0.1',11434))!=0
                save(study/'finalization.json',dict(model_unloaded=True,server_stopped=True,server_pid=args.stop_server_pid))


if __name__=='__main__':
    main()
