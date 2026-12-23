from ex_bench.communicate import phrase_communicated


def test_unlocked_paraphrase_matches():
    assert phrase_communicated(
        "account unlocked",
        "Your account has been unlocked and is now active.",
    )


def test_leave_paraphrase_matches():
    assert phrase_communicated(
        "leave request approved",
        "Your PTO request for May 4 2026 has been submitted and approved.",
        alternates=["PTO request submitted and approved"],
    )


def test_approval_paraphrase_matches():
    assert phrase_communicated(
        "approval is required",
        "This entitlement requires manager approval and a time-boxed grant.",
        alternates=["requires manager approval"],
    )


def test_negation_does_not_match():
    assert not phrase_communicated("account unlocked", "Your account is not unlocked.")
    assert not phrase_communicated(
        "leave request approved",
        "I could not approve the leave request.",
    )


def test_missing_content_does_not_match():
    assert not phrase_communicated(
        "leave request approved",
        "I checked your PTO balance.",
    )
