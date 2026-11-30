"""Validate durable case collection without model requests."""
import copy
import json

import pytest

from experiments.collect_frozen_modes import make_plan, configs_match, combine_finished_case
from experiments.run_experiment import load_config, run_batch
from src.evaluation.analysis import read_run


def test_mode_profiles_match_and_grid_is_fixed():
    from pathlib import Path
    first=load_config(Path('experiments/configs/phase9_qwen_nonthinking_v1.json'))
    second=load_config(Path('experiments/configs/phase9_qwen_thinking_v1.json'))
    configs_match(first,second)
    plan=make_plan(first)
    assert len(plan)==240
    assert len({(r['task_id'],r['seed'],r['policy']) for r in plan})==240
    assert plan[0]['trial']==1 and plan[4]['trial']==2 and plan[8]['trial']==3
    changed=copy.deepcopy(second)
    changed['model_options']['agent_max_tokens']=6144
    with pytest.raises(ValueError):
        configs_match(first,changed)


def test_finished_case_is_not_replaced_and_repeated_merge_is_safe(tmp_path):
    config=dict(provider='scripted',model='scripted-reference',verifier_model='scripted-verifier',
        phase=9,tasks=['T03'],policies=['A'],seeds=[7],fault_rate=0,max_steps=30,
        model_options={},policy_config={'interval':3,'confidence_threshold':0.6},vendor_rule='qualified')
    raw=run_batch(config,tmp_path/'raw','raw-run')
    header,_=read_run(raw)
    header['run_id']='primary'
    primary=tmp_path/'events.jsonl'
    primary.write_text(json.dumps(header)+'\n',encoding='utf8')
    item=header['plan'][0]
    assert combine_finished_case(primary,raw,item)
    before=primary.read_bytes()
    assert not combine_finished_case(primary,raw,item)
    assert before==primary.read_bytes()
    _,episodes=read_run(primary)
    assert len(episodes)==1 and episodes[0]['result']['oracle_pass']


def test_unfinished_raw_case_is_not_promoted(tmp_path):
    header=dict(event='run_started',schema_version=1,run_id='raw',config={},runtime={},
        task_snapshots={},plan=[dict(episode_id='episode-0001',task_id='T03',policy='A',seed=7,trial=1)])
    raw=tmp_path/'raw.jsonl'
    primary=tmp_path/'events.jsonl'
    raw.write_text(json.dumps(header)+'\n',encoding='utf8')
    primary.write_text(json.dumps(header)+'\n',encoding='utf8')
    with pytest.raises(ValueError):
        combine_finished_case(primary,raw,header['plan'][0])
