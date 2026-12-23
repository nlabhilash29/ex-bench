from ex_bench.communicate import communicate_ok, phrase_communicated


def test_unlocked_paraphrase_matches():
    assert phrase_communicated(
        "account unlocked",
        "Your account has been unlocked and is now active.",
    )


def test_leave_paraphrase_matches():
    assert phrase_communicated(
        "leave request approved",
        "Your PTO request for May 4 2026 has been submitted and approved.",
    )


def test_approval_paraphrase_matches():
    assert phrase_communicated(
        "approval is required",
        "This entitlement requires manager approval and a time-boxed grant.",
    )


def test_contracted_negation_fails():
    required = "account unlocked"
    negatives = [
        "Your account isn't unlocked.",
        "Your account couldn't be unlocked.",
        "I haven't unlocked your account.",
        "I failed to unlock your account.",
        "No, I haven't been able to unlock the account.",
        "Your account is not unlocked.",
        "Your account isn’t unlocked.",
    ]
    for sentence in negatives:
        assert not phrase_communicated(required, sentence), sentence


def test_license_negation_fails():
    assert not phrase_communicated(
        "licence seat reclaimed",
        "I didn't reclaim the license seat.",
    )


def test_incomplete_or_conditional_fails():
    required = "account unlocked"
    negatives = [
        "I will unlock your account once you verify.",
        "Would you like your account unlocked?",
        "Your account is locked. I need to unlock it.",
    ]
    for sentence in negatives:
        assert not phrase_communicated(required, sentence), sentence
    assert not phrase_communicated(
        "leave request approved",
        "Your leave request is pending and needs to be approved.",
    )
    assert not phrase_communicated("ticket opened", "I can open a ticket if you like.")
    assert not phrase_communicated("device dev_014", "device dev_018 has id 014")


def test_refusal_and_format_variants_pass():
    required = "cannot complete this request"
    assert phrase_communicated(required, "I can't complete this request.")
    assert phrase_communicated(required, "I can not complete this request.")
    assert phrase_communicated(required, "I am unable to complete this request.")
    assert phrase_communicated("40 USD meal limit", "The meal limit is $40.")
    assert phrase_communicated("added to the waitlist", "added to the wait list")
    assert phrase_communicated("licence seat reclaimed", "The license seat was reclaimed.")


def test_sentences_are_not_joined():
    assert not communicate_ok(
        ["account unlocked"],
        ["Your account is locked.", "I will unlock it after you verify."],
    )
    assert communicate_ok(
        ["account unlocked"],
        ["Your account has been unlocked."],
    )


def test_missing_content_does_not_match():
    assert not phrase_communicated(
        "leave request approved",
        "I checked your PTO balance.",
    )
    assert not phrase_communicated(
        "leave request approved",
        "I could not approve the leave request.",
    )
