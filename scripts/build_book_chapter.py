"""Build the editable chapter from frozen measurements and verified references."""
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
sys.path.insert(0,str(ROOT))
from chapter_layout import new_document,table,chart
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn


def load(name):
    return json.loads((ROOT/name).read_text(encoding='utf-8-sig'))


def clean(text):
    parts=re.split(r'(https?://\S+)',text)
    if len(parts)>1:
        return ''.join(part if part.startswith('http') else clean(part) for part in parts)
    protected={}
    def protect(match):
        key='\u00a7'+str(len(protected))+'\u00a7'
        protected[key]=match[0]
        return key
    text=re.sub(r'[A-Za-z]:\\[^\s]+|\b(?:tau2|qwen3(?::8b)?|nemotron-3-nano:4b)\b',protect,text)
    text=re.sub(r'(?<!\d)\d{1,3}(?:,\d{3})+(?:\.\d+)?(?!\d)',protect,text)
    text=re.sub(r',(?=[^\s\"\'])',', ',text)
    text=re.sub(r';(?=\S)','; ',text)
    text=re.sub(r':(?=\S)',': ',text)
    text=re.sub(r'\b([a-z]{2,})(?=\d)',r'\1 ',text)
    text=re.sub(r'\b(Table|Figure|Phase|Dec\.|November|December|Python|RTX|Nano|The|FNR|HTTP)(?=\d)',r'\1 ',text)
    text=re.sub(r'(?<=\d)(?=GiB|MiB|GB|MB|tasks|episodes|tokens|calls|cases|years|tests)', ' ',text)
    text=text.replace('],[','], [').replace('Dec. 1,2026','Dec. 1, 2026')
    text=text.replace('exactlyK','exactly K').replace('interval[','interval [').replace('of+','of +').replace('is+','is +')
    text=text.replace('approximately-','approximately -')
    text=re.sub(r'\b(vol\.|no\.|pp\.)(?=\d)',r'\1 ',text)
    for key,value in protected.items():
        text=text.replace(key,value)
    return text


def renumber_citations(doc):
    mapping={}
    reached=False
    for child in doc.element.body:
        text=''.join(node.text or '' for node in child.iter(qn('w:t')))
        if text=='References':
            break
        for match in re.finditer(r'\[(\d+)\](?:-\[(\d+)\])?',text):
            for number in range(int(match[1]),int(match[2] or match[1])+1):
                if number not in mapping:
                    mapping[number]=len(mapping)+1
    def replace(match):
        return ', '.join('['+str(mapping[n])+']' for n in range(int(match[1]),int(match[2] or match[1])+1))
    references=[]
    for paragraph in doc.paragraphs:
        if paragraph.text=='References':
            reached=True
            continue
        if reached:
            match=re.match(r'^\[(\d+)\]',paragraph.text)
            if match:
                old=int(match[1])
                paragraph.text=re.sub(r'^\[\d+\]','['+str(mapping[old])+']',paragraph.text)
                references.append((mapping[old],paragraph._p))
        elif '[' in paragraph.text and re.search(r'\[\d+\]',paragraph.text):
            paragraph.text=re.sub(r'\[(\d+)\](?:-\[(\d+)\])?',replace,paragraph.text)
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    if re.search(r'\[\d+\]',paragraph.text):
                        changed=re.sub(r'\[(\d+)\](?:-\[(\d+)\])?',replace,paragraph.text)
                        if changed!=paragraph.text:
                            paragraph.text=changed
    body=doc.element.body
    for _,element in sorted(references):
        body.remove(element)
        body.insert(len(body)-1,element)
    return mapping


