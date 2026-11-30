"""Compare matched clean and faulted logs with task-cluster uncertainty."""
import argparse
import hashlib
import json
from pathlib import Path
from random import Random
from statistics import mean
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.evaluation.analysis import read_run


def compare_source_archives(clean, faulted, clean_path, faulted_path):
    a, b = dict(clean['runtime']), dict(faulted['runtime'])
    clean_hashes, faulted_hashes = a.pop('source_sha256'), b.pop('source_sha256')
    if a != b or clean_hashes.keys() != faulted_hashes.keys():
        raise ValueError('Model, dataset or source-file inventory differs')
    changed = [name for name in clean_hashes if clean_hashes[name] != faulted_hashes[name]]
    if not changed:
        return []
    with zipfile.ZipFile(clean_path.with_name('baseline_source.zip')) as first, zipfile.ZipFile(faulted_path.with_name('baseline_source.zip')) as second:
        for name in clean_hashes:
            left, right = first.read(name), second.read(name)
            if hashlib.sha256(left).hexdigest()!=clean_hashes[name] or hashlib.sha256(right).hexdigest()!=faulted_hashes[name]:
                raise ValueError('Archived bytes disagree with source hash for '+name)
            if left.replace(b'\r\n',b'\n') != right.replace(b'\r\n',b'\n'):
                raise ValueError('Generation source content differs for '+name)
    return changed


def compare(clean_path, faulted_path):
    clean, clean_episodes = read_run(clean_path)
    faulted, faulted_episodes = read_run(faulted_path)
    if clean['config']['fault_rate'] != 0 or faulted['config']['fault_rate'] <= 0:
        raise ValueError('Expected a clean log and a positive-fault-rate log')
    for key in set(clean['config']) | set(faulted['config']):
        if key not in ('phase','fault_rate') and clean['config'].get(key) != faulted['config'].get(key):
            raise ValueError('Conditions differ on '+key)
    line_endings = compare_source_archives(clean,faulted,clean_path,faulted_path)
    if clean['task_snapshots'] != faulted['task_snapshots']:
        raise ValueError('Task snapshots differ between conditions')
    def indexed(episodes):
        values = {}
        for episode in episodes:
            if episode['status'] not in ('completed','error'):
                raise ValueError('Incomplete episode')
            key = episode['task_id'],episode['seed'],episode['policy']
            if key in values:
                raise ValueError('Duplicate matching key')
            values[key] = episode
        return values
    controls, treatments = indexed(clean_episodes), indexed(faulted_episodes)
    if controls.keys() != treatments.keys():
        raise ValueError('Unmatched task/seed/policy grid')
    result = dict(clean_run=clean['run_id'],faulted_run=faulted['run_id'],verified_line_ending_only_differences=line_endings,policies={})
    for policy in clean['config']['policies']:
        rows = []
        for key in sorted(controls):
            if key[2] != policy:
                continue
            c, f = controls[key],treatments[key]
            cp = c['status']=='completed' and c['result'].get('oracle_pass') is True
            fp = f['status']=='completed' and f['result'].get('oracle_pass') is True
            rows.append(dict(task=key[0],seed=key[1],clean_pass=cp,faulted_pass=fp,
                clean_status=c['status'],faulted_status=f['status'],delta=int(cp)-int(fp)))
        task_values = [mean(r['delta'] for r in rows if r['task']==task) for task in clean['config']['tasks']]
        rng = Random(0)
        draws = sorted(mean(rng.choices(task_values,k=len(task_values))) for _ in range(2000))
        result['policies'][policy] = dict(pairs=len(rows),tasks=len(task_values),
            clean_passed=sum(r['clean_pass'] for r in rows),faulted_passed=sum(r['faulted_pass'] for r in rows),
            clean_minus_faulted=mean(r['delta'] for r in rows),ci95=[draws[49],draws[1949]],
            clean_only_pass=sum(r['clean_pass'] and not r['faulted_pass'] for r in rows),
            faulted_only_pass=sum(r['faulted_pass'] and not r['clean_pass'] for r in rows),
            both_fail=sum(not r['clean_pass'] and not r['faulted_pass'] for r in rows),rows=rows)
    return result


def write_comparison(result, directory):
    directory.mkdir(parents=True,exist_ok=True)
    (directory/'clean_vs_faulted.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    lines = ['# Matched clean and faulted Qwen conditions','',
        '| Policy | Clean pass / planned | Faulted pass / planned | Clean minus faulted success (pp) | 95% interval (pp) | Both fail |',
        '| --- | --- | --- | ---: | --- | ---: |']
    for policy,row in result['policies'].items():
        lo,hi = row['ci95']
        lines.append(f"| {policy} | {row['clean_passed']}/{row['pairs']} | {row['faulted_passed']}/{row['pairs']} | "
                     f"{100*row['clean_minus_faulted']:+.1f} | {lo*100:.1f} to {hi*100:.1f} | {row['both_fail']} |")
    lines += ['',f"Clean run {result['clean_run']}. Faulted run {result['faulted_run']}.",'',
        'Intervals resample whole tasks with all their paired trial seeds, 2,000 draws at seed 0. '
        'Repeated clean trial seeds at fixed generation settings measure stability. '
        'The faulted condition can change tool reads, verification and later actions. '
        'Model repeat variability remains a limitation of a single clean/faulted collection. '
        'A faulted-only pass can occur and requires trajectory review. '
        'Failure under both conditions identifies a persistent outcome, without proving that both traces failed for the same reason.']
    if result['verified_line_ending_only_differences']:
        lines += ['', 'Archived source bytes differ only in CRLF/LF line endings for ' + ', '.join(result['verified_line_ending_only_differences']) + '. Both original byte hashes are retained.']
    (directory/'clean_vs_faulted.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print('\n'.join(lines))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--clean',required=True,type=Path)
    parser.add_argument('--faulted',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    write_comparison(compare(args.clean,args.faulted),args.output)
