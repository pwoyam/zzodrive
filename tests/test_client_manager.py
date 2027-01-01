"""Tests for the persistent Telegram client manager."""
import asyncio
import threading

from zzodrive import client_manager, config


def test_concurrent_get_client_creates_single_instance(tmp_config, monkeypatch):
    config.set_value("ZZODRIVE_BOT_TOKEN", "123:fake-token")

    created = []

    class FakeClient:
        def __init__(self, *args, **kwargs):
            self._connected = False
            self.handlers = []
            created.append(self)

        async def start(self, bot_token=None):
            # Simulate a slow Telegram handshake; a second caller arriving
            # during this await must not create another client.
            await asyncio.sleep(0.2)
            self._connected = True

        def is_connected(self):
            return self._connected

        async def disconnect(self):
            self._connected = False

        def on(self, event):
            def decorator(fn):
                self.handlers.append(fn)
                return fn
            return decorator

    monkeypatch.setattr(client_manager, "TelegramClient", FakeClient)
    monkeypatch.setattr(client_manager, "_CLIENT", None)
    monkeypatch.setattr(client_manager, "_CLIENT_LOCK", None)
    monkeypatch.setattr(client_manager, "_LOOP", None)
    monkeypatch.setattr(client_manager, "_THREAD", None)

    results = []
    errors = []

    def call():
        try:
            results.append(client_manager.run(client_manager._get_client()))
        except Exception as e:  # pragma: no cover - test failure detail
            errors.append(e)

    threads = [threading.Thread(target=call) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert len(created) == 1, f"expected 1 client, got {len(created)}"
    assert len(results) == 3
    assert all(r is results[0] for r in results)

    # A subsequent call reuses the connected client
    again = client_manager.run(client_manager._get_client())
    assert again is results[0]
    assert len(created) == 1

    client_manager.run(client_manager._close_client())
    assert client_manager._CLIENT is None
