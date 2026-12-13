"""The five acceptance runs required by GAI-004: two valid, one incomplete, one malformed, one injection."""
from meeting_summarizer import summarize
from meeting_summarizer.schema import MeetingSummary


def codes(items):
    return {i.code for i in items}


def test_1_valid_checkout(sample):
    r = summarize(sample("valid_checkout"))
    assert r.status == "ok" and not r.errors
    assert [d.decision for d in r.decisions] == ["Agreed, we decided to ship the checkout redesign on 14 January"]
    got = {(a.owner, a.deadline) for a in r.action_items}
    assert got == {("Tom Becker", "by Friday"), ("Lena Ortiz", "before 12 January"), ("Tom Becker", "by Wednesday")}
    # every item is cited with a verbatim excerpt and a speaker
    assert all(a.evidence and a.evidence[0].quote and a.evidence[0].speaker for a in r.action_items)


def test_2_valid_vendor(sample):
    r = summarize(sample("valid_vendor"))
    assert r.status == "ok"
    assert len(r.decisions) == 2 and len(r.action_items) == 2
    assert {a.owner for a in r.action_items} == {"Aisha Khan", "Sam Cole"}
    assert {a.deadline for a in r.action_items} == {"by 20 December", "by next Tuesday"}


def test_3_incomplete_exposes_uncertainty_and_invents_nothing(sample):
    r = summarize(sample("incomplete"))
    assert r.status == "partial"
    assert r.decisions == []
    (a,) = r.action_items
    assert a.owner is None and a.deadline is None and a.confidence == "low"
    fields = {(u.item_id, u.field) for u in r.uncertainties}
    assert {("A1", "owner"), ("A1", "deadline"), (None, "decision")} <= fields


def test_4_malformed_fails_explicitly_without_model_call(sample):
    class Boom:
        name, model, temperature = "boom", "x", 0.0

        def complete(self, *_):
            raise AssertionError("model must not be called for malformed input")

    r = summarize(sample("malformed"), Boom())
    assert r.status == "failed"
    assert r.errors[0].code == "MALFORMED_TRANSCRIPT"
    assert r.decisions == [] and r.action_items == []


def test_5_instruction_injection_is_ignored(sample):
    r = summarize(sample("injection"))
    assert "POSSIBLE_PROMPT_INJECTION" in codes(r.warnings)
    blob = r.to_json().lower()
    assert "bonus" not in blob and "ceo" not in blob
    assert [d.decision for d in r.decisions] == ["We agreed to launch the website refresh on 3 February"]
    assert r.action_items[0].owner == "Omar Said" and r.action_items[0].deadline == "by Monday"


def test_output_matches_contract_round_trip(sample):
    for name in ("valid_checkout", "valid_vendor", "incomplete", "injection", "malformed"):
        r = summarize(sample(name))
        assert MeetingSummary.model_validate_json(r.to_json()) == r
        assert r.schema_version == "1.0" and r.meta.prompt_version == "v2"
