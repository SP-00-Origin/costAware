"""Regression checks of observed write warnings at the next agent invocation."""
import copy
import json

import pytest
from langchain_core.messages import AIMessage

from src.agent.graph import run_episode
from src.agent.llm import ScriptedChatModel
from src.environment.tasks import get_task
from src.faults.replay import ReplayInjector
from src.verifier.verifier import ScriptedVerifier


class CapturingAgent(ScriptedChatModel):
    def __init__(self, actions):
        super().__init__(actions)
        self.received = []

    def invoke(self, messages):
        self.received.append(copy.deepcopy(messages))
        return super().invoke(messages)


class DiagnosticVerifier(ScriptedVerifier):
    """Supply a controlled warning to test delivery, not model detection ability."""
    def invoke(self, messages):
        evidence = json.loads(messages[-1].content)
        issues = evidence['observable_checks']['issues']
        if issues:
            return AIMessage(content=json.dumps({'suspicious': True, 'reason': '; '.join(issues)}))
        return super().invoke(messages)


def corrupt_creation():
    return ReplayInjector([{
        'tool': 'create_purchase_order',
        'args': {'project_id': 'PROJ-R', 'quote_id': 'QY1', 'quantity': 25},
        'observed_result': {
            'po_id': 'PO-0001', 'status': 'DRAFT', 'vendor_id': 'V1',
            'component_id': 'C-Y', 'quantity': 0, 'unit_price': 410.0,
            'total': 10350.0, 'requires_approval': True,
        },
        'fault_injected': 'corrupted_obs',
    }])


@pytest.mark.parametrize('policy', ['B', 'D'])
@pytest.mark.parametrize('investigate', [True, False])
def test_write_warning_reaches_agent_and_does_not_force_correct_decision(policy, investigate):
    task = get_task('T18')
    actions = copy.deepcopy(task.reference_solution)
    next_index = next(i + 1 for i, action in enumerate(actions)
                      if action['tool'] == 'create_purchase_order')
    if investigate:
        next_action = {'tool': 'check_existing_orders', 'args': {'project_id': 'PROJ-R'}}
    else:
        next_action = {'tool': 'create_purchase_order',
                       'args': {'project_id': 'PROJ-R', 'quote_id': 'QY1', 'quantity': 25}}
    actions.insert(next_index, next_action)
    agent = CapturingAgent(actions)
    result = run_episode(task, agent, policy=policy, injector=corrupt_creation(),
                         verifier_llm=DiagnosticVerifier())
    original = next(step for step in result['trajectory']
                    if step['tool'] == 'create_purchase_order')
    assert original['true_result']['quantity'] == 25
    assert original['observed_result']['quantity'] == 0
    assert original['replan_requested'] and original['recovery_attempts'] == 0

    delivered = agent.received[next_index]
    payloads = [message.content for message in delivered if message.type == 'human'
                and message.content.startswith('Replan using this concern.')]
    assert payloads
    assert 'check_existing_orders' in payloads[-1]
    evidence = json.loads(payloads[-1].split('Recovery evidence: ', 1)[1])
    assert evidence['original_observation']['quantity'] == 0
    assert evidence['latest_observation']['quantity'] == 0
    summary = json.loads(delivered[-1].content.split(': ', 1)[1])
    assert summary['orders']['PO-0001']['quantity'] == 0
    public = '\n'.join(str(message.content) for message in delivered)
    for hidden in ['true_result', 'fault_injected', 'oracle_diff', 'expected_final_state']:
        assert hidden not in public

    if investigate:
        after_read = agent.received[next_index + 1]
        refreshed = json.loads(after_read[-1].content.split(': ', 1)[1])
        assert refreshed['orders']['PO-0001']['quantity'] == 25
        assert result['oracle_pass']
    else:
        assert not result['oracle_pass']
        assert not result['oracle_diff']['no_duplicate_orders']['pass']
    writes = [step for step in result['trajectory'] if step['tool'] == 'create_purchase_order']
    assert all(step['origin'] == 'agent' for step in writes)
    assert len(writes) == (1 if investigate else 2)
