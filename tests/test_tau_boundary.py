"""External metadata must not cross the agent/verifier observation boundary."""
import pytest
from experiments.tau_adapter import langchain_messages,visible_message


def test_tool_message_drops_reward_database_and_hidden_user_scenario():
    message=dict(role='tool',id='call1',name='get_order_details',content='observed',
                 reward=1,expected_actions=['secret'],true_result='secret',
                 raw_data={'database':'secret'},user_scenario='secret')
    assert visible_message(message)==dict(role='tool',id='call1',name='get_order_details',content='observed')
    assert 'secret' not in str(langchain_messages([message]))


def test_external_tool_call_identity_survives_local_transport_conversion():
    history=[dict(role='assistant',content=None,tool_calls=[dict(id='c1',name='lookup',arguments={'id':'x'},reward=1)]),
             dict(role='tool',id='c1',name='lookup',content='observed')]
    converted=langchain_messages(history)
    assert converted[0].tool_calls[0]['args']=={'id':'x'}
    assert converted[1].tool_call_id=='c1'
    assert 'reward' not in str(converted)


def test_nonconversation_metadata_cannot_masquerade_as_a_message():
    with pytest.raises(ValueError):
        visible_message(dict(role='evaluator',content='secret'))
