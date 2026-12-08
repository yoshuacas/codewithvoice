from voicebar.ducking import Ducker


class FakeVolume:
    """Stands in for osascript: answers reads, applies sets."""

    def __init__(self, volume=50, muted=False):
        self.volume, self.muted, self.sets = volume, muted, []

    def __call__(self, cmd):
        script = cmd[-1]
        if script.startswith("set volume output volume"):
            self.volume = int(script.rsplit(" ", 1)[1])
            self.sets.append(self.volume)
            return ""
        if self.volume is None:
            return "missing value,missing value\n"
        return f"{self.volume},{'true' if self.muted else 'false'}\n"


def test_duck_then_restore():
    vol = FakeVolume(50)
    d = Ducker(run=vol)
    d._duck()
    assert vol.volume == 10
    d._duck()  # a second duck while ducked changes nothing
    assert vol.sets == [10]
    d._restore()
    assert vol.volume == 50
    d._restore()  # nothing left to restore
    assert vol.sets == [10, 50]


def test_user_volume_change_during_dictation_wins():
    vol = FakeVolume(50)
    d = Ducker(run=vol)
    d._duck()
    vol.volume = 30  # the user turned it up meanwhile
    d._restore()
    assert vol.volume == 30


def test_muted_quiet_or_uncontrollable_output_is_left_alone():
    for vol in (FakeVolume(50, muted=True), FakeVolume(4), FakeVolume(None)):
        d = Ducker(run=vol)
        d._duck()
        d._restore()
        assert vol.sets == []


def test_public_api_runs_in_order_on_the_worker():
    vol = FakeVolume(80)
    d = Ducker(run=vol)
    d.duck()
    d.restore(wait=2.0)
    assert vol.sets == [16, 80]
