"""Collect the frozen mode baselines with durable per-episode checkpoints."""
import argparse
import copy
import ctypes
import hashlib
import importlib.metadata
import itertools
import json
from pathlib import Path
import platform
import shutil
import sys
import time
import urllib.request
from uuid import uuid4
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiments import run_experiment as runner
from src.agent.ollama import local_model_metadata
from src.environment.tasks import get_task
from src.evaluation.analysis import read_run, write_report, write_project_dashboard


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make_plan(config):
    plan = []
    for task, (trial, seed), policy in itertools.product(
            config['tasks'], enumerate(config['seeds'], 1), config['policies']):
        plan.append(dict(episode_id=f'episode-{len(plan)+1:04}', task_id=task,
                         trial=trial, seed=seed, policy=policy))
    return plan


def configs_match(first, second):
    a, b = copy.deepcopy(first), copy.deepcopy(second)
    if a['model_options'].pop('thinking') is not False:
        raise ValueError('First configuration must disable thinking')
    if b['model_options'].pop('thinking') is not True:
        raise ValueError('Second configuration must enable thinking')
    if a != b:
        raise ValueError('Mode configurations differ beyond thinking')


def combine_finished_case(primary_path, raw_path, item):
    """Copy a completed raw episode once, with the planned global identifier."""
    _, raw_episodes = read_run(raw_path)
    if len(raw_episodes) != 1 or raw_episodes[0]['status'] not in ('completed', 'error'):
        raise ValueError('Raw case has no completed outcome')
    _, primary = read_run(primary_path)
    current = next(e for e in primary if e['episode_id'] == item['episode_id'])
    if current['status'] in ('completed', 'error'):
        return False
    raw = raw_episodes[0]
    if (raw['task_id'], raw['seed'], raw['policy']) != (item['task_id'], item['seed'], item['policy']):
        raise ValueError('Raw case does not match the planned case')
    if current['trajectory'] != raw['trajectory'][:len(current['trajectory'])]:
        raise ValueError('Partially copied trajectory differs from checkpoint')
    events = []
    if current['status'] == 'planned':
        events.append(dict(event='episode_started', episode_id=item['episode_id'], goal=raw['goal']))
    for step in raw['trajectory'][len(current['trajectory']):]:
        events.append(dict(event='step', episode_id=item['episode_id'], step=step))
    events.append(dict(event='episode_finished', episode_id=item['episode_id'],
                       status=raw['status'], result=raw['result']))
    with primary_path.open('a', encoding='utf8') as out:
        out.write(''.join(json.dumps(event, allow_nan=False)+'\n' for event in events))
        out.flush()
    return True


