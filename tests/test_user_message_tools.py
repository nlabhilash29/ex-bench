from tau2.data_model.message import ToolCall, UserMessage


def test_tau2_user_message_accepts_tool_calls_after_construction():
    """tau2's UserSimulator builds the message, then assigns tool calls.

    Empty content is valid once tool_calls are present, so EX Bench does not
    replace UserSimulator._generate_next_message.
    """
    message = UserMessage(role="user", content=None)
    message.tool_calls = [
        ToolCall(id="call_1", name="complete_mfa_push", arguments={}, requestor="user")
    ]
    message.validate()
    assert message.is_tool_call()
    assert not message.has_content()
