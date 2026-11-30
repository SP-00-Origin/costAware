"""Small pinned external pilot;never pool these adapted scores with native results."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import traceback
from uuid import uuid4
from zipfile import ZipFile,ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
SOURCE=ROOT/'output/tau2_v2_source'
os.environ['TAU2_DATA_DIR']=str(SOURCE/'data')
os.environ['LITELLM_LOCAL_MODEL_COST_MAP']='True'
from experiments.collect_frozen_modes import api,digest
from experiments.tau_adapter import LocalTransport,make_agent
from src.agent.ollama import local_model_metadata


def validate_protocol(protocol,tasks):
    chosen=[t for t in tasks if t.id in protocol['task_ids']]
    assert {t.id for t in chosen}==set(protocol['task_ids'])
    for task in chosen:
        assert [r.value for r in task.evaluation_criteria.reward_basis]==['DB']
        assert not task.evaluation_criteria.nl_assertions
        assert not task.evaluation_criteria.communicate_info
    return chosen


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline-check',action='store_true')
    parser.add_argument('--stop-server-pid',type=int)
    args=parser.parse_args()
    assert sys.version_info[:2]==(3,12),'Use the separate authorized Python3.12 clone'
    assert not __import__('site').ENABLE_USER_SITE,'Use python -s to isolate the cloned environment'
    protocol_path=ROOT/'experiments/protocols/phase11_tau_retail_pilot_v1.json'
    protocol=json.loads(protocol_path.read_text())
    commit=subprocess.run(['git','rev-parse','HEAD'],cwd=SOURCE,capture_output=True,text=True,check=True).stdout.strip()
    assert commit==protocol['commit']
    from loguru import logger
    logger.remove()
    logger.add(sys.stderr,level='ERROR')
    from tau2.domains.retail.environment import get_environment,get_tasks
    from tau2.user.user_simulator import UserSimulator
    from tau2.data_model.message import AssistantMessage,ToolCall,ToolMessage
    from tau2.orchestrator.orchestrator import Orchestrator
    from tau2.runner.simulation import run_simulation
    from tau2.runner.build import build_user
    from tau2.evaluator.evaluator import EvaluationType
    import tau2.user.user_simulator as user_module
    tasks=validate_protocol(protocol,get_tasks(None))
    if args.offline_check:
        from experiments.tau_adapter import langchain_messages
        converted=langchain_messages([AssistantMessage(role='assistant',tool_calls=[ToolCall(id='c1',name='get_order_details',arguments={'order_id':'x'})]),
                                     ToolMessage(role='tool',id='c1',content='observed')])
        assert converted[1].tool_call_id=='c1'
        for task in tasks:
            env=get_environment()
            assert env.get_tools() and env.get_policy()
            user=build_user('user_simulator',env,task,llm=protocol['model'])
            assert isinstance(user,UserSimulator)
            history=[]
            for i,action in enumerate(task.evaluation_criteria.actions):
                call=ToolCall(id=str(i),name=action.name,arguments=action.arguments)
                history.append(AssistantMessage(role='assistant',tool_calls=[call]))
                history.append(env.get_response(call))
            from tau2.evaluator.evaluator_env import EnvironmentEvaluator
            assert EnvironmentEvaluator.calculate_reward(get_environment,task,history).reward==1
            assert EnvironmentEvaluator.calculate_reward(get_environment,task,[]).reward==0
        print('OFFLINE TAU CONTRACT CHECK PASSED:official message/tool/data imports;two DB-only tasks;no model calls.')
        return
    assert not api('ps')['models'],'Unload other models before external pilot'
    model=local_model_metadata(protocol['model'])
    assert model['digest']==protocol['digest']
    study=ROOT/'output'/('phase11_tau_pilot_'+uuid4().hex)
    study.mkdir()
    (ROOT/'output/phase11_tau_path.txt').write_text(str(study))
    files=['experiments/tau_adapter.py','experiments/run_tau_pilot.py',str(protocol_path.relative_to(ROOT)),'tests/test_tau_boundary.py']
    file_hashes={name:digest(ROOT/name) for name in files}
    with (study/'external_source.zip').open('wb') as archive:
        subprocess.run(['git','archive','--format=zip','HEAD'],cwd=SOURCE,stdout=archive,check=True)
    with ZipFile(study/'adapter_source.zip','w',ZIP_DEFLATED) as archive:
        for name in files:
            archive.write(ROOT/name,name)
    packages={d.metadata['Name']:d.version for d in importlib.metadata.distributions()}
    manifest=dict(protocol=protocol,model=model,backend=api('version'),python=sys.version,
                  environment=str(sys.prefix),packages=packages,source_sha256=file_hashes,
                  external_source_sha256=digest(study/'external_source.zip'),
                  adapter_source_sha256=digest(study/'adapter_source.zip'),
                  task_sha256={t.id:hashlib.sha256(t.model_dump_json().encode()).hexdigest() for t in tasks})
    (study/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    (study/'tasks.json').write_text(json.dumps([t.model_dump(mode='json') for t in tasks],indent=2),encoding='utf8')
    print('EXTERNAL PILOT STUDY',study,flush=True)
    transport=LocalTransport(protocol['model_settings'],study/'requests.jsonl')
    original_user=user_module.generate
    user_module.generate=transport.generate
    rows=[]
    try:
        for task in tasks:
            for policy in protocol['policies']:
                for name,sha in file_hashes.items():
                    assert digest(ROOT/name)==sha,'Frozen adapter changed: '+name
                case=dict(task_id=task.id,policy=policy,seed=protocol['seed'])
                transport.case=case
                (study/'status.json').write_text(json.dumps(dict(state='running',completed=len(rows),case=case),indent=2))
                env=get_environment()
                agent=make_agent(transport,env.get_tools(),env.get_policy(),policy=='ON',study/'verdicts.jsonl')
                user=build_user('user_simulator',env,task,llm=protocol['model'])
                orch=Orchestrator(domain='retail',agent=agent,user=user,environment=env,task=task,
                    seed=protocol['seed'],max_steps=protocol['max_steps'],max_errors=protocol['max_errors'],
                    timeout=protocol['timeout_seconds_per_episode'])
                try:
                    result=run_simulation(orch,evaluation_type=EvaluationType.ENV)
                    path=study/f'{task.id}_{policy}.json'
                    path.write_text(result.model_dump_json(indent=2),encoding='utf8')
                    row=dict(case,status='completed',reward=result.reward_info.reward,
                        termination_reason=str(result.termination_reason),file=path.name,
                        db_check=result.reward_info.db_check.model_dump(mode='json') if result.reward_info.db_check else None)
                except Exception as exc:
                    (study/f'{task.id}_{policy}_error.txt').write_text(traceback.format_exc(),encoding='utf8')
                    messages=getattr(orch,'messages',None)
                    if messages:
                        (study/f'{task.id}_{policy}_partial.json').write_text(json.dumps([m.model_dump(mode='json') for m in messages],indent=2),encoding='utf8')
                    row=dict(case,status='error',reward=0,error=type(exc).__name__)
                rows.append(row)
                (study/'outcomes.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
                print(len(rows),'/4',case,row['status'],row['reward'],flush=True)
        (study/'status.json').write_text(json.dumps(dict(state='collection_complete',episodes=len(rows))))
        print('External collection saved;offline replay and Phase12 comparison are next.',flush=True)
    finally:
        user_module.generate=original_user
        api('generate',{'model':protocol['model'],'keep_alive':0})
        assert not api('ps')['models']
        if args.stop_server_pid:
            command=f"$p=Get-Process -Id {args.stop_server_pid} -ErrorAction SilentlyContinue; if ($p -and $p.ProcessName -eq 'ollama') {{ Stop-Process -Id {args.stop_server_pid} -ErrorAction Stop }}"
            subprocess.run(['powershell','-NoProfile','-Command',command],check=True)
            time.sleep(2)
            with socket.socket() as connection:
                assert connection.connect_ex(('127.0.0.1',11434))!=0
            (study/'finalization.json').write_text(json.dumps(dict(model_unloaded=True,server_stopped=True)))


if __name__=='__main__':
    main()
