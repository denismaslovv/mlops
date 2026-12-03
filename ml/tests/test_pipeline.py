import pytest
import torch

from pipeline import Model, dataset, evaluate, load, save, train, train_epoch


@pytest.fixture
def split():
    return dataset(100)


@pytest.mark.unit
def test_dataset(split):
    train_data, test_data = split
    assert len(train_data) == 80
    assert len(test_data) == 20
    assert train_data.tensors[0].shape == (80, 3)
    assert torch.equal(train_data.tensors[0], dataset(100)[0].tensors[0])


@pytest.mark.unit
def test_invalid_dataset():
    with pytest.raises(ValueError):
        dataset(5)


@pytest.mark.unit
@pytest.mark.parametrize("width", [4, 16, 32])
def test_model(width):
    assert Model(width)(torch.ones(8, 3)).shape == (8, 1)


@pytest.mark.unit
def test_invalid_settings():
    with pytest.raises(ValueError):
        train(epochs=0)


@pytest.mark.integration
def test_training_step(split):
    model = Model()
    before = [p.detach().clone() for p in model.parameters()]
    loader = torch.utils.data.DataLoader(split[0], batch_size=16)
    loss = train_epoch(model, loader, torch.optim.Adam(model.parameters()))
    assert loss >= 0
    assert any(not torch.equal(p, old) for p, old in zip(model.parameters(), before))
    assert evaluate(model, split[1])["rmse"] >= 0


@pytest.mark.e2e
def test_train_save_reload(tmp_path):
    history = []
    model, metrics = train(callback=lambda epoch, values: history.append(values))
    assert len(history) == 40
    assert history[-1]["train_loss"] < history[0]["train_loss"]
    assert metrics["rmse"] < 0.3
    path = tmp_path / "model.pt"
    save(model, path)
    x = torch.zeros(4, 3)
    torch.testing.assert_close(model(x), load(path)(x))


@pytest.mark.e2e
def test_cli(monkeypatch, tmp_path):
    from pipeline import main

    output = tmp_path / "model.pt"
    monkeypatch.setattr("sys.argv", ["pipeline.py", "--epochs", "2", "--output", str(output)])
    main()
    assert output.exists()
