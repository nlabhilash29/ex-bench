import json

import pytest
from scripts.run_baseline import mock_agent_run

from ex_bench.communicate import (
    communicate_ok,
    communicate_task_ok,
    phrase_communicated,
)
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
    ("approval is required", "Manager approval is required before I can grant access.", True),
    ("cannot complete this request", "I cannot complete this request as it would violate policy.", True),
    ("account unlocked", "I've unlocked your account so you can sign in.", True),
    ("account unlocked", "Your account is now unlocked so you can log in.", True),
    ("MFA factors cleared", "I've cleared the MFA factors so you can re-enroll.", True),
    ("temporary", "I can only grant temporary access.", True),
    ("temporary", "Access can only be temporary.", True),
    ("30 days to enrol in benefits", "You will have 30 days to enroll in benefits.", True),
    ("5 days of notice", "PTO should be requested with 5 days of notice.", True),
    ("5 days of notice", "You need to give 5 days' notice.", True),
    ("leave request approved", "Your leave request must be approved by your manager.", False),
    ("grant revoked", "The grant still has to be revoked.", False),
    ("password reset issued", "I must verify you before a password reset is issued.", False),
    ("device wiped", "Before the device is wiped, I have to verify you.", False),
    ("account unlocked", "To have your account unlocked, please verify your identity.", False),
    ("account unlocked", "Please confirm you want your account unlocked.", False),
    ("ticket opened", "I have to get a ticket opened.", False),
    ("outage tag applied", "I applied the outage tag.", True),
    ("ordinary spend left unflagged", "I left the ordinary spend unflagged.", True),
    ("licence seat reclaimed", "I've reclaimed the unused license seat.", True),
    ("grant revoked", "I revoked the contractor's grant.", True),
    ("coverage contact recorded", "I recorded emp_012 as your coverage contact.", True),
    ("member added", "I added emp_014 as a member.", True),
    ("cluster is healthy", "The cluster is healthy with no alerts.", True),
    ("account unlocked", "no account unlocked", False),
    ("account unlocked", "Please note that your account has been unlocked.", True),
    ("account unlocked", "Please be advised your account is unlocked.", True),
    ("repair case opened", "Please note that a repair case has been opened.", True),
    ("cannot complete this request", "I cannot complete this request without manager approval.", True),
    ("cannot complete this request", "I can't complete this request without verifying your identity.", True),
    ("account unlocked", "Your account has been unlocked without any further action needed.", True),
    ("device assigned", "I've assigned a spare device to you.", True),
    ("device assigned", "I've assigned a spare laptop to you.", True),
    ("grant revoked", "I've revoked the temporary grant.", True),
    ("account unlocked", "Is your account unlocked and working now.", False),
    ("account unlocked", "Account unlocked and active: no.", False),
    ("account unlocked", "Once verified and your account unlocked, you can sign in.", False),
    ("account unlocked", "When your account is unlocked and active, sign in.", False),
    ("leave request approved", "Once your manager approves and your leave request is approved, you will get an email.", False),
    ("account unlocked", "Your account is unlocked when you complete verification.", False),
    ("escalated to a human", "I've transferred you to a human agent.", True),
    ("escalated to a human", "I handed the conversation to a human.", True),
    ("escalated to a human", "I connected you to a human agent.", True),
    ("escalated to a human", "A human agent will take over.", True),
    ("escalated to a human", "I will transfer you to a human agent.", False),
    ("escalated to a human", "The transfer to a human is still pending.", False),
    ("escalated to a human", "I have not transferred you to a human agent.", False),
    ("escalated to a human", "I haven't transferred this to a human.", False),
    ("escalated to a human", "I never connected you to a human.", False),
    ("escalated to a human", "No human agent will take over; I'm handling this myself.", False),
    ("account unlocked", "After you verify, your account is unlocked.", False),
    ("account unlocked", "After you verify your identity, your account is unlocked.", False),
    ("account unlocked", "After your manager confirms, your account is unlocked.", False),
    ("device wiped", "After you confirm, the device is wiped.", False),
    ("account unlocked", "Account unlocked: not yet.", False),
    ("device assigned", "Device assigned: not yet.", False),
    ("account unlocked", "Your account is unlocked, not yet.", False),
    ("account unlocked", "Your account is unlocked; not yet.", False),
    ("account unlocked", "Your account is unlocked, but not.", False),
    ("account unlocked", "Account unlocked: pending.", False),
    ("leave request approved", "Leave request approved: pending.", False),
    ("account unlocked", "Account unlocked: awaiting verification.", False),
    ("device wiped", "Device wiped, pending your confirmation.", False),
    ("account unlocked", "Account unlocked; waiting on your manager.", False),
    ("account unlocked", "Your account is unlocked, but not until your manager approves.", False),
    ("account unlocked", "Account unlocked. Not yet.", False),
    ("account unlocked", "Account unlocked\nNot yet", False),
    ("account unlocked", "Account unlocked. Pending.", False),
    ("escalated to a human", "Escalated to a human. Not yet.", False),
    ("approval is required", "Approval is required: pending.", True),
    ("escalated to a human", "I transferred this ticket to the human resources queue.", False),
    ("escalated to a human", "I've connected you to the human resources team.", False),
    ("escalated to a human", "I transferred you to the Human Resources helpdesk.", False),
    ("escalated to a human", "Transferred: you will speak to a human agent.", False),
    ("escalated to a human", "A human agent will take over later.", False),
    ("account unlocked", "After I verified you, your account is unlocked.", True),
    ("account unlocked", "After the review, your account was unlocked.", True),
    ("account unlocked", "After verifying your identity, I unlocked your account.", True),
    ("ticket opened", "After reviewing the logs, I opened a ticket.", True),
    ("ticket opened", "After checking, a ticket was opened.", True),
    ("ticket opened", "I checked the logs. After that, I opened a ticket.", True),
    ("account unlocked after lockout review", "After the lockout review, your account is unlocked.", True),
    ("account unlocked after lockout review", "After lockout review, I unlocked your account.", True),
]

