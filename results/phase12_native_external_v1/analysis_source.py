"""Phase12 two-track evidence table;different benchmark outcomes are never pooled."""
import html
import json
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiments.collect_frozen_modes import digest


def build():
    inputs=['results/phase9/policy_pair_comparisons.json','results/phase10_review_v1/signal_coverage.json',
            'results/phase11_tau_retail_v1/summary.json','results/phase11_tau_retail_v1/audit.json']
    for folder in ['phase11_tau_retail_v1','phase10_review_v1','qwen_mode_baselines_v1','nemotron-3-nano_4b_mode_baselines_v1']:
        release=ROOT/'results'/folder
        for name,expected in json.loads((release/'SHA256.json').read_text()).items():
            assert digest(release/name)==expected
    release=ROOT/'results/phase12_native_external_v1'
    release.mkdir(exist_ok=False)
    external=json.loads((ROOT/inputs[2]).read_text())
    external_audit=json.loads((ROOT/inputs[3]).read_text())
    database_matches={p:sum(r.get('replayed_database_reward')==1 for r in external_audit['replay'] if r['policy']==p) for p in external}
    native=[]
    for model in ['qwen_mode_baselines_v1','nemotron-3-nano_4b_mode_baselines_v1']:
        for mode in ['nonthinking','thinking']:
            summary=json.loads((ROOT/'results'/model/mode/'summary.json').read_text())
            for policy,s in summary.items():
                native.append(dict(track='native',model=model,mode=mode,policy=policy,
                    passed=s['passed'],planned=s['planned'],errors=s['errors'],
                    agent_tokens=sum(s['agent_usage'].values()),verifier_tokens=sum(s['verifier_usage'].values()),
                    user_simulator_tokens=None))
    ext=[]
    for policy,s in external.items():
        ext.append(dict(track='external_custom_pilot',model='qwen3:8b',mode='nonthinking',policy=policy,
            passed=s['passed'],planned=s['planned'],errors=s['errors'],
            agent_tokens=s['usage']['agent']['total_tokens'],verifier_tokens=s['usage']['verifier']['total_tokens'],
            user_simulator_tokens=s['usage']['user_simulator']['total_tokens']))
    data=dict(native=native,external=ext,external_database_match_diagnostic=database_matches,pooled_score=None,
        reason='Different tasks,domains,interaction budgets,verification/recovery implementations and score semantics. No paired cross-environment causal estimate or combined success rate is valid.',
        input_sha256={name:digest(ROOT/name) for name in inputs})
    (release/'two_track_results.json').write_text(json.dumps(data,indent=2))
    lines=['# Phase12:native versus external evidence','',
        'This comparison keeps the controlled procurement experiments and the small external retail pilot '
        'as separate tracks. Their scores answer different questions and are not combined.','',
        '| Property | Controlled native track | External retail pilot |',
        '| --- | --- | --- |',
        '| Data |20 hand-written synthetic procurement tasks,deterministic states |Official pinned v2.0.0 base retail tasks33/34,selected because scoring is DB-only |',
        '| Completed scope |960 Qwen/Nemotron model-mode baseline episodes;separate40-episode ablation pilot |4 Qwen nonthinking OFF/ON episodes,one seed |',
        '| User interaction |Fixed natural-language task goal |Dynamic local Qwen user simulator with private customer instructions |',
        '| Verification |A/B/C/D;separate labelled D-trigger removals/random pilot |OFF or verify each agent tool result with domain-adapted observation-only concerns |',
        '| Recovery |Frozen native read-retry and replanning rules |Agent replanning;no automatic external tool retry |',
        '| Fault labels |Seeded injected-observation faults;true/observed replay |No injected faults;truth-labelled detection metrics unavailable |',
        '| Success |Deterministic procurement oracle checks all final requirements |Official database evaluator on DB-only tasks;premature termination scores0 |',
        '| Model resources |8192 context,4096 output per role/request,30 original agent actions |Same per-request settings,but30 official interaction steps include conversation turns |',
        '| Runtime |Original costaware_env,Python3.11 |Cloned costaware_tau312_env,Python3.12;user-site imports disabled |',
        '| Additional costs |Agent and verifier |Agent,verifier and user simulator,separately recorded |','',
        '## Native results','',
        '| Model/mode | Policy | Passed / planned | Runtime errors | Agent tokens | Verifier tokens |',
        '| --- | --- | ---: | ---: | ---: | ---: |']
    for row in native:
        label=('Qwen' if row['model'].startswith('qwen') else 'Nemotron')+'/'+row['mode']
        lines.append(f'| {label} | {row["policy"]} | {row["passed"]}/{row["planned"]} | {row["errors"]} | {row["agent_tokens"]:,} | {row["verifier_tokens"]:,} |')
    lines+=['','## External results','',
        '| Variant | Passed / planned | Runtime errors | Agent tokens | Verifier tokens | User-simulator tokens |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for row in ext:
        lines.append(f'| {row["policy"]} | {row["passed"]}/{row["planned"]} | {row["errors"]} | {row["agent_tokens"]:,} | {row["verifier_tokens"]:,} | {row["user_simulator_tokens"]:,} |')
    lines+=['',f'Separate end-of-budget database-match diagnostic:OFF{database_matches["OFF"]}/2,ON{database_matches["ON"]}/2. '
        'This does not replace official success. All four conversations hit max_steps;task34/ON '
        'has the correct database state,but the farewell exchange never terminates normally,so '
        'the official score is still0. The other three cases do not match the expected database. '
        'This distinguishes incomplete interaction from incorrect state.','',
        'The local user simulator invents order IDs and purchase details,while the agent sometimes '
        'invents lookup details or follows invalid customer IDs. In ON,the verifier raises14 '
        'concerns in14 calls,including concerns about truthful errors and valid lookup/status '
        'responses. Some concerns involve real procedural risks;without external truth labels '
        'these are not a measured false-positive rate. The pilot therefore demonstrates technical '
        'integration and exposes interaction/verifier limitations,but provides no reliable external '
        'evidence that adaptive verification improves success. All failures remain visible.']
    lines+=['','## What follows from the comparison','',
        'The native track measures whether selective verification changes reliability and resource use '
        'under controlled faults. Qwen thinking D used59.3% fewer verifier tokens and30.7% fewer total '
        'agent/verifier tokens than B,with51/60 versus53/60 passes. The paired success interval still '
        'allows a meaningful loss;equal reliability is unproven. Nemotron outcomes show the method '
        'does not rescue a model that struggles with the basic tools and workflow.','',
        'The external pilot checks whether a local model,domain tools,public-history verifier and '
        'deterministic state evaluation can be connected in another environment. It does not replicate '
        'native D or provide an external estimate of D\'s advantage. Any OFF/ON difference is specific '
        'to two closely related retail tasks and the chosen local user simulator. Their different '
        'interaction trajectories are not identical experimental exposures.','',
        'A change in external score cannot be assigned to verification alone without considering '
        'agent behaviour,user-simulator fidelity,context limits and termination. The external report '
        'and raw conversations document those factors. A functioning adapter is technical '
        'compatibility evidence;it is not proof of general reliability.','',
        'Native false-negative and false-positive counts refer to defined injected-observation labels. '
        'There is no equivalent label set in this external pilot. External unavailable cells stay '
        'not applicable rather than being filled with zeros. Local tokens also are not measured '
        'electricity,financial savings or comparable units across tokenizers.','',
        '## Scope at the requested stopping point','',
        'Phase10\'s authorized exploratory pilot and interpretation are complete;its full grid remains '
        'unexecuted. Phase11 supplies the pinned adapter,pilot,evidence and compatibility limitations. '
        'Phase12 supplies this two-track table and explicit measurement boundaries. These scoped '
        'deliverables do not establish held-out generalization or equal reliability. Phase13 final '
        'statistics,clean-machine reproduction and manuscript revision have not been started.','',
        'Sources:../phase9/README.md;../phase10_review_v1/review.md;'
        '../phase11_tau_retail_v1/phase11_report.md. Every table value comes from the input files '
        'whose hashes are in two_track_results.json.']
    (release/'comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    page='<!doctype html><meta charset="utf-8"><title>Phase12 separate evaluation tracks</title><h1>Phase12:two evaluation tracks</h1><p>Scores are separate;no pooled success rate.</p><p><a href="comparison.md">Full comparison and limitations</a></p><p><a href="../phase11_tau_retail_v1/dashboard.html">External pilot</a></p><p><a href="../phase10_balanced_pilot_v1/dashboard.html">Native trigger pilot</a></p><pre>'+html.escape(json.dumps(data,indent=2))+'</pre>'
    (release/'dashboard.html').write_text(page,encoding='utf8')
    shutil.copy2(ROOT/'experiments/compare_native_external.py',release/'analysis_source.py')
    (release/'SHA256.json').write_text(json.dumps({p.name:digest(p) for p in release.iterdir() if p.is_file()},indent=2))
    print('Phase12 comparison saved:',release)


if __name__=='__main__':
    build()
