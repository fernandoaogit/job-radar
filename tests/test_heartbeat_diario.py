import main
from core.perfis import PERFIL_BR


def test_heartbeat_retries_failed_delivery_and_records_only_success(monkeypatch):
    metadata = {}
    attempts = []
    monkeypatch.setattr(main, 'obter_metadado', metadata.get)
    monkeypatch.setattr(main, 'definir_metadado', metadata.__setitem__)

    def send(message, assunto=None, heartbeat=False):
        attempts.append(message)
        return len(attempts) > 1

    monkeypatch.setattr(main, 'enviar_alerta', send)
    main._enviar_heartbeat_diario(PERFIL_BR, 0, [], 3)
    assert not metadata
    main._enviar_heartbeat_diario(PERFIL_BR, 0, [], 3)
    assert metadata.get('heartbeat_ultimo_dia_brasil')
    assert '0 vaga(s)' in attempts[-1]
    main._enviar_heartbeat_diario(PERFIL_BR, 0, [], 3)
    assert len(attempts) == 2
