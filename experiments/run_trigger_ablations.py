"""Collect Phase10 selection interventions without editing the production graph."""
import argparse
import copy
import ctypes
import itertools
import importlib.metadata
import json
from pathlib import Path
import platform
import shutil
import subprocess
import socket
import sys
import time
from uuid import uuid4
from zipfile import ZipFile,ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiments import run_experiment as runner
from experiments.ablation_routes import VARIANTS,decide,signals
from experiments.collect_frozen_modes import api,combine_finished_case,digest
from src.agent import graph
from src.agent.llm import model_settings
from src.agent.ollama import local_model_metadata
from src.environment.tasks import get_task
from src.evaluation.analysis import read_run


def plan_cases(config,variants):
    return [dict(episode_id=f'episode-{i:04}',task_id=task,trial=trial,seed=seed,policy='D',variant=variant)
            for i,(task,(trial,seed),variant) in enumerate(itertools.product(
                config['tasks'],enumerate(config['seeds'],1),variants),1)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume',type=Path)
    parser.add_argument('--study-output',type=Path)
    parser.add_argument('--scripted-smoke',action='store_true')
    parser.add_argument('--stop-server-pid',type=int)
    parser.add_argument('--protocol',type=Path,default=ROOT/'experiments/protocols/phase10_balanced_nonthinking_pilot_v1.json')
    args = parser.parse_args()
    protocol_path = args.protocol.resolve()
    protocol = json.loads(protocol_path.read_text())
    config = runner.load_config(ROOT/protocol['base_config'])
    if args.scripted_smoke:
        config.update(provider='scripted',model='scripted-reference',verifier_model='scripted-verifier',
                      tasks=['T01','T08'],seeds=[7],fault_rate=0.0)
        config['model_options']=model_settings('scripted',{'agent_max_tokens':4096,'verifier_max_tokens':4096})
    native = config['provider']=='ollama'
    if native:
        assert not api('ps')['models'],'Unload any model before this study'
        metadata = local_model_metadata(config['model'])
        fixed = json.loads((ROOT/'experiments/protocols/model_comparison_v1.json').read_text())
        assert metadata['digest']==fixed['execution']['checkpoint_digest']
        backend = api('version')
    else:
        metadata,backend = {'name':'scripted-reference'},{'provider':'scripted'}
    if args.resume:
        study = args.resume.resolve()
        manifest = json.loads((study/'manifest.json').read_text())
        assert manifest['config']==config and manifest['model']==metadata and manifest['backend']==backend
        assert manifest['protocol']==protocol
    else:
        study = args.study_output
        if study is None:
            study = ROOT/'output'/('phase10_smoke_' if args.scripted_smoke else 'phase10_ablations_')
            study = study.with_name(study.name+uuid4().hex)
        study = study.resolve()
        study.mkdir(exist_ok=True)
        assert not (study/'manifest.json').exists(),'Use --resume for an existing study'
        source_names = list(json.loads((ROOT/'results/qwen_mode_baselines_v1/manifest.json').read_text())['file_sha256'])
        source_names += ['experiments/ablation_routes.py','experiments/run_trigger_ablations.py',
                         'experiments/analyze_trigger_ablations.py','tests/test_trigger_ablations.py',
                         'tests/test_trigger_ablation_harness.py',
                         protocol['base_config'],str(protocol_path.relative_to(ROOT)),
                         'experiments/run_balanced_ablation_pilot.py',
                         'experiments/protocols/phase10_balanced_pilot_v1.json',
                         'experiments/protocols/phase10_balanced_nonthinking_pilot_v1.json',
                         'experiments/protocols/phase10_balanced_thinking_pilot_v1.json',
                         'experiments/configs/phase10_balanced_nonthinking.json',
                         'experiments/configs/phase10_balanced_thinking.json']
        source_names = list(dict.fromkeys(source_names))
        hashes = {name:digest(ROOT/name) for name in source_names}
        with ZipFile(study/'source.zip','w',ZIP_DEFLATED) as archive:
            for name in source_names:
                archive.write(ROOT/name,name)
        manifest = dict(config=config,protocol=protocol,model=metadata,backend=backend,
                        file_sha256=hashes,source_archive_sha256=digest(study/'source.zip'),
                        run_id=uuid4().hex,plan=plan_cases(config,protocol['variants']),scripted_smoke=args.scripted_smoke,
                        python=platform.python_version(),package_versions={name:importlib.metadata.version(name)
                            for name in ['langchain-core','langgraph','pydantic','pytest','matplotlib','numpy']})
        (study/'manifest.json').write_text(json.dumps(manifest,indent=2))
        if native:
            (study/'native_model.json').write_text(json.dumps(api('show',{'model':config['model']}),indent=2))
    (ROOT/'output'/('phase10_smoke_path.txt' if args.scripted_smoke else 'phase10_ablation_path.txt')).write_text(str(study))
    log = study/'events.jsonl'
    active = {}
    original_agent,original_verifier,original_append = runner.make_llm,runner.make_verifier_llm,runner.append_event
    original_route = graph.should_verify

    def route(policy,action,result,history,step,controller=None,cache=None,**kwargs):
        assert policy=='D' and controller is None and cache is None
        return decide(active['item']['variant'],action,result,history,step,
                      task_id=active['item']['task_id'],fault_seed=active['item']['seed'],
                      random_rate=protocol['random_control']['probability'],
                      random_seed=protocol['random_control']['random_seed'],**kwargs)

    class Metered:
        def __init__(self,model,role):
            self.model,self.role=model,role
        def invoke(self,messages):
            assert self.model.thinking is config['model_options']['thinking']
            assert self.model.settings['num_ctx']==8192 and self.model.settings['num_predict']==4096
            tag=dict(episode=active['item'],attempt=active['attempt'],role=self.role,
                     thinking=self.model.thinking,options=self.model.settings)
            started=time.monotonic()
            with (study/'requests.jsonl').open('a') as out:
                out.write(json.dumps(dict(tag,event='request_started'))+'\n')
            try:
                reply=self.model.invoke(messages)
            except Exception as exc:
                with (study/'requests.jsonl').open('a') as out:
                    out.write(json.dumps(dict(tag,event='request_error',error=type(exc).__name__,usage_unknown=True,seconds=time.monotonic()-started))+'\n')
                raise
            with (study/'requests.jsonl').open('a') as out:
                out.write(json.dumps(dict(tag,event='request_finished',usage=reply.usage_metadata,
                    metadata=reply.response_metadata,seconds=time.monotonic()-started))+'\n')
            return reply

    def agent(*a,**kw):
        model=original_agent(*a,**kw)
        return Metered(model,'agent') if native else model
    def verifier(*a,**kw):
        model=original_verifier(*a,**kw)
        return Metered(model,'verifier') if native else model
    def append(stream,event,**fields):
        if event=='run_started':
            fields.update(evaluation_protocol=protocol['protocol_id'],ablation_variant=active['item']['variant'],
                          ablation_source_sha256={n:h for n,h in manifest['file_sha256'].items() if 'ablation' in n})
            if not log.exists():
                header=copy.deepcopy(fields)
                header.update(run_id=manifest['run_id'],config=config,plan=manifest['plan'],
                              task_snapshots={task:get_task(task).model_dump() for task in config['tasks']},
                              ablation_variant='multiple;see each planned episode',ablation_protocol=protocol)
                with log.open('x',encoding='utf8') as out:
                    original_append(out,'run_started',**header)
            header,_=read_run(log)
            assert header['runtime']==fields['runtime'],'Runtime changed within study'
        if event=='step' and fields['step']['origin']=='agent':
            fields=copy.deepcopy(fields)
            record=fields['step']
            record['selection_signals']=signals(dict(tool=record['tool'],confidence=record.get('action_confidence')),
                                                record['observed_result'],config['policy_config'])
        original_append(stream,event,**fields)

    graph.should_verify=route
    runner.make_llm,runner.make_verifier_llm,runner.append_event=agent,verifier,append
    awake=ctypes.windll.kernel32.SetThreadExecutionState
    assert awake(0x80000001)
    try:
        print('PHASE10 STUDY '+str(study),flush=True)
        for item in manifest['plan']:
            active['item']=item
            if log.exists():
                _,episodes=read_run(log)
                previous=next(e for e in episodes if e['episode_id']==item['episode_id'])
                if previous['status'] in ['completed','error']:
                    continue
            for name,sha in manifest['file_sha256'].items():
                assert digest(ROOT/name)==sha,'Frozen file changed: '+name
            case=study/'raw_episodes'/item['episode_id']
            case.mkdir(parents=True,exist_ok=True)
            raw=None
            for saved in sorted(case.glob('attempt-*/events.jsonl')):
                _,episodes=read_run(saved)
                if episodes[0]['status'] in ['completed','error']:
                    raw=saved
                    break
            if raw is None:
                active['attempt']=len(list(case.glob('attempt-*')))+1
                if active['attempt']>1:
                    with (study/'administrative_continuations.jsonl').open('a') as out:
                        out.write(json.dumps(dict(item=item,new_attempt=active['attempt'],reason='Unfinished attempt retained'))+'\n')
                (study/'status.json').write_text(json.dumps(dict(state='running',item=item,attempt=active['attempt']),indent=2))
                single=copy.deepcopy(config)
                single.update(tasks=[item['task_id']],seeds=[item['seed']])
                raw=runner.run_batch(single,case/f'attempt-{active["attempt"]:04}',uuid4().hex)
            raw_header,_=read_run(raw)
            assert raw_header['ablation_variant']==item['variant']
            combine_finished_case(log,raw,item)
            _,episodes=read_run(log)
            saved=next(e for e in episodes if e['episode_id']==item['episode_id'])
            count=sum(e['status'] in ['completed','error'] for e in episodes)
            outcome='ERROR' if saved['status']=='error' else 'PASS' if saved['result']['oracle_pass'] else 'FAIL'
            (study/'status.json').write_text(json.dumps(dict(state='running',completed=count,planned=len(manifest['plan']),last_item=item,last_outcome=outcome),indent=2))
            print(f'{count}/{len(manifest["plan"])} {item["task_id"]} {item["variant"]} seed{item["seed"]} {outcome}',flush=True)
        if json.loads(log.read_text(encoding='utf8').splitlines()[-1])['event']!='run_finished':
            with log.open('a',encoding='utf8') as out:
                original_append(out,'run_finished')
        (study/'status.json').write_text(json.dumps(dict(state='collection_complete',episodes=len(manifest['plan'])),indent=2))
        from experiments.analyze_trigger_ablations import analyze
        analyze(study)
    finally:
        graph.should_verify=original_route
        runner.make_llm,runner.make_verifier_llm,runner.append_event=original_agent,original_verifier,original_append
        try:
            if native:
                api('generate',{'model':config['model'],'keep_alive':0})
                assert not api('ps')['models']
                if args.stop_server_pid:
                    command=f"$p=Get-Process -Id {args.stop_server_pid} -ErrorAction SilentlyContinue; if ($p -and $p.ProcessName -eq 'ollama') {{ Stop-Process -Id {args.stop_server_pid} -ErrorAction Stop }}"
                    subprocess.run(['powershell','-NoProfile','-Command',command],check=True)
                    time.sleep(2)
                    with socket.socket() as connection:
                        assert connection.connect_ex(('127.0.0.1',11434))!=0,'Ollama is still listening'
                    if (study/'analysis_complete.json').exists():
                        (study/'finalization.json').write_text(json.dumps(dict(model_unloaded=True,server_stopped=True,server_pid=args.stop_server_pid),indent=2))
        finally:
            awake(0x80000000)


if __name__=='__main__':
    main()
