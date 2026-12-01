from training.progress import FRAME_PREFIX, TrainingProgress


def test_training_log_uses_complete_lines_and_excludes_pose_payloads_from_display():
    progress = TrainingProgress()
    progress.consume('  "cuda:0" : "NVIDIA GeForce RTX 4050 Laptop GPU" (6 GiB)\nLearning iter')
    assert progress.gpu == "NVIDIA GeForce RTX 4050 Laptop GPU" and not progress.iterations
    console = progress.consume('ation 0/3\r\nTotal steps: 256\n' + FRAME_PREFIX + '{"step":2}\nMean rew')
    assert "Learning iteration" in console and FRAME_PREFIX not in console
    assert progress.frame == {"step": 2} and progress.frames_received == 1
    progress.consume('ard: -7.33', finished=True)
    assert progress.iterations == {0: {"iteration": 0, "total_at_start": 3, "steps": 256, "reward": -7.33}}
