from scripts.validate_tasks import main


def test_task_validation_passes():
    assert main() == 0
