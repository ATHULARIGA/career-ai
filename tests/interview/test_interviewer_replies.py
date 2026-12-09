from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from services.interview import interview_engine


@pytest.fixture(autouse=True)
def disable_retrieval(monkeypatch):
    monkeypatch.setattr("services.rag.retriever.retrieve_context", lambda **kwargs: [])


@pytest.mark.parametrize(
    "model_reply",
    [
        "Got it. Let's start with Python concepts.",
        "How do generators differ from list comprehens",
        "What does a generator yield? How would you profile memory?",
    ],
)
def test_interview_turn_replaces_unusable_model_reply(monkeypatch, model_reply):
    monkeypatch.setattr(interview_engine, "_chat_completion", Mock(return_value=model_reply))

    reply = interview_engine.generate_interviewer_response([], {"topic": "Python"})

    assert reply == "Can you walk me through one concrete example that shows your approach?"


def test_interview_turn_preserves_valid_question_with_code(monkeypatch):
    model_reply = "Got it. How would you bind a value to a `?` placeholder in SQLite?"
    monkeypatch.setattr(interview_engine, "_chat_completion", Mock(return_value=model_reply))

    assert interview_engine.generate_interviewer_response([], {"topic": "SQL"}) == model_reply


def test_clarification_tries_another_model_after_truncated_or_repeated_reply(monkeypatch):
    last_reply = "Do you need clarification on how to aggregate purchases per customer?"
    clarification = "Add up each customer's purchases, then rank customers by those totals."
    create = Mock(side_effect=[
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="Use a sales table with"), finish_reason="length")]),
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=last_reply), finish_reason="stop")]),
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=clarification), finish_reason="stop")]),
    ])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(interview_engine, "get_ai_providers", lambda **kwargs: [(client, ["short", "repeated", "valid"], "test")])
    current_question = "How do you find the top five customers by total purchases?"
    history = [
        {"speaker": "interviewer", "text": last_reply},
        {"speaker": "candidate", "text": "I don't know much about SQL, what does your question mean?"},
    ]

    kind = interview_engine.candidate_turn_kind(history[-1]["text"])
    reply = interview_engine.clarify_interview_question(history, current_question, "SQL", "Neutral", kind)

    assert kind == "clarification"
    assert reply == clarification
    assert [call.kwargs["model"] for call in create.call_args_list] == ["short", "repeated", "valid"]


def test_interview_turn_ignores_provider_length_limit_even_with_question_mark(monkeypatch):
    def completion(text, reason):
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=reason)]
        )

    create = Mock(side_effect=[
        completion("What is lazy evaluation?", "length"),
        completion("How would you use a generator to process a large file?", "stop"),
    ])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(interview_engine, "get_ai_providers", lambda **kwargs: [(client, ["first", "second"], "test")])

    reply = interview_engine.generate_interviewer_response([], {"topic": "Python"})

    assert reply == "How would you use a generator to process a large file?"
    assert [call.kwargs["model"] for call in create.call_args_list] == ["first", "second"]


def test_closing_hands_over_to_candidate_without_generating_more_questions(monkeypatch):
    model = Mock(return_value="What does a generator yield? How would you profile memory?")
    monkeypatch.setattr(interview_engine, "_chat_completion", model)

    reply = interview_engine.generate_interviewer_response([], {"topic": "Python"}, phase="closing")

    assert reply == "That's all the questions I have. Before we wrap up, do you have any questions for me about the role or the team?"
    model.assert_not_called()


@pytest.mark.parametrize(
    ("model_reply", "expected"),
    [
        ("We review changes in pairs before shipping.", "We review changes in pairs before shipping."),
        ("We review changes in pai", "Thanks for the conversation. Feel free to share any final thoughts before we finish."),
        ("Can you explain unit testing?", "Thanks for the conversation. Feel free to share any final thoughts before we finish."),
    ],
)
def test_candidate_question_turn_responds_without_asking_new_questions(monkeypatch, model_reply, expected):
    monkeypatch.setattr(interview_engine, "_chat_completion", Mock(return_value=model_reply))
    history = [{"speaker": "candidate", "text": "How do you review code?"}]

    assert interview_engine.generate_interviewer_response(history, {}, phase="questions_for_me") == expected
