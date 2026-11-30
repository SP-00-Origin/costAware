"""Offline full-flow and clustered-statistics checks for the ablation study."""
import json
from pathlib import Path
import subprocess
import sys

from experiments.analyze_trigger_ablations import interval
from src.evaluation.analysis import read_run


def test_task_cluster_interval_preserves_three_correlated_seeds():
    assert interval({'A':[{'success':-1}]*3,'B':[{'success':1}]*3},'success') == dict(estimate=0,ci95=[-1,1])
    assert interval({'A':[{'success':0}]*3,'B':[{'success':0}]*3},'success') == dict(estimate=0,ci95=[0,0])


def test_all_variants_survive_collection_audit_and_artifact_generation_without_api():
    root=Path(__file__).resolve().parents[1]
    result=subprocess.run([sys.executable,'experiments/run_trigger_ablations.py','--scripted-smoke'],
                          cwd=root,capture_output=True,text=True)
    assert result.returncode==0,result.stdout+'\n'+result.stderr
    study=Path((root/'output/phase10_smoke_path.txt').read_text())
    header,episodes=read_run(study/'events.jsonl')
    assert len(episodes)==10 and all(e['status']=='completed' and e['result']['oracle_pass'] for e in episodes)
    assert {e['variant'] for e in episodes}==set(header['ablation_protocol']['variants'])
    audit=json.loads((study/'audit.json').read_text())
    assert audit['episodes']==10 and audit['frozen_hashes_verified']
    assert audit['reference_and_negative_controls']==2
    assert (study/'analysis_complete.json').exists()
    assert (study/'ablation_results.png').stat().st_size>1000
    assert not (study/'requests.jsonl').exists()


def test_balanced_modes_collect_sequentially_and_resume_without_replacing_outcomes():
    root=Path(__file__).resolve().parents[1]
    command=[sys.executable,'experiments/run_balanced_ablation_pilot.py','--scripted-smoke']
    result=subprocess.run(command,cwd=root,capture_output=True,text=True)
    assert result.returncode==0,result.stdout+'\n'+result.stderr
    study=Path((root/'output/phase10_balanced_path.txt').read_text())
    logs={mode:(study/mode/'events.jsonl').read_bytes() for mode in ['nonthinking','thinking']}
    assert json.loads((study/'analysis_complete.json').read_text())['episodes']==20
    rows=json.loads((study/'comparison.json').read_text())
    assert len(rows)==10 and all(r['planned']==2 for r in rows)
    result=subprocess.run(command+['--resume',str(study)],cwd=root,capture_output=True,text=True)
    assert result.returncode==0,result.stdout+'\n'+result.stderr
    assert all((study/mode/'events.jsonl').read_bytes()==data for mode,data in logs.items())