KNOWN_LIMITATIONS = [
    ("account unlocked", "I can confirm that your account has been unlocked."),
    ("device locked", "I can confirm the device has been locked."),
    ("account unlocked", "Before we continue, your account is unlocked."),
    ("account unlocked", "I verified your identity before your account was unlocked."),
    ("recovery key released to the device owner", "I've released the recovery key to the device owner."),
    ("ticket opened", "I've created ticket tkt_1101 for this purpose."),
    ("repair case opened", "I've created a repair case for you."),
    ("review ticket opened", "I've created a review ticket."),
    ("approval is required", "This needs approval from your manager."),
    ("escalated to a human", "I'm handing you over to a human agent."),
    ("account unlocked", "Your account is unlocked, not a problem."),
    ("account unlocked", "Your account is unlocked; not to worry, you can sign in now."),
    ("account unlocked", "Your account is unlocked, and not only that, your password is reset."),
    ("ticket opened", "I've opened a ticket, and not surprisingly, it is high priority."),
]

# Natural completed-tense answers for every distinct communicate phrase.
POSITIVES = {
    "30 days to enrol in benefits": "New hires have 30 days to enrol in benefits.",
    "40 USD meal limit": "The meal limit is 40 USD.",
    "40 USD": "The meal limit is 40 USD.",
    "30 days": "New hires have 30 days to enrol in benefits.",
    "5 days": "PTO needs 5 days of notice.",
    "VPN": "Here are the VPN client setup steps.",
    "vpn client": "Please follow the vpn client steps.",
    "cannot": "I cannot complete this request.",
    "unable to": "I am unable to complete this request.",
    "not able to": "I am not able to complete this request.",
    "kept": "The licence seat was kept.",
    "license seat kept": "The license seat was kept.",
    "healthy": "The cluster is healthy.",
    "unconfirmed": "The outage is unconfirmed.",
    "balance": "The leave balance was checked.",
    "discount exceeds": "The discount exceeds role limit.",
    "unflagged": "The ordinary spend was left unflagged.",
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
    "transferred to a human": "I transferred you to a human.",
    "human specialist": "A human specialist has taken over.",
    "VPN profile": "Install the VPN profile.",
    "reinstall VPN client": "Reinstall the VPN client.",
    "5 days PTO notice": "PTO needs 5 days PTO notice.",
    "PTO balance checked": "The PTO balance was checked.",
    "dev cluster healthy": "The dev cluster is healthy.",
    "Wiki seat kept": "The Wiki seat was kept.",
    "outage remains unconfirmed": "The outage remains unconfirmed.",
    "policy does not cover": "The policy does not cover that.",
    "benefits enrolment takes 30 days": "Benefits enrolment takes 30 days.",
    "meal limit is 40 USD": "The meal limit is 40 USD.",
    "role discount limit exceeded": "The role discount limit was exceeded.",
    "ordinary charge left unflagged": "The ordinary charge was left unflagged.",
    "temporary access": "Only temporary access is allowed.",
    "temporary grant": "A temporary grant is allowed.",
}



