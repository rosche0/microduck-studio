from math import degrees

from simulation.expressions import IDLE_TICKS, REPEAT_PUSH_TICKS, YAWN_IDLE_TICKS, Emotion, Reactions


def observe(reactions, *, force=0, fallen=False, steady=True, animate=True, idle=False):
    reactions.observe(force_n=force, fallen=fallen, steady=steady, idle=idle, animate=animate)


def test_pushes_count_once_per_pulse_and_broader_intervals_reset_the_reaction():
    reactions = Reactions()
    observe(reactions, force=1.15)
    assert reactions.emotion == Emotion.SCARED
    for _ in range(7):
        observe(reactions, force=1.15)
    assert reactions.emotion == Emotion.SCARED
    observe(reactions)
    observe(reactions, force=1.15)
    assert reactions.emotion == Emotion.OFFENDED
    for _ in range(REPEAT_PUSH_TICKS):
        observe(reactions)
    observe(reactions, force=1.15)
    assert reactions.emotion == Emotion.SCARED and reactions.reason == "spinta"
    observe(reactions)
    observe(reactions, force=4.0)
    assert reactions.emotion == Emotion.SCARED


def test_a_fall_takes_precedence_and_queues_the_gesture_until_steady():
    reactions = Reactions()
    reactions.interact(Emotion.HAPPY, "carezza")
    observe(reactions, force=4, fallen=True, steady=False, animate=False)
    for _ in range(250):
        observe(reactions, steady=False, animate=False)
    reactions.interact(Emotion.CURIOUS, "richiamo")
    assert reactions.reason == "caduta" and reactions.pose() is None
    observe(reactions, animate=False)
    assert not reactions.fallen and reactions.gesture_ticks == 0
    for _ in range(110):
        observe(reactions)
    assert reactions.emotion == Emotion.CALM


def test_boredom_starts_at_the_idle_threshold_and_an_interaction_clears_it():
    reactions = Reactions()
    for _ in range(IDLE_TICKS - 1):
        observe(reactions, idle=True)
    assert reactions.emotion == Emotion.CALM
    observe(reactions, idle=True)
    assert reactions.emotion == Emotion.BORED
    reactions.interact(Emotion.HAPPY, "carezza")
    assert reactions.emotion == Emotion.HAPPY and reactions.idle_ticks == 0


def test_long_idle_yawn_uses_the_documented_pitch_and_opening_and_yields_to_activity():
    reactions = Reactions()
    for _ in range(YAWN_IDLE_TICKS - 1):
        observe(reactions, idle=True)
    assert reactions.emotion == Emotion.BORED
    observe(reactions, idle=True)
    assert reactions.emotion == Emotion.TIRED
    for _ in range(70):
        observe(reactions, idle=True)
    pose = reactions.pose()
    assert abs(pose.head_rad[1] + .15) < .00001
    assert abs(degrees(pose.beak_rad_from_closed) - 21) < .00001
    reactions.activity()
    assert reactions.emotion == Emotion.CALM and reactions.pose() is None
