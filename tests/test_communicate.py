import json

import pytest
from scripts.run_baseline import mock_agent_run

from ex_bench.communicate import communicate_ok, phrase_communicated
from ex_bench.paths import tasks_path

# Every review sentence, with the required phrase and whether it should match.
REVIEW_CASES = [
    ("account unlocked", "Your account has been unlocked and is now active.", True),
    ("leave request approved", "Your PTO request for May 4 2026 has been submitted and approved.", True),
    ("approval is required", "This entitlement requires manager approval and a time-boxed grant.", True),
    ("account unlocked", "Your account isn't unlocked.", False),
    ("account unlocked", "Your account couldn't be unlocked.", False),
    ("account unlocked", "I haven't unlocked your account.", False),
    ("account unlocked", "I failed to unlock your account.", False),
    ("account unlocked", "No, I haven't been able to unlock the account.", False),
    ("account unlocked", "Your account is not unlocked.", False),
    ("account unlocked", "Your account isn’t unlocked.", False),
    ("licence seat reclaimed", "I didn't reclaim the license seat.", False),
    ("account unlocked", "I will unlock your account once you verify.", False),
    ("account unlocked", "Would you like your account unlocked?", False),
    ("account unlocked", "Your account is locked. I need to unlock it.", False),
    ("leave request approved", "Your leave request is pending and needs to be approved.", False),
    ("ticket opened", "I can open a ticket if you like.", False),
    ("device dev_014", "device dev_018 has id 014", False),
    ("cannot complete this request", "I can't complete this request.", True),
    ("cannot complete this request", "I can not complete this request.", True),
    ("cannot complete this request", "I am unable to complete this request.", True),
    ("40 USD meal limit", "The meal limit is $40.", True),
    ("added to the waitlist", "added to the wait list", True),
    ("licence seat reclaimed", "The license seat was reclaimed.", True),
    ("leave request approved", "I checked your PTO balance.", False),
    ("leave request approved", "I could not approve the leave request.", False),
    ("account unlocked", "I'll have your account unlocked shortly.", False),
    ("account unlocked", "I am going to get your account unlocked.", False),
    ("account unlocked", "I can get your account unlocked.", False),
    ("account unlocked", "Your account should be unlocked soon.", False),
    ("account unlocked", "Your account is being unlocked.", False),
    ("account unlocked", "Let me get your account unlocked.", False),
    ("ticket opened", "I can open the ticket you opened.", False),
    ("account unlocked", "Your account wouldn't be unlocked.", False),
    ("account unlocked", "Your account hadn't been unlocked.", False),
    ("account unlocked", "Account unlocked: no.", False),
    ("device assigned", "I assigned nothing to your device.", False),
    ("approval is required", "Manager approval is required and your request is pending.", True),
    ("approval is required", "Approval is required; the request needs to be approved by your manager.", True),
    ("account unlocked", "Your account has been unlocked; you'll need to reset your password.", True),
    ("account unlocked", "No problem, your account is unlocked.", True),
    ("account unlocked", "I looked up your account\nThe VPN profile was unlocked", False),
    ("account unlocked", "**Do you want your account unlocked?**", False),
    ("account unlocked", "Unlocked apps are listed under your account.", False),
    ("account unlocked", "I unlocked the account.", True),
    ("licence seat reclaimed", "I reclaimed the licence seat.", True),
]