def api(path, payload=None, timeout=30):
    request = 'http://127.0.0.1:11434/api/'+path
    if payload is not None:
        request = urllib.request.Request(request, data=json.dumps(payload).encode(),
                                         headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume', type=Path)
    parser.add_argument('--model', help='Substitute a checkpoint after its compatibility pilot')
    parser.add_argument('--compatibility-record', type=Path)
    args = parser.parse_args()
    protocol_path = ROOT/'experiments/protocols/model_comparison_v1.json'
    protocol = json.loads(protocol_path.read_text(encoding='utf8'))
    configs = {mode:runner.load_config(ROOT/f'experiments/configs/phase9_qwen_{mode}_v1.json')
               for mode in ['nonthinking', 'thinking']}
    checkpoint=args.model or 'qwen3:8b'
    if args.resume and not args.model:
        previous=json.loads((args.resume/'manifest.json').read_text())
        checkpoint=previous['configs']['nonthinking']['model']
    for config in configs.values():
        config.update(model=checkpoint,verifier_model=checkpoint)
    configs_match(configs['nonthinking'], configs['thinking'])
    readiness_path = ROOT/'experiments/protocols/readiness_model_comparison_v1.json'
    readiness = json.loads(readiness_path.read_text(encoding='utf8'))
    assert readiness['offline_tests_passed'] >= 457
    assert readiness['warning_delivery_mismatches'] == readiness['hidden_state_leaks_detected'] == 0
    metadata = local_model_metadata(checkpoint)
    if checkpoint=='qwen3:8b':
        assert metadata['digest'] == protocol['execution']['checkpoint_digest']
    elif not args.resume:
        if not args.compatibility_record:
            raise ValueError('Other checkpoints require their completed compatibility-pilot record')
        compatibility=json.loads(args.compatibility_record.read_text())
        assert compatibility['model_digest']==metadata['digest']
        for capability in ['tools_verified','verifier_json_verified','thinking_switch_verified']:
            assert compatibility[capability] is True, 'Compatibility check missing: '+capability
    if api('ps')['models']:
        raise ValueError('Unload local models before collecting or resuming')
    if args.resume:
        study = args.resume.resolve()
        assert ROOT.resolve() in study.parents
        manifest = json.loads((study/'manifest.json').read_text())
        assert manifest['configs'] == configs and manifest['model'] == metadata
        assert manifest['protocol_sha256'] == digest(protocol_path)
    else:
        study = ROOT/'output'/('qwen_mode_baselines_v1_'+uuid4().hex)
        study.mkdir()
        files = [*ROOT.glob('src/**/*.py'), *ROOT.glob('tests/**/*.py'),
                 ROOT/'tasks/tasks.jsonl', ROOT/'tasks/build_tasks.py', ROOT/'requirements.txt',
                 ROOT/'experiments/run_experiment.py', ROOT/'experiments/audit_phase8.py',
                 Path(__file__), ROOT/'experiments/analyze_frozen_modes.py',
                 ROOT/'experiments/configs/phase9_qwen_nonthinking_v1.json',
                 ROOT/'experiments/configs/phase9_qwen_thinking_v1.json', protocol_path, readiness_path]
        hashes = {p.relative_to(ROOT).as_posix():digest(p) for p in files}
        with ZipFile(study/'source.zip', 'w', ZIP_DEFLATED) as archive:
            for path in files:
                archive.write(path, path.relative_to(ROOT))
        native = api('show', {'model':checkpoint})
        (study/'native_model.json').write_text(json.dumps(native, indent=2), encoding='utf8')
        manifest = dict(protocol_sha256=digest(protocol_path), configs=configs, model=metadata,
                        backend=api('version'), file_sha256=hashes,
                        source_archive_sha256=digest(study/'source.zip'),
                        native_model_sha256=digest(study/'native_model.json'),
                        python=platform.python_version(), package_versions={})
        for name in ['langchain-core', 'langgraph', 'pydantic', 'pytest']:
            manifest['package_versions'][name] = importlib.metadata.version(name)
        manifest['collections'] = {mode:dict(run_id=uuid4().hex, status='planned') for mode in configs}
        (study/'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
        if args.compatibility_record:
            shutil.copy2(args.compatibility_record,study/'compatibility.json')
        shutil.copy2(protocol_path, study/'protocol.json')
        shutil.copy2(readiness_path, study/'readiness.json')
        review_pointer=ROOT/'output/readiness_review_path.txt'
        if review_pointer.exists():
            evidence=study/'readiness_evidence'
            evidence.mkdir()
            previous_review=Path(review_pointer.read_text())
            for name in ['readiness.json','recovery_warnings.json','episode_review.csv']:
                shutil.copy2(previous_review/name,evidence/name)
    (ROOT/'output/mode_baselines_v1_path.txt').write_text(str(study), encoding='utf8')
    for name, sha in manifest['file_sha256'].items():
        assert digest(ROOT/name) == sha, 'Frozen file changed: '+name
    assert api('version') == manifest['backend'], 'Backend version changed'
    original_agent, original_verifier, original_append = runner.make_llm, runner.make_verifier_llm, runner.append_event
    active = {}

    class Metered:
        def __init__(self, model, role):
            self.model, self.role = model, role
        def invoke(self, messages):
            assert self.model.thinking == active['config']['model_options']['thinking']
            assert self.model.settings['num_ctx'] == 8192
            assert self.model.settings['num_predict'] == 4096
            started = time.monotonic()
            tag = dict(mode=active['mode'], episode_id=active['item']['episode_id'],
                       task=active['item']['task_id'], policy=active['item']['policy'],
                       seed=active['item']['seed'], attempt=active['attempt'], role=self.role,
                       thinking=self.model.thinking, options=self.model.settings)
            with (study/'requests.jsonl').open('a', encoding='utf8') as out:
                out.write(json.dumps(dict(tag, event='request_started'))+'\n')
            try:
                reply = self.model.invoke(messages)
            except Exception as exc:
                with (study/'requests.jsonl').open('a', encoding='utf8') as out:
                    out.write(json.dumps(dict(tag, event='request_error', error=type(exc).__name__,
                                              usage_unknown=True, seconds=time.monotonic()-started))+'\n')
                raise
            row = dict(tag, event='request_finished', seconds=time.monotonic()-started,
                       usage=reply.usage_metadata, metadata=reply.response_metadata,
                       tools=[call['name'] for call in reply.tool_calls])
            with (study/'requests.jsonl').open('a', encoding='utf8') as out:
                out.write(json.dumps(row)+'\n')
            print(f'{active["mode"]} {active["item"]["episode_id"]} {self.role} {row["tools"]} generated {reply.usage_metadata["output_tokens"]}', flush=True)
            return reply

    def agent(*a, **kw):
        return Metered(original_agent(*a, **kw), 'agent')
    def verifier(*a, **kw):
        return Metered(original_verifier(*a, **kw), 'verifier')
    def append(log, event, **fields):
        if event == 'run_started':
            fields.update(evaluation_protocol=protocol['protocol_id'], protocol_sha256=manifest['protocol_sha256'],
                          mode=active['mode'], parent_episode=active['item']['episode_id'])
            primary = active['primary']
            if not primary.exists():
                main_fields = copy.deepcopy(fields)
                main_fields.update(run_id=active['run_id'], config=active['config'],
                                   plan=make_plan(active['config']),
                                   task_snapshots={task:get_task(task).model_dump() for task in active['config']['tasks']})
                main_fields.pop('parent_episode', None)
                with primary.open('x', encoding='utf8') as out:
                    original_append(out, 'run_started', **main_fields)
            header, _ = read_run(primary)
            if fields['runtime'] != header['runtime']:
                raise ValueError('Runtime identity changed within collection')
        original_append(log, event, **fields)
    runner.make_llm, runner.make_verifier_llm, runner.append_event = agent, verifier, append
    awake = ctypes.windll.kernel32.SetThreadExecutionState
    assert awake(0x80000001)
    try:
        print('FROZEN STUDY '+str(study), flush=True)
        for mode, config in configs.items():
            collection = manifest['collections'][mode]
            target = ROOT/'output/experiments'/collection['run_id']
            target.mkdir(exist_ok=True)
            primary = target/'events.jsonl'
            effective_config=target/'config.json'
            if effective_config.exists():
                assert json.loads(effective_config.read_text())==config
            else:
                effective_config.write_text(json.dumps(config,indent=2),encoding='utf8')
            if collection['status'] == 'complete':
                print('Already complete '+mode, flush=True)
                continue
            active.update(mode=mode, config=config, run_id=collection['run_id'], primary=primary)
            plan = make_plan(config)
            collection['status'] = 'running'
            (study/'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
            for item in plan:
                active['item'] = item
                if primary.exists():
                    _, saved = read_run(primary)
                    previous = next(e for e in saved if e['episode_id'] == item['episode_id'])
                    if previous['status'] in ['completed', 'error']:
                        continue
                for name, sha in manifest['file_sha256'].items():
                    assert digest(ROOT/name) == sha, 'Frozen file changed: '+name
                case_dir = study/'raw_episodes'/mode/item['episode_id']
                case_dir.mkdir(parents=True, exist_ok=True)
                finished_raw = None
                for path in sorted(case_dir.glob('attempt-*/events.jsonl')):
                    _, cases = read_run(path)
                    if cases[0]['status'] in ['completed', 'error']:
                        finished_raw = path
                        break
                if finished_raw is None:
                    attempt = len(list(case_dir.glob('attempt-*'))) + 1
                    if attempt>1:
                        with (study/'administrative_continuations.jsonl').open('a',encoding='utf8') as out:
                            out.write(json.dumps(dict(mode=mode,episode_id=item['episode_id'],new_attempt=attempt,
                                reason='Previously unfinished administrative attempt retained; no completed outcome replaced'))+'\n')
                    active['attempt'] = attempt
                    single = copy.deepcopy(config)
                    single.update(tasks=[item['task_id']], policies=[item['policy']], seeds=[item['seed']])
                    (study/'status.json').write_text(json.dumps(dict(mode=mode, item=item, attempt=attempt,
                        primary_log=str(primary), state='running'), indent=2), encoding='utf8')
                    print(f'{mode} {item["episode_id"]}/240 {item["task_id"]} {item["policy"]} seed{item["seed"]} RUNNING', flush=True)
                    finished_raw = runner.run_batch(single, case_dir/f'attempt-{attempt:04}', uuid4().hex)
                combine_finished_case(primary, finished_raw, item)
                _, completed = read_run(primary)
                result = next(e for e in completed if e['episode_id'] == item['episode_id'])
                passed = result['status']=='completed' and result['result'].get('oracle_pass')
                outcome = 'ERROR' if result['status']=='error' else 'PASS' if passed else 'FAIL'
                count = sum(e['status'] in ['completed', 'error'] for e in completed)
                (study/'status.json').write_text(json.dumps(dict(mode=mode, completed=count, planned=240,
                    last_episode=item, last_outcome=outcome, state='running'), indent=2), encoding='utf8')
                print(f'{mode} {count}/240 {item["task_id"]} {item["policy"]} seed{item["seed"]} {outcome}', flush=True)
                if count % 12 == 0:
                    write_report(primary)
            last=json.loads(primary.read_text(encoding='utf8').splitlines()[-1])
            if last['event']!='run_finished':
                with primary.open('a', encoding='utf8') as out:
                    original_append(out, 'run_finished')
            header, episodes = read_run(primary)
            assert len(episodes) == 240 and all(e['status'] in ['completed', 'error'] for e in episodes)
            shutil.copy2(study/'source.zip', target/'baseline_source.zip')
            freeze = dict(run_id=collection['run_id'], runtime=header['runtime'],
                          source_archive_sha256=digest(target/'baseline_source.zip'),
                          file_sha256=manifest['file_sha256'], protocol_sha256=manifest['protocol_sha256'],
                          effective_config_sha256=digest(effective_config))
            (target/'freeze.json').write_text(json.dumps(freeze, indent=2), encoding='utf8')
            write_report(primary)
            collection['status'] = 'complete'
            collection['path'] = str(target)
            (study/'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
            api('generate', {'model':checkpoint, 'keep_alive':0})
            assert not api('ps')['models']
            print('MODE COMPLETE '+mode+' '+str(primary), flush=True)
        (study/'status.json').write_text(json.dumps(dict(state='complete', episodes=480), indent=2), encoding='utf8')
        write_project_dashboard(ROOT)
        print('STUDY COMPLETE '+str(study), flush=True)
    finally:
        try:
            api('generate', {'model':checkpoint, 'keep_alive':0})
            print('Model unloaded '+checkpoint, flush=True)
        finally:
            awake(0x80000000)


if __name__ == '__main__':
    main()
