"""`summarize_mutation`: the one-line text never prints a missing value as ``None``."""

from freecad_buddy.usecases.transaction import summarize_mutation


def _block(**overrides):
    block = {
        "rolled_back": False,
        "rollback_proven": None,
        "snapshot_path": None,
        "post_verify": {"passed": False, "explanation": "volume changed"},
    }
    block.update(overrides)
    return block


def test_Should_omit_the_proof_clause_When_a_rollback_has_no_proof():
    # Arrange
    block = _block(rolled_back=True)

    # Act
    text = summarize_mutation(block)

    # Assert
    assert text == "Mutation rolled back: volume changed"


def test_Should_name_the_proof_When_a_rollback_has_one():
    # Arrange
    block = _block(rolled_back=True, rollback_proven="rolled_back_via_snapshot")

    # Act
    text = summarize_mutation(block)

    # Assert
    assert text == "Mutation rolled back (rolled_back_via_snapshot): volume changed"


def test_Should_say_the_snapshot_is_unknown_When_an_unproven_rollback_has_no_snapshot_path():
    # Arrange
    block = _block()

    # Act
    text = summarize_mutation(block)

    # Assert
    assert text == "Mutation failed and its rollback could not be proven: snapshot path unknown."


def test_Should_name_the_snapshot_When_an_unproven_rollback_kept_one():
    # Arrange
    block = _block(snapshot_path="/tmp/a.FCStd")

    # Act
    text = summarize_mutation(block)

    # Assert
    assert text == "Mutation failed and its rollback could not be proven: /tmp/a.FCStd."
