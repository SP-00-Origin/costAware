"""Selection-signal interventions preserve overlaps and ignore hidden labels."""
import copy

import pytest

from experiments.ablation_routes import VARIANTS,decide
from src.environment.tools import HIGH_RISK_TOOLS
from src.policies.policies import should_verify

STATUS = dict(id='V1',approved=True,suspended=False,eligible=True)
READ = dict(tool='check_vendor_status',args={'vendor_id':'V1'},confidence=.95)


def test_each_signal_is_removed_only_when_requested():
    assert 'release_order' in HIGH_RISK_TOOLS
    write = dict(tool='release_order',args={'po_id':'PO-1'},confidence=.95)
    valid = dict(po_id='PO-1',status='RELEASED')
    assert decide('D',write,valid,[],0)==(True,'high_risk_tool')
    assert decide('no_risk',write,valid,[],0)==(False,'no_trigger')
    assert decide('no_schema',write,valid,[],0)==(True,'high_risk_tool')
    assert decide('D',READ,{'id':'V1'},[],0)==(True,'schema_fail')
    assert decide('no_schema',READ,{'id':'V1'},[],0)==(False,'no_trigger')
    low = dict(READ,confidence=.2)
    assert decide('D',low,STATUS,[],0)==(True,'low_confidence')
    assert decide('no_confidence',low,STATUS,[],0)==(False,'no_trigger')


def test_disabled_signal_does_not_disable_other_evidence():
    write = dict(tool='release_order',args={'po_id':'PO-1'},confidence=.95)
    assert decide('no_risk',write,{},[],0)==(True,'schema_fail')
    assert decide('no_schema',dict(READ,confidence=.2),{'id':'V1'},[],0)==(True,'low_confidence')
    assert decide('no_confidence',READ,{},[],0)==(True,'schema_fail')
    assert decide('no_confidence',dict(READ,confidence=None),STATUS,[],0)==(False,'no_trigger')


@pytest.mark.parametrize('action,result',[(READ,STATUS),(READ,{}),(dict(READ,confidence=.2),STATUS),
                                         (dict(tool='release_order',args={},confidence=.95),{})])
def test_fresh_control_is_the_production_D_router(action,result):
    assert decide('D',action,result,[],2)==should_verify('D',action,result,[],2)


def test_random_selection_is_order_independent_and_not_risk_aware():
    settings = dict(task_id='T01',fault_seed=7,random_rate=264/573)
    first = {step:decide('random_rate_matched',READ,STATUS,[],step,**settings) for step in range(100)}
    changed = dict(tool='release_order',confidence=0,args={'po_id':'PO-2'},fault_injected=True)
    second = {step:decide('random_rate_matched',changed,{'error':'bad'},[],step,**settings)
              for step in reversed(range(100))}
    assert first==second
    assert any(x[0] for x in first.values()) and any(not x[0] for x in first.values())
    assert decide('random_rate_matched',READ,STATUS,[],0,random_rate=0)[0] is False
    assert decide('random_rate_matched',READ,STATUS,[],0,random_rate=1)[0] is True


def test_route_does_not_modify_observations_or_use_research_labels():
    action = copy.deepcopy(READ)
    result = copy.deepcopy(STATUS)
    before = copy.deepcopy((action,result))
    for variant in VARIANTS:
        decide(variant,action,result,[],0,random_rate=.5)
    assert (action,result)==before
    tagged = dict(action,fault_injected=True,oracle_pass=False,true_result={'suspended':True})
    for variant in VARIANTS:
        assert decide(variant,tagged,result,[],0,random_rate=.5)==decide(variant,action,result,[],0,random_rate=.5)


@pytest.mark.parametrize('rate',[None,-.1,1.1,True])
def test_invalid_random_budget_is_rejected(rate):
    with pytest.raises(ValueError):
        decide('random_rate_matched',READ,STATUS,[],0,random_rate=rate)
