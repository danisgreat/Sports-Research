"""The published game-log models must work without private files."""

from threadpoolctl import threadpool_limits

from ml.sport_models import engine
from ml.sport_models.refresh import outcomes, portable
from ml.sport_models.refresh.log import run
from ml.sport_models.refresh.verify import NOW, examples, synthetic


def test_clean_checkout(monkeypatch, tmp_path):
    monkeypatch.setattr(outcomes, "STORE", tmp_path)
    monkeypatch.setattr(engine, "DEFAULT", tmp_path)
    text = examples()
    with threadpool_limits(1):
        assert portable.verify()["files"] == 9
        results = run(text, synthetic(text), NOW, synthetic=True, comparison=True)
    assert len(results) == 10
    for event in results:
        if event["game"]["sport"] == "Australian Rules":
            assert event["status"] == "HOLD" and "private" in event["reason"]
            continue
        assert event["status"] == "SYNTHETIC", event.get("reason")
        prediction = event["forecast"]
        assert len(prediction["pairs"][0]["cells"]) == 4
        if prediction["test"]:
            assert len(prediction["comparison"]["rows"]) == 4