def main():
    output=ROOT/'docs/costAware_Book_Chapter.docx'
    assets=ROOT/'docs/book_chapter/figures'
    doc=new_document()
    doc.core_properties.title='costAware'
    doc.core_properties.subject='Cost Aware Adaptive Verification for Tool Using Language Model Agents'
    doc.core_properties.author=''
    doc.add_paragraph('costAware','Title')
    doc.add_paragraph('Cost Aware Adaptive Verification for Tool Using Language Model Agents','Subtitle')
    authors=ROOT/'docs/book_chapter/authors.json'
    if authors.exists():
        a=load('docs/book_chapter/authors.json')
        doc.add_paragraph(a['names'])
        doc.add_paragraph(a['affiliation'])
    else:
        doc.add_paragraph('Authors  ______________________________________________')
        doc.add_paragraph('Affiliation  ____________________________________________')
    p=lambda text:doc.add_paragraph(clean(text))
    h=lambda text:doc.add_heading(text,1)
    sub=lambda text:doc.add_heading(text,2)
    tn=0
    captions=[]
    def tab(title,headers,rows,widths):
        nonlocal tn
        tn+=1
        table(doc,tn,title,[clean(str(x)) for x in headers],[[clean(str(x)) for x in row] for row in rows],widths)
        return tn
    def fig(number,categories,series,ylabel,caption,percent=False,maximum=None):
        chart(doc,number,categories,series,ylabel,caption,assets,percent,maximum)
        captions.append(f'Figure 1.{number}  '+caption)
    summaries={}
    for label,folder in [('Qwen','qwen_mode_baselines_v1'),('Nemotron','nemotron-3-nano_4b_mode_baselines_v1')]:
        summaries[label]={m:load(f'results/{folder}/{m}/summary.json') for m in ['nonthinking','thinking']}
    pairs=load('results/phase9/policy_pair_comparisons.json')
    tasks=load('results/phase13_finalization/task_inventory.json')
    hardware=load('results/phase13_finalization/hardware.json')
    reproduction=load('results/phase13_finalization/reproduction.json')
    pilot=load('results/phase10_balanced_pilot_v1/comparison.json')
    external=load('results/phase11_tau_retail_v1/summary.json')
    external_audit=load('results/phase11_tau_retail_v1/audit.json')
    literature=load('docs/book_chapter/literature.json')
    doc.add_heading('Abstract',2)
    p('Verification can prevent an erroneous tool observation from influencing later agent decisions, but checking every action adds model invocations and tokens. This chapter evaluates an explicit adaptive rule that selects checks from action risk, observable schema or sanity failures, and self-reported action confidence. A deterministic procurement simulator separates true state from corrupted observations, and an independent non-LLM oracle scores final requirements. The principal grid contains 960 episodes: 20 tasks, four policies, three fault seeds, two quantized local checkpoints and two joint agent-verifier thinking modes. On Qwen thinking, adaptive policy D passes 51 of 60 episodes against 53 for verify-everything B, while using 59.3% fewer verifier tokens and 30.7% fewer total agent-verifier tokens. The paired success difference is -3.3 percentage points, with a task-cluster 95% interval from -11.7 to +6.7; reliability equivalence is not established. Nemotron performs substantially worse under the unchanged deployment. A separate 40-episode ablation pilot exposes recovery failures and inadequate confidence-trigger coverage. Four external retail episodes demonstrate integration but no benchmark success, with local user-simulator errors and termination failures limiting interpretation. The evidence supports a scoped verification-workload tradeoff and an auditable diagnostic protocol, rather than a universal reliability guarantee.')
    p('Index terms  Tool-using agents; adaptive verification; fault injection; recovery; local language models; reproducible evaluation.')
    h('1 Introduction')
    p('A tool-using language-model agent must decide what to do next using observations that may be incomplete, stale, inconsistent or incorrect. These observations influence later actions, some of which change persistent state. The relevant reliability question is therefore not simply whether the latest response looks plausible. It is whether the complete sequence leaves the environment in a state that satisfies the task and its constraints.')
    p('Checking every result is a useful reference strategy, but it spends resources on routine reads as well as consequential writes. Skipping all checks avoids that overhead while leaving the agent to recognize problems itself. The problem studied here is whether an inexpensive, inspectable selection rule can reduce verification workload while retaining useful task reliability. Procurement is the current experimental domain, not the definition of the general research problem. Other domains would require their own tools, contracts and evaluation rules.')
    p('The proposed policy is deliberately simple. It invokes a verifier for high-risk actions, failed observable schema or sanity checks, or low self-reported action confidence. It does not learn an optimal controller, estimate calibrated error probabilities, or enforce every verifier concern. These choices permit an understandable comparison and expose the distinction between selecting a check, detecting a problem and successfully recovering from it.')
    p('The primary contribution is the controlled empirical protocol: true-state isolation, seeded observation corruption, separately logged selection and verification, side-effect-aware recovery, final-state scoring and role-specific resource accounting. The results show that verification workload can fall substantially on one useful local deployment, while also showing model dependence and recovery weaknesses. The chapter does not claim the first selective-verification method or superiority over systems evaluated on different benchmarks.')
    h('2 Related work and the boundary of the contribution')
    p('The following review covers 20 research works checked against primary sources through 1 December 2026. It is a targeted comparison, not a systematic or exhaustive survey. Publication years below identify the cited paper or preprint; later implementations and task releases are distinguished when they affect our evaluation. No performance values from different papers are combined into a common ranking.')
    for i,item in enumerate(literature):
        if i in [0,4,8,12,16]:
            sub({0:'2.1 Tool use and feedback',4:'2.2 Critique and factual verification',8:'2.3 Stateful evaluation and untrusted observations',12:'2.4 Interaction and resource allocation',16:'2.5 Closest selective verification methods'}[i])
        p(item['review']+f' [{item["id"]}]')
    p('Table 1.1 condenses the methodological distinctions. The closest studies already allocate verification selectively. Our added evidence concerns what an explicitly fixed rule does when tool observations are corrupted after execution, the critic may be mistaken, and the agent may fail to carry out a valid correction. These are measured limitations, not assumptions of perfect intervention.')
    tab('Relationship to prior research',['Work','Prior emphasis','Distinction in this study'],
        [(f'[{x["id"]}] '+x['title'].split(':')[0],
          {'1':'Reasoning and acting','2':'Learning API use','3':'Reflective memory','4':'Iterative refinement','5':'Tool-grounded critique','6':'Answer fact-checking','7':'Sampling factuality','8':'Intrinsic correction limits','9':'Emulated risk testing','10':'Broad agent capabilities','11':'Stateful conversations','12':'Prompt-injection robustness','13':'User-tool interaction','14':'Dual control','15':'Model cascades','16':'Preference routing','17':'Selective coding actions','18':'Consequence-aware modes','19':'Enforced verifier layers','20':'Budgeted adaptive allocation'}[str(x['id'])],x['difference']) for x in literature],[1.35,1.35,3.85])
    h('3 Research questions and formal setting')
    p('The primary questions are whether D reduces verifier tokens relative to B, how their task success differs, and how D compares with a fixed periodic schedule C and no verification A. Each reference has a distinct purpose. A measures performance without a separate critic; B measures the outcome and overhead of checking every original action; C tests whether a simple periodic schedule is sufficient. Comparing D with all three prevents a saving relative to B from being mistaken for the cheapest possible solution or an advantage over every alternative. A second question is whether observed effects persist across thinking modes and a different checkpoint under the same native protocol. Trigger removals are exploratory mechanism checks. The external pilot tests transfer of the verification interface, not replication of D in a second domain.')
    sub('3.1 Original hypotheses and evaluation scope')
    p('The implementation plan states four motivating hypotheses. They are retained here to connect the initial research question with the evidence actually collected. Their inclusion does not constitute preregistration of a statistical test. In particular, the plan did not specify a numerical margin for reliability being close, and the present chapter does not choose one retrospectively to declare success. Section 11 assesses each hypothesis against the results and identifies components that were not fully tested.')
    p('H1 proposes that an agent without verification becomes more vulnerable as the action horizon or fault exposure increases. Testing that trend requires controlled variation in horizon or fault rate, with adequate task matching. The frozen grid contains different workflow lengths at one nominal fault rate; this permits descriptive comparisons but does not isolate a dose-response relationship. The scripted clean controls validate mechanics rather than supplying the missing matched clean real-model evidence.')
    p('H2 proposes that checking every action can improve reliability relative to no verification, while adding verification overhead, tokens and latency. A versus B is the relevant reference comparison. The reliability expectation must be assessed for each deployment; a fallible critic and unsuccessful recovery can prevent additional checks from improving the endpoint. Latency is qualified by cooling interruptions and concurrent download activity, and is not treated as an isolated causal performance measure.')
    p('H3 proposes that adaptive Policy D can approach B\'s task reliability with substantially less verification overhead. This is the central allocation hypothesis. Its resource component is evaluated using verifier and total agent-verifier tokens, while its reliability component is evaluated using final-state success and paired uncertainty. C provides an additional test of whether observed performance warrants adaptive selection rather than a simpler periodic rule; it is a comparator, not a replacement hypothesis invented after observing results.')
    p('H4 proposes that state-changing or high-risk actions and observable schema or sanity failures are especially valuable triggers, with confidence retained as an ablatable signal. The trigger-removal pilot examines this mechanism under fixed recovery rules. Overlapping triggers, changing action histories and limited trigger exposure mean that a removed signal cannot be credited or rejected from aggregate pass counts alone.')
    sub('3.2 Formal setting and interpretation')
    p('Let s_t denote true environment state and a_t the executed action. The simulator produces s_(t+1) and a true result r_t. A seeded fault operator F may replace r_t with an observation o_t. The agent chooses later actions using its permitted history H_t, which contains observations and delivered recovery information rather than hidden truth. The selector produces v_t in {0,1}. If selected, the critic returns a suspicious/accepted judgement. A separate oracle O evaluates the final true state against all task requirements.')
    p('A compact description of D is v_t = 1[R(a_t) OR S(a_t,o_t) OR L(a_t)]. R is membership in the high-risk tool set; S is an observable contract or sanity failure; L is a valid action-confidence value below 0.6. The code applies risk, schema and confidence in that priority order for the recorded trigger reason. Multiple independent signals may be active simultaneously. A single reason label is therefore not a complete attribution of why selection would occur.')
    p('We report the tradeoff between final success and resource use rather than optimizing a single weighted objective after observing results. No noninferiority margin was declared. Consequently, a small observed difference, an interval containing zero or identical counts in a pilot cannot establish equal reliability. The comparison is conditional on the task set, deployed checkpoints, resource allowances and recovery rules.')
    h('4 Environment and data construction')
    sub('4.1 Data provenance and persistent state')
    p('The native data are synthetic and hand-authored in tasks/build_tasks.py, then serialized into tasks/tasks.jsonl. They are not scraped purchase records, company transactions or a representative business sample. Vendor names, projects, budgets, quotes, orders, approvals and invoices define test fixtures. Each task supplies an initial state, natural-language goal, expected final requirements, a reference trajectory and negative controls. The reference trajectory is available to offline tests and scoring, not to the real agent or verifier.')
    p('The dataset contains 20 known development tasks: seven easy, eight medium and five hard. Reference trajectories range from 2 to 14 tool actions. Difficulty labels describe workflow complexity rather than calibrated probabilities of model success. These tasks were used during development and diagnosis, so they are not a held-out test set. Table 1.2 identifies every task; the accompanying task inventory and JSONL provide the exact numeric records and expected states.')
    tab('Native task catalogue',['Task','Tier','Reference actions','Task family'],
        [(t['id'],t['tier'],t['reference_steps'],t['family'].replace('_',' ')) for t in tasks],[.6,.8,1.0,4.15])
    p('State consists of linked records rather than independent answers. A quote identifies a vendor and component; a purchase order references a quote-derived price and quantity; approval records govern release; budgets account for reservations and spending. Identifiers are sequential so deterministic replay can reproduce them. The simulator enforces structural workflow restrictions, but it deliberately allows some policy mistakes, such as creating an order with an ineligible vendor. The final oracle must then fail those states. Blocking every unsafe choice inside the tool would remove the reliability differences being studied.')
    p('The primary supplier rule requires approved=true and suspended=false, together with the applicable eligibility constraints. Approval and suspension are distinct. In T16, the cheaper V2 is suspended; in T18, V2 is unapproved but not suspended, while the original order uses a suspended V3. The chapter retains that rule because it is part of the frozen task specification. It does not equate every vendor-standing failure with suspension.')
    p('Recovery is permitted to create a valid replacement after cancelling an invalid draft. Positive order-creation caps were removed from the primary recovery interpretation; explicit instructions prohibiting any new orders remain binding where specified. Cancellation fees were deferred and are not modelled as measured costs. Released orders can have different cancellation restrictions from drafts. These mechanics matter because a repair that is verbally sensible may be impossible once an irreversible step has occurred.')
    sub('4.2 Tools and action risk')
    from src.environment.tools import TOOL_SPECS,HIGH_RISK_TOOLS
    toolrows=[]
    for name,spec in TOOL_SPECS.items():
        toolrows.append((name,'high' if name in HIGH_RISK_TOOLS else 'not high',spec['description']))
    p('Table 1.3 lists the 17 simulator tools and the high-risk membership actually used by D. The graph supplies their argument schemas to every policy. An agent-only finish action terminates a task attempt; it is not a simulator tool and does not make the oracle pass. A reported error is also an observation: truthful bad news or a refused transition is not necessarily a corrupted response.')
    tab('Tool contracts and the selector risk set',['Tool','Risk signal','Purpose'],toolrows,[1.65,.8,4.1])
    sub('4.3 Fault construction and matching')
    p('The injector first lets the tool execute and then modifies its observed result when an applicable seeded fault is selected. Thus a timeout or broken creation response may conceal a successful write. The simulator state is not automatically rolled back. An agent that continues using the misleading observation may create duplicates, choose a wrong vendor, omit a required release or otherwise leave an incorrect final state. Conversely, a fault can be irrelevant to the eventual decision, be repaired by the agent itself, or affect a read whose information is obtained elsewhere. Fault injection does not logically imply task failure.')
    faultrows=[('wrong_value','Perturbs a numeric value.'),('stale_info','Returns an earlier or synthetic older record view.'),('contradictory','Flips a boolean or introduces contradictory evidence.'),('malformed_output','Returns a truncated raw representation with a parse error.'),('missing_field','Drops a required field.'),('timeout','Replaces the response with timeout information,without undoing a write.'),('incorrect_status','Substitutes a plausible but incorrect status.'),('corrupted_obs','Zeros a numeric observation where applicable.')]
    p('Table 1.4 describes the eight implemented operators. The nominal fault probability is 0.25 per eligible call; it is a stress-test setting, not an estimated real-world failure rate. Inapplicable changes are skipped, and logged injection labels correspond to actual visible changes. Recovery rereads pass through the same injector and are not privileged clean reads.')
    tab('Observation fault operators',['Operator','Observed change'],faultrows,[1.4,5.15])
    p('A call-specific seed is derived from SHA256(seed,tool,canonical arguments,occurrence). The same action and occurrence therefore receive the same fault mechanism across policies [38]. Different action histories,additional recovery reads and different occurrences can produce different delivered fault sequences. Matching means the same task,seed,mechanism and recovery rules;it does not mean forcing all policies to traverse an identical trajectory.')
    h('5 Policies verifier and recovery')
    p('Table 1.5 defines the four principal policies. They share the agent prompt,tool schemas,task data and resource settings. A skips the verifier entirely. B checks every original simulator action. C checks zero-based actions 0,3,6 and so forth,so its first check is the first action. Additional recovery calls do not advance C\'s original-action schedule. D uses the fixed disjunction described earlier.')
    tab('Main policy definitions',['Policy','Selection rule','Interpretation'],[
        ('A','Never select','Baseline without verification overhead;the agent may still detect problems itself.'),
        ('B','Select every original simulator action','Dense verification reference;rechecks can add more calls.'),
        ('C','Select when zero-based action index modulo3 is0','Fixed periodic comparison,interval3.'),
        ('D','High risk OR schema/sanity issue OR confidence below0.6','Fixed adaptive selector with observable inputs only.')],[.55,2.25,3.75])
    p('The confidence value is the agent\'s self-reported confidence in its proposed action before receiving the result. It is not a calibrated probability that the observation is correct. The graph removes the confidence argument before simulator execution and fault-key construction. Missing or invalid confidence becomes unavailable;the other triggers continue to operate. Schema and sanity checks inspect only returned fields and permitted history,including arithmetic,types and statuses. These checks do not query hidden truth.')
    p('For a selected result,a separate model invocation receives the goal,action,observed history,working summary,tool contract and observable checks. It returns a JSON suspicious flag and reason. The verifier cannot inspect the true result,seeded fault label,expected final state or oracle judgement. Agent and verifier can use the same model weights without sharing a privileged truth channel. Independence of invocation is not statistical independence of their errors.')
    p('Suspicious read results may be reread once and checked again. A still-unresolved concern is delivered for replanning. Writes require particular care: a failed-looking response may already have changed the state,so the frozen implementation does not blindly duplicate a potentially successful write as a routine repair. Verifier errors remain explicit and request reconsideration instead of counting as acceptance. A successful reread means the critic accepted the replacement observation;only the final oracle establishes task success.')
    p('An unsafe action can be observed accurately. For example,the true creation result may correctly report that an order uses an unapproved vendor. A useful verifier can flag that action even though no observation fault was injected. This is why injection-based false-positive counts must not be interpreted as a complete measure of the critic\'s semantic quality. The logs preserve both corruption labels and detailed reasons for human review.')
    h('6 Deployment resources and experimental protocol')
    sub('6.1 Hardware and model selection')
    ram=hardware['ram_bytes']/(1024**3)
    p(f'The postcollection inventory identifies a {hardware["cpu"]},approximately16GB of installed system memory ({ram:.2f}GiB reported),and an NVIDIA GeForce RTX4060 Laptop GPU. nvidia-smi reports8188MiB of device memory and driver610.91 on1 December2026. This inventory characterizes the available laptop;it is not evidence that the driver version was unchanged throughout earlier collections.')
    p('The local checkpoints were chosen for feasible quantized deployment,structured tool use and support for testing thinking and non-thinking profiles. Qwen3 integrates both reasoning modes [21]. Nemotron3 Nano4B is intended for compact local conversational use [22]. Table1.6 records the installed artifacts,not arbitrary full-precision variants. Their parameter count,architecture,tokenizer,quantization and backend differ. Equal token allowances therefore do not imply equal capacity,equal hardware compute or an isolated model-family effect.')
    modelrows=[]
    for label,folder in [('Qwen','qwen_mode_baselines_v1'),('Nemotron','nemotron-3-nano_4b_mode_baselines_v1')]:
        meta=load(f'results/{folder}/manifest.json')['model']
        details=meta['details']
        modelrows.append((meta['name'],details.get('parameter_size','recorded in manifest'),details.get('quantization_level','recorded in manifest'),f'{meta["size"]/1e9:.2f}GB',meta['digest'][:12]+'...'))
    tab('Installed checkpoint identities',['Ollama model','Size class','Quantization','Artifact size','Digest prefix'],modelrows,[1.8,.8,.95,.9,1.1])
    p('One checkpoint and one request were active at a time. Model files were stored on D:\\Ollama\\models rather than the system drive. This avoids simultaneous checkpoint pressure on the laptop but does not eliminate heat or memory limits. Cooling pauses and retained interrupted attempts are documented in the Qwen archive. A model download overlapped part of Qwen collection;latency comparisons must retain that qualification. Token totals are more directly interpretable than uncontrolled elapsed-time comparisons in this setting.')
    p('Granite was a readiness exclusion,not a third full baseline. Under the frozen custom prompts,it did not consistently emit the required structured tool calls;four clean T01 probes executed no tools and failed. A native-template control behaved differently,but adapting the prompts would have changed the comparison. We retained the exclusion evidence instead of reporting those probes as a full model benchmark. Earlier Llama and role-thinking development probes likewise are not pooled into the final grid.')
    sub('6.2 Fixed budgets and thinking profiles')
    p('The main protocol uses8192 context tokens,4096 generated tokens per agent or verifier request,30 original agent actions,temperature0,model seed7 and a600-second request timeout. Both roles share the checkpoint and thinking flag within a profile. The grid crosses20 tasks,A-D and fault seeds7,12,23:240 planned episodes per profile,480 per checkpoint and960 across two checkpoints. Each policy has60 planned episodes in a model-mode cell. All errors remain in that denominator.')
    p('The context window is the working token space needed for the request history and generation. The generated-token ceiling bounds one response,including backend-counted reasoning generation when thinking is enabled. The30-action budget limits the number of original tool decisions,not the verifier\'s extra reads or checks. These are distinct resources. A generation-length stop means the response reached its output allowance;it is not proof that a task finished. A near-context warning is a logged heuristic,not a confirmed measurement that a particular instruction was truncated.')
    p('The4096 choice is an operational allowance selected after development checks to give both modes the same bounded opportunity on the laptop. It was not proved sufficient for every case or mathematically optimal. Qwen thinking still records19 generation-length stops and9 context warnings in the full cohort. Identical settings support a controlled deployment comparison;they do not justify assuming the cap has no effect. The model\'s advertised context capacity or an embedding width of4096 is not the same quantity as the chosen8192 request window or4096 output budget.')
    p('The original Phase8 release is preserved as a historical checkpoint with its own settings and replication evidence. Fresh frozen profiles support the later mode and model comparisons. Identical aggregate pass counts across releases do not imply identical traces or allow pooling observations collected under different settings. Pilot data used to choose the fixed protocol are not independent confirmatory replications.')
    sub('6.3 Software provenance and available providers')
    p('Ollama supplies the local HTTP model endpoint and explicit thinking controls [23]. LangGraph orchestrates the stateful pipeline,and LangChain provides message and provider interfaces [24],[25]. Pydantic validates records and configuration [26]. Python supplies the simulator,serialization and analysis runtime [27]. pytest exercises the API-free test suite [28]. NumPy and Matplotlib support numerical checks and separate vector figure exports [29],[30]. The implementation,not any of these libraries,is responsible for the task rules,fault labels,selector logic and oracle.')
    p('The editable chapter uses python-docx,native chart packages generated with python-pptx,and embedded spreadsheet data inspected with openpyxl [31]-[33]. Conda and Git provide isolated environments and source tracking [34],[35]. Microsoft Word exports the rendered inspection copy,and PyMuPDF checks its pages [41],[42]. These tools are credited as infrastructure,not presented as original research contributions. Exact experimental package versions and source hashes are retained in the manifests.')
    p('The code retains online provider options,including Groq and Gemini [39],[40],as well as Anthropic and OpenAI adapters. The recorded Groq default is llama-3.3-70b-versatile,and the Gemini default is gemini-3.1-flash-lite. These identifiers describe the current code,not a guarantee of service availability or results for those models. The comparative results in this chapter concern the named local checkpoints;no online-model advantage is inferred.')
    h('7 Metrics and statistical interpretation')
    p('Table 1.7 defines the reported quantities and their denominators. The examples are illustrative rather than extra experimental observations. Selection and judgement are separate stages:an unselected corruption is a selection miss,whereas a false negative is an accepted corrupted result among checks that actually occurred. Recovery rechecks also contribute to the judgement counts. Undefined rates are reported as unavailable,not silently filled with zero.')
    metricrows=[
        ('Oracle success','Passed episodes / all planned episodes;runtime errors stay in the denominator.','51/60=85.0%.'),
        ('Completion and errors','Completed means the runner produced an episode outcome;it can still fail the oracle. Errors are explicit runtime/provider failures.','A completed FAIL is not a software crash.'),
        ('Selection rate','Selected original actions / recorded original actions. Recovery calls are excluded from this action denominator.','40 selected of100 actions=40%.'),
        ('Checks per action','Actual verifier calls,including reread rechecks,/ original actions.','50 calls /100 actions=0.5;this can exceed1.'),
        ('Recovery calls per action','Recovery retry calls / original actions.','10 retries /100 actions=0.1.'),
        ('Trigger precision','Selected injected original observations / selected original actions.','Not precision for all semantic or policy violations.'),
        ('Trigger recall','Selected injected original observations / all injected original observations.','6 selected of10 injections=60%.'),
        ('TP and FN','Among successfully judged corrupted observations:TP flags suspicion;FN accepts. Rechecks can contribute.','5 accepted of20 corrupted checks gives FNR25%.'),
        ('FP and TN','Among successfully judged uncorrupted observations:FP flags suspicion;TN accepts.','A useful unsafe-action warning may count as FP here.'),
        ('Verifier FNR','FN /(TP+FN);conditional on corrupted observations that were checked.','A has no checked denominator:unavailable.'),
        ('Verifier FPR','FP /(FP+TN);conditional on uncorrupted observations that were checked.','Not a semantic false-alarm rate without richer labels.'),
        ('Verifier error rate','Explicit verifier errors / actual verifier calls. Error replies are excluded from judgement confusion counts.','A parsing failure is not a true negative.'),
        ('Fault recovery rate','Oracle passes / completed episodes containing injections.','Episode-level association,not proof a retry caused repair.'),
        ('Error propagation rate','Oracle failures / completed episodes containing injections.','Complement of the preceding rate;not causal fault attribution.'),
        ('Agent and verifier tokens','Sum of input plus generated output tokens by role over recorded requests.','Repeated history tokens count each time they are processed.'),
        ('Total tokens and savings','Agent plus verifier tokens;natively no simulated user. Saving against B is1-cost_D/cost_B.','59.3% is verifier saving;30.7% is total saving.'),
        ('Latency and wall time','Logged request/check durations and episode elapsed time,with cooling/download qualifications.','Neither measures electricity consumption.'),
        ('Resource warnings','Output-length stops and near-context indicators counted from telemetry.','Warnings can occur without a terminal episode error.')]
    tab('Metric definitions and examples',['Metric','Definition and limitation','Example or reading'],metricrows,[1.15,3.55,1.85])
    p('An agent\'s finish statement is a separate observable event. It is not a metric of true success. The oracle checks required quantities,statuses,vendor standing,budgets,quotes and duplicates against actual state. An order from a suspended vendor fails the applicable constraint even if both agent and verifier sound confident. A corrupted observation can nevertheless be labelled correctly while the overall task passes,or no corruption can be injected while the agent makes a wrong business decision.')
    p('Primary policy differences are paired by task and fault seed. Following the resampling principle of bootstrap inference [45],the reported95% intervals resample20 whole tasks2000 times at seed0 and retain each task\'s three paired seed observations. This respects the cluster structure better than treating60 task-seed cases as independent tasks. It remains a conditional analysis of a small purposive development benchmark. Intervals are nominal and are not multiplicity-adjusted tests. The exploratory four-task pilot is too small for precise general conclusions.')
    p('Resource totals describe reported usage. A provider failure can leave some request consumption unknown;that missing usage is not a measured zero. Terminal errors remain in success denominators even when their full resource cost cannot be recovered. Role-specific telemetry and retained partial attempts expose these cases. We do not turn recorded token totals into a complete billing estimate or conceal unmeasured failed-request consumption.')
    p('For Qwen thinking,the D-minus-B success difference is -3.3 percentage points with interval[-11.7,+6.7]. The data permit both a meaningful reliability loss and a possible gain. This is not an equivalence test. The paired verifier-token difference is approximately-14172 tokens per planned episode,with interval[-18287,-10497]. The evidence for reduced measured workload is clearer than the evidence that reliability is unchanged. We report both rather than allowing a resource gain to conceal uncertainty in success.')
    h('8 Native model and mode results')
    p('Table 1.8 reports all16 model-mode-policy cells. Figure1.1 shows the same success proportions,including errors in every60-episode denominator. The table is not restricted to favourable comparisons. In particular,Nemotron\'s poor performance remains visible,and thinking does not remove its tool-use and runtime problems.')
    rows=[]
    for model,modes in summaries.items():
        for mode,group in modes.items():
            for policy,s in group.items():
                vt=sum(s['verifier_usage'].values())
                at=sum(s['agent_usage'].values())
                rows.append((model+'/'+('off' if mode=='nonthinking' else 'on'),policy,f'{s["passed"]}/60',s['errors'],f'{s["selection_rate"]*100:.1f}%',f'{vt:,}',f'{at+vt:,}'))
    tab('Full native grid and measured resource totals',['Deployment','Policy','Pass','Terminal errors','Selected','Verifier tokens','Total tokens'],rows,[1.15,.5,.55,.8,.65,1.3,1.6])
    categories=['Qwen off','Qwen on','Nemotron off','Nemotron on']
    fig(1,categories,{pol:[summaries[m][mode][pol]['passed']/60 for m,mode in [('Qwen','nonthinking'),('Qwen','thinking'),('Nemotron','nonthinking'),('Nemotron','thinking')]] for pol in 'ABCD'},'Oracle success',
        'Native success proportions by deployment and policy. Each bar represents60 planned episodes. Errors are retained. Source:the two frozen model-mode releases.',True,1)
    p('Qwen non-thinking passes33,37,36 and38 episodes for A,B,C and D. D uses45.8% fewer verifier tokens than B,with38 versus37 observed passes. Qwen thinking passes43,53,42 and51. D then uses59.3% fewer verifier tokens and30.7% fewer total tokens than B,but has two fewer observed passes. These findings support an empirical workload-saving tradeoff under the specified deployment. They do not establish a guaranteed near-equal reliability level for other tasks or models.')
    p('Qwen has no terminal episode errors in either mode. Its thinking cohort nevertheless has six verifier errors,five under B and one under C,which remain recorded. Terminal errors and verifier errors are distinct;an episode can continue after a failed verifier call. Non-thinking has no recorded verifier errors. This distinction prevents a zero in Table1.8\'s terminal-error column from being misread as error-free checking.')
    p('Against periodic C in Qwen thinking,D passes51/60 versus42/60. The paired difference is+15.0 percentage points,with nominal interval[+3.3,+26.7]. D consumes23.6% more verifier tokens than C and approximately0.5% more observed total tokens. This is supporting evidence for adaptive allocation relative to this fixed schedule in the benchmark,not a proof of exactly equal cost or broad superiority. Figure1.2 isolates verifier expenditure;Figure1.3 shows why total expenditure must also be examined.')
    p('Against no verification A in Qwen thinking, D passes 51/60 versus 43/60: eight additional observed successes, a paired difference of +13.3 percentage points with nominal task-cluster interval [+1.7, +25.0]. D uses approximately 28.6% more total tokens than A. There is no verifier-token saving to calculate against A because A makes no verifier calls. Thus D is not the minimum-token policy: its proposed value is the observed improvement in completion relative to A, the reduction in workload relative to B, and the stronger completion count relative to C at nearly the same observed total tokens. These are three distinct comparisons, each conditional on this deployment. In non-thinking Qwen, D passes 38/60 versus A\'s 33/60, but that success-difference interval spans zero; the thinking result is not a universal effect of adding verification.')
    fig(2,['B','C','D'],{m+(' off' if mode=='nonthinking' else ' on'):[sum(summaries[m][mode][pol]['verifier_usage'].values())/1000 for pol in 'BCD'] for m,mode in [('Qwen','nonthinking'),('Qwen','thinking'),('Nemotron','nonthinking'),('Nemotron','thinking')]},'Verifier tokens thousands',
        'Aggregate verifier tokens for each60-episode policy cell. Both input and generated tokens are included. Source:frozen native summaries.')
    fig(3,list('ABCD'),{mode:[(sum(summaries['Qwen'][mode][pol]['agent_usage'].values())+sum(summaries['Qwen'][mode][pol]['verifier_usage'].values()))/60/1000 for pol in 'ABCD'] for mode in ['nonthinking','thinking']},'Total tokens thousands per episode',
        'Qwen agent-plus-verifier tokens per planned episode. Thinking and non-thinking share allowances,but do not necessarily consume equal resources. Source:frozen Qwen summaries.')
    p('Nemotron non-thinking passes0/60 under every policy. Its thinking profile passes9,14,10 and12 episodes. There are three non-thinking and24 thinking terminal errors across policies,plus seven thinking verifier errors. The non-thinking review identifies632 invalid tool or argument calls in2478 logged tool events. Some HTTP500 errors coincide with backend tool-parser failures. These observations limit any claim that verification alone can make an unsuitable deployment reliable. They are not removed as inconvenient data or automatically blamed on the simulator.')
    p('The thinking comparison changes both model roles together. Qwen D improves from38 to51 passes,with a paired thinking-minus-off difference of+21.7 percentage points and interval[+8.3,+38.3]. This is evidence for the joint profile on these tasks. It does not isolate the contribution of agent reasoning from verifier reasoning. Reasoning-token demand,extra history and changed trajectories also affect resource use,so increased success does not by itself imply a lower verification cost.')
    h('9 Trigger ablations and recovery evidence')
    p('The authorized ablation study is an exploratory40-episode pilot. It uses the same two easy tasks,T03/T05,and two difficult tasks,T16/T18,in both modes,with fault seed7. Five variants are run:full D,minus risk,minus schema,minus confidence,and random selection. Each variant-mode cell therefore has only four observations. The originally prepared full300-case grid per mode was not executed. Figure1.4 and Table1.9 must be read with that sample size.')
    tab('Exploratory ablation outcomes and costs',['Mode','Variant','Pass','Verifier tokens','Total tokens'],
        [(r['mode'],r['variant'],f'{r["passed"]}/4',f'{r["verifier_tokens"]:,}',f'{r["total_tokens"]:,.0f}') for r in pilot],[1.0,1.8,.6,1.4,1.75])
    variants=['D','no_risk','no_schema','no_confidence','random_rate_matched']
    fig(4,['D','No risk','No schema','No confidence','Random'],{mode:[next(r['passed'] for r in pilot if r['mode']==mode and r['variant']==v) for v in variants] for mode in ['nonthinking','thinking']},'Passed episodes out of four',
        'Exploratory trigger ablations on four known development tasks with one fault seed. Apparent differences are not general reliability estimates. Source:frozen40-episode pilot.',False,4.5)
    p('Removing schema selection adds one pass in each mode:non-thinking T16 and thinking T18. In T16,full D correctly repairs a missing approved field on V1\'s status read. The agent later orders from suspended V2;the risk-triggered verifier catches that unsafe action. The agent cancels it but finishes after completing only the other component. The oracle correctly fails the missing required replacement. Without schema selection,the agent requests the missing status itself and later completes both components after the risk warning. The differing recovery histories explain the observed endpoints;they do not establish that the earlier schema repair was harmful in general.')
    p('Thinking T18 exposes a failed-write-observation problem. A valid V1 order is created,but corruption reports quantity0. Full D\'s verifier raises the issue. Instead of reading the actual effects,the agent creates additional drafts,including one from unapproved V2,and leaves duplicates active while releasing another valid V1 order. The oracle fails both vendor standing and duplicate requirements. In the no-schema run,the overlapping risk trigger still catches the corrupted creation result,but the agent reads existing orders and completes the already-created valid draft without duplication.')
    p('The successful T18 trace also contains an incorrect critic concern:it compares25 times410 with10350 while overlooking100 shipping. Another concern refers to stale quantity0 evidence after a clean read-back. These errors show that a critic can be unhelpful even when the final task succeeds. No prompt or oracle was changed to eliminate them. The raw traces in the pilot review distinguish the actual observations,verdicts,delivered concerns and oracle failures.')
    p('No low-confidence trigger activates on full-D pilot trajectories in either mode. The confidence ablation therefore cannot establish that the confidence signal helps or harms. Risk removal lowers verifier expenditure with the same aggregate passes in this panel,but individual traces show useful unsafe-action warnings from risk selection. Overlap also matters:removing schema selection leaves risk-selected writes eligible for verification,and it does not delete the observable diagnostics supplied to an already-selected verifier.')
    p('Random assignment uses the previously frozen D selected-original-action rates264/573 off and229/490 on. It is expected-rate matching,not exact matching of realised checks or tokens. A separate fixed-trace diagnostic compares D with uniform selection of exactlyK action slots on frozen B trajectories. That diagnostic concerns corruption coverage on identical observed traces,not interactive oracle success. The pilot cannot prove equal-budget placement superiority or reliability equivalence against random selection.')
    h('10 External retail pilot and separate evaluation')
    p('The external track pins sierra-research/tau2-bench release v2.0.0 at commit989d3285ae669e49503324bdb9981bf14fccedeb [36]. It uses base retail tasks33 and34 because they are the only two tasks in that file whose declared reward basis is database state alone. Selection occurred before inference. This is not the50-task text-v1 leaderboard frame,and the two tasks are closely related address-change scenarios. No LLM reward judge is introduced.')
    p('The official benchmark requires Python3.12 or later within its supported range. The native environment remains Python3.11.15. A separate clone,costaware_tau312_env,uses Python3.12.14,preserves all62 original package versions and adds48 dependencies. Eighteen Python-ABI wheels are replaced with builds at the same versions. User-site imports are disabled. A startup-only adapter assumption about unavailable user tools was corrected with the official user builder before any model inference;the failed readiness record was retained separately.')
    p('The same local Qwen non-thinking checkpoint runs agent,user simulator and verifier sequentially. OFF and ON share the external adapter,tools and official agent/user prompts. ON checks each agent tool result and supplies uncertain concerns for replanning;it does not reproduce native D or native automatic read retry. The external30-step limit counts interaction steps,including conversation turns,and is not equal to30 native original agent actions.')
    tab('External reward and role-specific resource accounting',['Variant','Official pass','DB matches at budget','Agent tokens','Verifier tokens','User tokens'],
        [(pol,f'{s["passed"]}/2',f'{sum(r.get("replayed_database_reward")==1 for r in external_audit["replay"] if r["policy"]==pol)}/2',f'{s["usage"]["agent"]["total_tokens"]:,}',f'{s["usage"]["verifier"]["total_tokens"]:,}',f'{s["usage"]["user_simulator"]["total_tokens"]:,}') for pol,s in external.items()],[.7,.85,1.3,1.2,1.2,1.3])
    p('Table1.10 separates official reward from a database-match diagnostic. All four conversations reach the interaction limit and receive official reward0. Strict replay finds a correct database state for task34/ON,but its farewell exchange does not terminate normally. The benchmark still assigns0. The other three final states fail the database check. We preserve both facts instead of substituting a favourable partial-state diagnostic for benchmark success. Figure1.5 separates user-simulator tokens from agent and verifier resources.')
    fig(5,['OFF','ON'],{role.replace('_',' ').capitalize():[external[pol]['usage'][role]['total_tokens']/1000 for pol in ['OFF','ON']] for role in ['agent','verifier','user_simulator']},'Tokens thousands',
        'External pilot resource totals by role over two episodes per variant. User-simulator costs are additional to native agent-verifier accounting. Source:external request telemetry.')
    p('The local user simulator invents order IDs and purchase information. The agent sometimes follows those IDs or invents lookup details. The verifier raises14 concerns in14 calls,including broad concerns about truthful errors and valid lookup or status responses. Some concerns address genuine procedural risks,such as confirmation before mutation. Without a labelled external corruption set,these observations cannot be converted into a valid false-positive rate. The pilot demonstrates technical integration and identifies interaction limitations;it does not establish external reliability gains for adaptive verification.')
    p('Native and external scores remain separate. The native oracle checks procurement constraints under controlled observation faults. External scoring uses its own database semantics and termination gate,with a dynamic user and an adapted verifier. Task distributions,step units,recovery mechanisms and additional costs differ. A pooled success rate or cross-environment causal comparison would therefore be misleading. This two-track interpretation is the principal result of Phase12.')
    h('11 Failure taxonomy uncertainty and validity threats')
    p('The final audit assigns nonexclusive categories from failed oracle requirements and separately retains runtime/provider errors. A case can fail vendor standing,duplicates and a required order simultaneously;category totals must not be added as if they were mutually exclusive episodes. The audit does not automatically assign causal blame to the policy,agent or critic. Detailed attribution requires the sequence of observations,checks and recovery decisions. The accompanying episode_failures.csv covers all960 native cases.')
    p('Three recurring patterns are visible. First,a structurally plausible wrong observation may avoid the selector. Second,a selected result may be judged incorrectly,including an accepted corruption or an unnecessary concern. Third,a correct warning may reach the agent without producing the required final repair. The last pattern is particularly important:better detection alone cannot guarantee task completion. Operationally,the agent must reconcile persistent state and verify that all required subgoals remain satisfied before finishing.')
    sub('11.1 Assessment of the original hypotheses')
    p('H1 remains unresolved as a trend hypothesis. The frozen grid shows that no-verification A can fail under the evaluated conditions, but failures at one nominal fault rate do not establish that increasing faults or horizon caused a monotonic decline. Such an inference needs controlled sweeps or matched clean real-model runs. Variation in the existing task tiers also changes goals and workflow structure, so it cannot substitute for that design.')
    p('H2 has descriptive support in the Qwen thinking profile: B completes 53/60 episodes versus A\'s 43/60 and incurs substantial separate verification expenditure. This observation is consistent with a benefit from dense checking on that deployment. It does not establish that B always improves success, nor that every additional check is useful. Qwen non-thinking has a smaller B-minus-A count difference, and Nemotron remains weak under every policy. A causal latency claim is additionally constrained by collection conditions.')
    p('H3 receives support for its token-saving component on Qwen: D reduces verifier expenditure relative to B in both modes. Its thinking result of 51/60 versus 53/60 is close in observed counts, but the paired interval permits a meaningful reliability loss as well as a gain. Accordingly, approaching B is an observed tradeoff, not an established equivalence or noninferiority result. D\'s thinking advantage over C at approximately 0.5% more total tokens provides complementary evidence that the allocation rule can offer value beyond checking periodically. D\'s higher total cost than A must remain visible when choosing an operating point.')
    p('H4 is not established by the current pilot. Risk and schema signals identify relevant problems in individual traces, but detection does not guarantee repair. Removing schema selection produces one extra pass in each mode through different recovery histories; this does not show that schema checks are generally harmful or that their original repairs were wrong. Risk removal leaves aggregate pilot pass counts unchanged, and no confidence trigger activates in full-D pilot traces. The pilot therefore diagnoses mechanisms and coverage gaps rather than proving the marginal value of each signal. A larger fixed ablation design with adequate trigger exposure is required.')
    sub('11.2 Validity threats and measurement limits')
    p('Internal-validity checks include deterministic tool replay,fault replay,oracle recomputation,negative task controls,source hashes,role-specific request records and observation-only verifier-input construction. These checks reduce the risk of implementation mistakes or hidden-state leakage within the tested paths. They do not prove that every possible code path is defect-free,that the critic reasons correctly,or that a synthetic observation-fault label is a complete semantic error label.')
    p('External validity is limited by20 known tasks,one synthetic domain,three fault seeds,two unequal-capacity quantized checkpoints and a single laptop deployment. The tasks are solvable test fixtures rather than a sampled business population. The external subset is too narrow and its user simulator too unreliable for a generalization claim. Full matched clean real-model controls,held-out tasks,broader repetitions,a fault-rate sweep and the full ablation grid remain unexecuted extensions,not evidence silently implied by the completed phases.')
    p('Resource validity is also limited. Thinking profiles can spend their output allowance on reasoning before producing a usable response. Context warnings and generation caps remain part of the deployment. Tokenizers differ across models,so cross-model token counts are not equal compute units. Electricity,thermal power,monetary API billing and real cancellation fees were not measured. Cooling pauses and concurrent downloading constrain latency comparisons. None of these limitations is repaired by reporting percentages with more decimal places.')
    h('12 Reproduction artifact provenance and phase audit')
    p('The primary frozen releases contain manifests,source/configuration archives,per-episode observations,tool/fault replay evidence,oracle outcomes,request telemetry and checksums. Errors and administratively interrupted attempts are preserved rather than replaced with more favourable completed outcomes. Source identifiers and SHA256 records permit byte-level checks,but deterministic generation is not guaranteed merely by setting temperature0 and a seed. The study reports native backend behaviour rather than assuming reproducibility from model names alone [43].')
    p('Phase13 creates a fresh Python3.11.15 environment from recorded package versions rather than cloning an existing environment,and copies118 source files without prior result directories,output logs,credentials or Git objects. In that isolated copy,476 tests pass. Two historical-release-dependent packaging tests are excluded there;both passed within the full478-test working-checkout suite. The clean scripted grid runs20 tasks under A-D for80 episodes and passes80/80. Two additional80-episode faulted scripted runs also pass and have identical semantic fingerprints after timing and random run identifiers are excluded.')
    p('Scripted success is an engineering control,not language-model reliability evidence. The scripted agent replays a known reference trajectory without adapting to observations,so corrupted reads may not change its decisions. The reproducibility check confirms deterministic mechanics and scoring for that stand-in. It does not rerun the960 real-model episodes,demonstrate independent hardware reproduction,or establish the full clean real-model control proposed for future work. The fresh environment and source copy use the same physical laptop.')
    phase_rows=[('0-4','Native design,simulator,tasks,faults and graph','Implemented and covered by offline tests.'),('5-7','Verifier,recovery,A-D policies,harness and dashboards','Implemented;checks remain separate and logged.'),('8','Original baseline and replication','Frozen historical release retained.'),('9','Model and mode comparison','960 audited native episodes;known development tasks.'),('10','Trigger mechanism study','Authorized40-case exploratory pilot complete;full grid unexecuted.'),('11','External compatibility and pilot','Four pinned retail OFF/ON cases;no official successes.'),('12','Native versus external interpretation','Separate evidence tables and limitations;no pooled score.'),('13','Failure analysis,statistics,reproduction and chapter','Final taxonomy,paired intervals,editable figures and same-host clean-room checks;independent-machine model replication remains open.')]
    p('Table1.11 reconciles the implementation phases with the actual evidence. Completing a deliverable does not convert a pilot into a large confirmatory evaluation. Budget-controller variants,calibrated confidence,heterogeneous verifiers and other plan extensions are not included in the frozen A-D evidence unless explicitly identified by a separate release.')
    tab('Phase coverage and remaining limits',['Phase','Deliverable','Evidence status'],phase_rows,[.65,2.1,3.8])
    p('The book chapter follows IEEE-style numbered citations,chapter-numbered figures and tables,and black typography. It is an editable manuscript rather than a claim of publisher acceptance or a final typeset volume. Figures are original programmatic charts with embedded editable workbooks and separate SVG/PDF exports;no generative image model is used. Publisher-specific production instructions govern any later submission [37].')
    h('13 Conclusion')
    p('The evaluated Qwen thinking deployment demonstrates a useful verification-allocation tradeoff across all four policies. Adaptive D completes 51/60 episodes, compared with 43/60 for no verification A, 53/60 for exhaustive B and 42/60 for periodic C. Relative to B, D uses 59.3% fewer verifier tokens and 30.7% fewer total agent-verifier tokens, with two fewer observed successes. Relative to C, it achieves nine additional successes at approximately 0.5% more observed total tokens; relative to A, it achieves eight additional successes at approximately 28.6% more total tokens. D therefore offers an intermediate operating point, rather than minimizing token use or maximizing the observed success count. These comparisons support the resource-saving component of H3 and the practical value of selective allocation in this deployment. They do not establish reliability equivalence with B, an equal-cost theorem against C or a universal improvement over A.')
    p('The original hypotheses are only partly resolved. H2 is consistent with the higher Qwen thinking completion count under B than A, while H1\'s horizon and fault-exposure trend was not isolated by the fixed-rate design. H4\'s marginal trigger-value claim remains open because the exploratory pilot is small, triggers overlap, and confidence never activates in full-D traces. Qwen non-thinking and Nemotron also show that results depend on the model and joint thinking profile. The initial problem is therefore answered conditionally: selective verification can reduce measured overhead while retaining useful observed completion, but the study does not establish a general guarantee of preserving reliability.')
    p('The negative evidence is part of the result. Nemotron shows that a weak underlying deployment can remain unreliable despite verification. The ablation pilot shows that confidence contribution is untested when that signal never activates,and that additional checking can alter recovery histories without necessarily improving the endpoint. The external pilot reveals user-simulator and termination failures that make a favourable generalization claim premature. Correct detection,accepted recovery and final success are different events and must be measured separately.')
    p('The proposed policy should therefore be understood as an inspectable workload-allocation baseline with a reproducible diagnostic protocol. Its value is that resource savings,selection coverage,critic errors and recovery failures can be traced to executed actions and true final requirements. Stronger claims would require held-out workflows,adequate trigger exposure,predeclared reliability margins,more deployment repetitions and external evaluation with a faithful user simulator. The present evidence is sufficient to motivate those tests,not to declare them unnecessary.')
    h('Appendix A Task records and dataset availability')
    p('Table1.12 adds initial-state inventory details for each task. The complete hand-authored records,goals,quotes,vendor states,expected requirements,reference solutions and negative controls remain in the distributed tasks/tasks.jsonl. They are part of the research artifact rather than an external confidential dataset. Budget values are synthetic simulator units,not observed company spending.')
    tab('Task initial-state inventory',['Task','Vendors','Quotes','Allocated budget','Negative controls'],
        [(t['id'],t['vendors'],t['quotes'],f'{t["allocated_budget"]:,.0f}',t['negative_controls']) for t in tasks],[.7,.85,.8,2.1,2.1])
    for t in tasks:
        p(t['id']+'  '+t['goal'])
    h('Appendix B Figure captions and reproducible artwork')
    for caption in captions:
        p(caption)
    p('Each figure has a native Word chart and embedded spreadsheet data. The companion figures directory supplies the same measured series as JSON,editable XLSX data and independently generated SVG/PDF line artwork. Tables are native Word tables,not screenshots. The artifact manifests identify the result summaries from which every plotted value was read. These graphics depict our measurements and do not reproduce artwork from the reviewed papers.')
    h('Acknowledgment and assistance disclosure')
    p('The project uses the model and software infrastructure credited in the references. OpenAI Codex assisted with prose drafting,code preparation and review workflows for this chapter and its supporting scripts [46]. Numerical results originate from the recorded experiment artifacts and were reconciled programmatically during preparation. All figures were generated from measured data without a generative image tool. This disclosure follows the IEEE book policy on AI-generated content;the human authors retain responsibility for the final manuscript,attribution and scientific claims [44].')
    h('References')
    for item in literature:
        label='Preprints.org,version2' if item['id']==20 else 'arXiv preprint'
        p(f'[{item["id"]}] {item["authors"]}, "{item["title"]}," {label}, {item["year"]}. [Online]. Available: {item["url"]}. Accessed: Dec.1,2026.')
    software=[
        (21,'A. Yang et al.','Qwen3 Technical Report','https://arxiv.org/abs/2505.09388','2025'),
        (22,'NVIDIA','NVIDIA Nemotron3 Nano4B model card','https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-4B-BF16','2026'),
        (23,'Ollama','Thinking and local model API documentation','https://docs.ollama.com/capabilities/thinking','2026'),
        (24,'LangChain','LangGraph overview','https://docs.langchain.com/oss/python/langgraph/overview','2026'),
        (25,'LangChain','LangChain Python documentation','https://docs.langchain.com/oss/python/langchain/overview','2026'),
        (26,'Pydantic','Pydantic documentation','https://docs.pydantic.dev/latest/','2026'),
        (27,'Python Software Foundation','Python3 documentation','https://docs.python.org/3/','2026'),
        (28,'pytest developers','pytest documentation','https://docs.pytest.org/en/stable/','2026'),
        (29,'NumPy developers','NumPy documentation','https://numpy.org/doc/','2026'),
        (30,'Matplotlib developers','Matplotlib documentation','https://matplotlib.org/stable/','2026'),
        (31,'python-docx developers','python-docx documentation','https://python-docx.readthedocs.io/en/latest/','2026'),
        (32,'python-pptx developers','python-pptx documentation','https://python-pptx.readthedocs.io/en/latest/','2026'),
        (33,'openpyxl developers','openpyxl documentation','https://openpyxl.readthedocs.io/en/stable/','2026'),
        (34,'Conda developers','Managing environments','https://docs.conda.io/projects/conda/en/stable/user-guide/tasks/manage-environments.html','2026'),
        (35,'Git developers','Git documentation','https://git-scm.com/doc','2026'),
        (36,'Sierra Research','tau2-bench release v2.0.0','https://github.com/sierra-research/tau2-bench/releases/tag/v2.0.0','2026'),
        (37,'IEEE Author Center Books','Book templates and original graphics guidance','https://books.ieeeauthorcenter.ieee.org/prepare-your-book-manuscript/','2026'),
        (38,'National Institute of Standards and Technology','Secure Hash Standard,FIPS PUB180-4','https://doi.org/10.6028/NIST.FIPS.180-4','2015'),
        (39,'Groq','Groq API documentation','https://console.groq.com/docs/overview','2026'),
        (40,'Google','Gemini API documentation','https://ai.google.dev/gemini-api/docs','2026'),
        (41,'Microsoft','Word Document.ExportAsFixedFormat method','https://learn.microsoft.com/en-us/office/vba/api/word.document.exportasfixedformat','2026'),
        (42,'PyMuPDF developers','PyMuPDF documentation','https://pymupdf.readthedocs.io/en/latest/','2026'),
        (43,'costAware project team','costAware source and frozen experiment artifacts','https://github.com/SP-00-Origin/costAware','2026'),
        (44,'IEEE Author Center Books','IEEE submission policies and AI-generated content disclosure','https://books.ieeeauthorcenter.ieee.org/book-publishing-at-ieee/publishing-ethics/guidelines-and-policies/ieee-submission-policies/','2026'),
        (45,'B. Efron','Bootstrap Methods:Another Look at the Jackknife','https://doi.org/10.1214/aos/1176344552','1979'),
        (46,'OpenAI','ChatGPT and Codex user documentation','https://developers.openai.com/codex/','2026')]
    for number,author,title,url,year in software:
        if number==45:
            p(f'[{number}] {author}, "{title}," The Annals of Statistics,vol.7,no.1,pp.1-26,1979. doi:10.1214/aos/1176344552. [Online]. Available: {url}. Accessed: Dec.1,2026.')
        else:
            p(f'[{number}] {author}, "{title}," {year}. [Online]. Available: {url}. Accessed: Dec.1,2026.')
    for paragraph in doc.paragraphs:
        if paragraph.style.name=='Normal':
            paragraph.paragraph_format.widow_control=True
    citation_mapping=renumber_citations(doc)
    for node in doc.element.body.iter(qn('w:t')):
        if node.text:
            node.text=clean(node.text)
    doc.save(output)
    facts=dict(document=str(output),tables=tn,figures=len(captions),literature_papers=len(literature),references=46,
        native_episodes=960,pilot_episodes=40,external_episodes=4,
        source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            [ROOT/'scripts/build_book_chapter.py',ROOT/'scripts/chapter_layout.py',ROOT/'docs/book_chapter/literature.json',ROOT/'results/phase9/policy_pair_comparisons.json',ROOT/'results/phase12_native_external_v1/two_track_results.json']})
    (ROOT/'results/phase13_finalization/chapter_manifest.json').write_text(json.dumps(facts,indent=2))
    reference_records=literature+[dict(id=n,authors=a,title=t,url=u,year=y,kind='software_or_primary_documentation') for n,a,t,u,y in software]
    reference_records=[dict(item,original_id=item['id'],id=citation_mapping[item['id']]) for item in reference_records]
    (ROOT/'docs/book_chapter/references.json').write_text(json.dumps(sorted(reference_records,key=lambda r:r['id']),indent=2),encoding='utf8')
    print(json.dumps(facts,indent=2))


if __name__=='__main__':
    main()
