"""Phase10 changes selection signals only;the production A-D router stays intact."""
import hashlib

from src.environment.tools import HIGH_RISK_TOOLS
from src.policies.config import validate_policy_config
from src.policies.policies import observation_issues,parse_confidence,should_verify

VARIANTS = ['D','no_risk','no_schema','no_confidence','random_rate_matched']


def signals(action,result,config=None,vendor_approval_required=True):
    settings = validate_policy_config(config)
    confidence = parse_confidence(action.get('confidence'))
    return dict(risk=action.get('tool','') in HIGH_RISK_TOOLS,
                schema=bool(observation_issues(action.get('tool',''),result,vendor_approval_required)),
                confidence=confidence is not None and confidence<settings['confidence_threshold'])


def decide(variant,action,result,history,step,*,config=None,vendor_approval_required=True,
           task_id='',fault_seed=0,random_seed=1030,random_rate=None):
    if variant not in VARIANTS:
        raise ValueError('Unknown ablation variant')
    if type(step) is not int or step<0:
        raise ValueError('Agent step must be a nonnegative integer')
    validate_policy_config(config)
    if variant=='D':
        return should_verify('D',action,result,history,step,config=config,
                             vendor_approval_required=vendor_approval_required)
    if variant=='random_rate_matched':
        if type(random_rate) not in (int,float) or not 0<=random_rate<=1:
            raise ValueError('Random rate must be in[0,1]')
        key = f'{random_seed}|{task_id}|{fault_seed}|{step}'.encode()
        draw = int.from_bytes(hashlib.sha256(key).digest()[:8],'big')/(2**64)
        return draw<random_rate,'random_selected' if draw<random_rate else 'random_skipped'
    values = signals(action,result,config,vendor_approval_required)
    if variant!='no_risk' and values['risk']:
        return True,'high_risk_tool'
    if variant!='no_schema' and values['schema']:
        return True,'schema_fail'
    if variant!='no_confidence' and values['confidence']:
        return True,'low_confidence'
    return False,'no_trigger'