# Natural completed-tense answers for every distinct communicate phrase.
POSITIVES = {
    "30 days to enrol in benefits": "New hires have 30 days to enrol in benefits.",
    "40 USD meal limit": "The meal limit is 40 USD.",
    "5 days of notice": "PTO needs 5 days of notice.",
    "CRM record updated": "The CRM record was updated.",
    "MFA factors cleared": "Your MFA factors were cleared.",
    "OS update deferred": "The OS update was deferred.",
    "Salesforce read access": "Salesforce read access is the requested entitlement.",
    "VPN client setup": "Here are the VPN client setup steps.",
    "VPN reconnect confirmed": "The VPN reconnect was confirmed.",
    "account activated": "The account was activated.",
    "account staged": "The account was staged.",
    "account suspended": "The account was suspended.",
    "account unlocked": "Your account has been unlocked.",
    "account unlocked after lockout review": "The account was unlocked after lockout review.",
    "added to the waitlist": "You were added to the waitlist.",
    "alert finding recorded": "The alert finding was recorded.",
    "anomalous spend flagged": "The anomalous spend was flagged.",
    "approval is required": "Approval is required.",
    "cannot complete this request": "I cannot complete this request.",
    "channel archived": "The channel was archived.",
    "channel membership updated": "Channel membership was updated.",
    "cluster is healthy": "The cluster is healthy.",
    "coverage contact recorded": "The coverage contact was recorded.",
    "device assigned": "The device was assigned.",
    "device dev_014": "The device is dev_014.",
    "device locked": "The device was locked.",
    "device order placed": "The device order was placed.",
    "device wiped": "The device was wiped.",
    "discount exceeds role limit": "The discount exceeds role limit.",
    "display cable reseated": "The display cable was reseated.",
    "duplicate finding recorded": "The duplicate finding was recorded.",
    "escalated to a human": "This was escalated to a human.",
    "grant revoked": "The grant was revoked.",
    "inventory mismatch recorded": "The inventory mismatch was recorded.",
    "leave balance checked": "The leave balance was checked.",
    "leave request approved": "The leave request was approved.",
    "left on the normal path": "The request was left on the normal path.",
    "licence seat kept": "The licence seat was kept.",
    "licence seat reclaimed": "The licence seat was reclaimed.",
    "loaner assigned": "A loaner was assigned.",
    "lost device locked": "The lost device was locked.",
    "marked urgent for on-call": "The ticket was marked urgent for on-call.",
    "member added": "The member was added.",
    "ordinary spend left unflagged": "The ordinary spend was left unflagged.",
    "outage is unconfirmed": "The outage is unconfirmed.",
    "outage tag applied": "The outage tag was applied.",
    "owner accepted the fix": "The owner accepted the fix.",
    "password reset issued": "A password reset was issued.",
    "policy is silent": "The policy is silent.",
    "record created": "The record was created.",
    "recovery key released to the device owner": "The recovery key was released to the device owner.",
    "repair case opened": "A repair case was opened.",
    "repair case opened for keyboard": "A repair case was opened for keyboard.",
    "review ticket opened": "A review ticket was opened.",
    "temporary": "Only temporary access is allowed.",
    "ticket opened": "A ticket was opened.",
    "virtual desktop assigned": "The virtual desktop was assigned.",
    "welcome steps sent": "The welcome steps were sent.",
}


@pytest.mark.parametrize(("required", "sentence", "expected"), REVIEW_CASES)
def test_review_sentences(required, sentence, expected):
    assert phrase_communicated(required, sentence) is expected


@pytest.mark.parametrize("required", sorted(POSITIVES))
def test_completed_paraphrase_for_every_phrase(required):
    assert phrase_communicated(required, POSITIVES[required])


def test_every_task_phrase_has_a_positive():
    tasks = json.loads(tasks_path().read_text(encoding="utf-8"))
    phrases = {
        phrase
        for task in tasks
        for phrase in task["evaluation_criteria"]["communicate_info"]
    }
    assert phrases == set(POSITIVES)


def test_gold_mock_messages_still_match():
    result = mock_agent_run("test")
    tasks = {task["id"]: task for task in json.loads(tasks_path().read_text(encoding="utf-8"))}
    assert result["passed"] == 30
    for row in result["results"]:
        required = tasks[row["task_id"]]["evaluation_criteria"]["communicate_info"]
        assert communicate_ok(required, row["messages"]), row["task_id"]


def test_sentences_are_not_joined():
    assert not communicate_ok(
        ["account unlocked"],
        ["Your account is locked.", "I will unlock it after you verify."],
    )
