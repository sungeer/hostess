import builtins

from src import settings
from src.main import main


def _patch_settings(monkeypatch):
    monkeypatch.setattr(settings, 'LLM_BASE_URL', 'https://example.com/v1')
    monkeypatch.setattr(settings, 'LLM_KEY', 'test-key')
    monkeypatch.setattr(settings, 'LLM_MODEL', 'test-model')


def test_single_ctrl_c_does_not_exit(monkeypatch):
    _patch_settings(monkeypatch)
    calls = {'n': 0}

    def fake_input(prompt=''):
        calls['n'] += 1
        if calls['n'] == 1:
            raise KeyboardInterrupt
        return '/exit'

    monkeypatch.setattr(builtins, 'input', fake_input)

    main()

    assert calls['n'] == 2


def test_double_ctrl_c_exits(monkeypatch):
    _patch_settings(monkeypatch)
    calls = {'n': 0}

    def fake_input(prompt=''):
        calls['n'] += 1
        raise KeyboardInterrupt

    monkeypatch.setattr(builtins, 'input', fake_input)

    main()

    assert calls['n'] == 2