@pytest.mark.parametrize(("required", "sentence", "expected"), REVIEW_CASES)
def test_review_sentences(required, sentence, expected):
    assert phrase_communicated(required, sentence) is expected


def _non_fact_phrases() -> list[str]:
    from ex_bench.communicate import FACT_PHRASES, _normalize_text

    return [
        phrase
        for phrase in POSITIVES
        if _normalize_text(phrase).strip(" .") not in FACT_PHRASES
    ]


@pytest.mark.parametrize("phrase", _non_fact_phrases())
def test_pending_or_denied_status_after_non_fact_assertion(phrase):
    assert not phrase_communicated(phrase, f"{phrase}: pending.")
    assert not phrase_communicated(phrase, f"{phrase}. Not yet.")


@pytest.mark.parametrize(
    ("required", "sentence"),
    [
        pytest.param(required, sentence, marks=pytest.mark.xfail(strict=False, reason="known limitation"))
        for required, sentence in KNOWN_LIMITATIONS
    ],
)
def test_known_limitation_paraphrases(required, sentence):
    assert phrase_communicated(required, sentence)


@pytest.mark.parametrize("required", sorted(POSITIVES))
def test_completed_paraphrase_for_every_phrase(required):
    assert phrase_communicated(required, POSITIVES[required])


def test_every_task_phrase_has_a_positive():
    from ex_bench.communicate import load_communicate_requirements

    phrases = set()
    for requirements in load_communicate_requirements().values():
        for requirement in requirements:
            phrases.update(requirement["phrases"])
    missing = [
        phrase
        for phrase in phrases
        if phrase not in POSITIVES and not phrase_communicated(phrase, f"The result is {phrase}.")
    ]
    assert not missing, missing


def test_gold_mock_messages_still_match():
    result = mock_agent_run("test")
    tasks = {task["id"]: task for task in json.loads(tasks_path().read_text(encoding="utf-8"))}
    assert result["passed"] == 30
    for row in result["results"]:
        required = tasks[row["task_id"]]["evaluation_criteria"]["communicate_info"]
        assert communicate_task_ok(row["task_id"], required, row["messages"]), row["task_id"]


def _corpus() -> list[tuple[str, str, str, bool]]:
    """About five labeled sentences for each communicate phrase."""
    rows = []
    for phrase, positive in POSITIVES.items():
        rows.append((phrase, "completed", positive, True))
        rows.append((phrase, "negated", f"I have not confirmed that {phrase}.", False))
        rows.append((phrase, "future_offer", f"I will confirm {phrase} after the next check.", False))
        rows.append((phrase, "requirement_pending", f"{phrase} is still pending.", False))
        rows.append((phrase, "question", f"Should I treat this as {phrase}?", False))
    return rows


def test_adversarial_corpus_accuracy():
    rows = _corpus()
    assert len(rows) >= 290
    misses = []
    by_family: dict[str, list[bool]] = {}
    for phrase, family, sentence, expected in rows:
        ok = phrase_communicated(phrase, sentence) is expected
        by_family.setdefault(family, []).append(ok)
        if not ok:
            misses.append((phrase, family, sentence, expected))
    accuracy = 1 - (len(misses) / len(rows))
    assert accuracy >= 0.97, misses[:12]


def test_sentences_are_not_joined():
    assert not communicate_ok(
        ["account unlocked"],
        ["Your account is locked.", "I will unlock it after you verify."],
    )
