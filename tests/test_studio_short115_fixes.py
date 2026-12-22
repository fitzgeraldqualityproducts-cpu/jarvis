"""The held test Short 115 (raindrop, 2026-12-22): one glass teardrop was copied into three scenes."""
import json

from studio import art, claude, video


def test_a_water_drop_gets_no_reference_picture():
    drop = "a clear, glassy water drop, rounded on top and slightly flattened underneath"
    assert art.shapeless(drop) and art.shapeless("a big raindrop") and art.shapeless("rain puddles")
    assert art.returning([{"art": "a", "things": [drop]}, {"art": "b", "things": [drop]}]) == []
    for solid in ("a red umbrella", "a glass of water", "a water bottle", "an airdrop crate"):
        assert not art.shapeless(solid)


def test_a_water_drop_is_not_put_in_front_of_every_picture(monkeypatch):
    lines = ["Could rain hurt you?", "A drop speeds up as it falls.", "It lands on your umbrella."]
    ans = {"objects": [{"name": "drop", "look": "a clear, glassy water drop, like a tiny bun"},
                       {"name": "umbrella", "look": "a big red umbrella with a wooden handle"}],
           "scenes": [{"type": "headline", "text": "Rain", "art": "a person in a wet street"},
                      {"type": "headline", "text": "Fall", "art": "rain streaks over green fields"},
                      {"type": "headline", "text": "Landing", "art": "one drop on an umbrella"}]}
    monkeypatch.setattr(claude, "ask_json", lambda *a, **k: ans)
    monkeypatch.setattr(art, "shots_on", lambda: True)
    monkeypatch.setattr(video, "local_plan_on", lambda: False)
    st = {"lines": [{"text": x, "beat": "setup"} for x in lines]}
    out = video.plan({"structure": json.dumps(st), "hook": lines[0], "body": "", "checks": "{}"})
    assert not any("glassy" in f"{sc.get('art')} {sc.get('things')}" for sc in out)
    assert any("red umbrella" in str(sc.get("things")) for sc in out)
