def test_student_profile_persistence_and_isolation(temp_store):
    temp_store.upsert_profile("student-a", {"full_name": "Alice", "gpa": "3.9", "target_universities": ["MIT"]})
    temp_store.upsert_profile("student-b", {"full_name": "Bob", "gpa": "3.6", "target_universities": ["UBC"]})

    a = temp_store.get_profile("student-a")
    b = temp_store.get_profile("student-b")
    assert a["full_name"] == "Alice"
    assert a["target_universities"] == ["MIT"]
    assert b["full_name"] == "Bob"
    assert b["target_universities"] == ["UBC"]


def test_session_and_message_isolation(temp_store):
    s_a = temp_store.create_session("student-a", title="Alice Strategy")
    temp_store.add_message("student-a", s_a["session_id"], "user", "Alice private essay draft")

    # Student B must not see Student A's session or messages
    assert temp_store.get_session("student-b", s_a["session_id"]) is None
    assert temp_store.get_messages("student-b", s_a["session_id"]) == []
    assert temp_store.list_sessions("student-b") == []

    # Student A retains full history
    msgs_a = temp_store.get_messages("student-a", s_a["session_id"])
    assert len(msgs_a) == 1
    assert msgs_a[0]["content"] == "Alice private essay draft"


def test_tool_approval_queue_and_usage_logs(temp_store):
    apr = temp_store.create_tool_approval("student-a", "application_form_preparation", {"school": "Stanford"}, "Draft only")
    assert apr["status"] == "pending"
    assert temp_store.decide_tool_approval("student-b", apr["approval_id"], True) is None
    decided = temp_store.decide_tool_approval("student-a", apr["approval_id"], False)
    assert decided["status"] == "rejected"

    temp_store.log_usage(
        student_id="student-a",
        provider="groq",
        model="test-model",
        operation="chat",
        prompt_tokens=10,
        completion_tokens=20,
        total_tokens=30,
        usage_available=True,
    )
    summary_a = temp_store.get_usage_summary("student-a")
    summary_b = temp_store.get_usage_summary("student-b")
    assert summary_a["total_tokens"] == 30
    assert summary_b["total_tokens"] == 0
