import numpy as np

from training.pose_stream import EVENTS, MAX_PREVIEW_WORLDS, PoseBatch, encode_batch
from training.progress import FRAME_PREFIX, POSE_SAMPLES_IN_LOG, TrainingProgress


def test_training_log_uses_complete_lines_and_excludes_pose_payloads_from_display():
    progress = TrainingProgress()
    progress.consume('  "cuda:0" : "NVIDIA GeForce RTX 4050 Laptop GPU" (6 GiB)\nLearning iter')
    assert progress.gpu == "NVIDIA GeForce RTX 4050 Laptop GPU" and not progress.iterations
    console = progress.consume('ation 0/3\r\nTotal steps: 256\n' + FRAME_PREFIX + '{"step":2}\nMean rew')
    assert "Learning iteration" in console and FRAME_PREFIX not in console
    assert progress.frame == {"step": 2} and progress.frames_received == 1
    progress.consume('ard: -7.33', finished=True)
    assert progress.iterations == {0: {"iteration": 0, "total_at_start": 3, "steps": 256, "reward": -7.33}}


def test_training_keeps_a_bounded_pose_sample_and_reports_saved_checkpoints():
    progress = TrainingProgress()
    frames = "".join(f'{FRAME_PREFIX}{{"step":{step}}}\n' for step in range(POSE_SAMPLES_IN_LOG + 3))
    progress.consume(frames + "[Studio] Checkpoint salvato: model_50.pt\n")
    assert progress.saved_checkpoint == "model_50.pt"
    assert progress.frames_received == POSE_SAMPLES_IN_LOG + 3
    assert len(progress.log_poses) == POSE_SAMPLES_IN_LOG
    assert progress.frame["step"] == POSE_SAMPLES_IN_LOG + 2


def test_all_128_poses_and_events_survive_pipe_fragmentation():
    rows = np.zeros((MAX_PREVIEW_WORLDS, 8 + len(EVENTS)), dtype=np.float32)
    rows[:, 0] = np.arange(MAX_PREVIEW_WORLDS) / 100
    rows[:, 3] = 1
    rows[-1, 7:] = (0.25, 4, 2, 1, 60, 59, 1)
    data = encode_batch(61, 128, ("head_yaw",), rows)
    progress = TrainingProgress()
    assert progress.consume(data[:99]) == "" and progress.frame is None
    assert progress.consume(data[99:] + "\n") == ""
    frame = progress.frame
    assert isinstance(frame, PoseBatch) and len(frame) == 128 and frame.step == 61
    np.testing.assert_array_equal(frame.rows, rows)
    last = frame.sample(127)
    assert last["joints"]["head_yaw"] == 0.25 and last["events"]["timeouts"] == 2
    assert last["events"]["reset_step"] == 60 and last["events"]["reset_timeout"] == 1


def test_corrupt_pose_packet_leaves_last_valid_frame_available():
    progress = TrainingProgress()
    progress.consume(FRAME_PREFIX + '{"step":2}\n')
    header = '{"v":2,"step":3,"environments":4,"count":4,"joint_names":["head_yaw"],"pose_f32":"*"}'
    assert progress.consume(FRAME_PREFIX + header + "\n") == ""
    assert progress.frame == {"step": 2} and progress.frames_received == 1
