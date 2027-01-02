"""Canal de e-mail e entrega multicanal (Telegram e/ou Gmail)."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from notifier import canais, email


def _vaga():
    return SimpleNamespace(
        id="abc123",
        titulo="Customer Success Manager",
        empresa="Empresa <Teste>",
        local="São Paulo, SP",
        modalidade="Remoto",
        senioridade="Sênior",
        relevancia=9,
        motivo="cargo forte",
        site="Gupy",
        link="https://exemplo.com/vaga",
        publicado_em="2027-01-02",
        publicado_em_legivel="hoje",
        publicacao_antiga=False,
    )


def _configurar_email(monkeypatch):
    monkeypatch.setattr(email, "NOTIFICAR_EMAIL", True)
    monkeypatch.setattr(email, "EMAIL_DESTINO", "destino@exemplo.com")
    monkeypatch.setattr(email, "SMTP_USUARIO", "remetente@exemplo.com")
    monkeypatch.setattr(email, "SMTP_SENHA_APP", "senha-de-app")


def test_email_sem_configuracao_nao_envia(monkeypatch):
    monkeypatch.setattr(email, "EMAIL_DESTINO", "")
    with patch.object(email.smtplib, "SMTP") as smtp:
        assert email.enviar_email("assunto", "corpo") is False
        smtp.assert_not_called()


def test_enviar_email_usa_starttls_e_login(monkeypatch):
    _configurar_email(monkeypatch)
    servidor = MagicMock()
    with patch.object(email.smtplib, "SMTP") as smtp:
        smtp.return_value.__enter__.return_value = servidor
        assert email.enviar_email("Assunto", "<b>Corpo</b> da vaga") is True
    servidor.starttls.assert_called_once()
    servidor.login.assert_called_once_with("remetente@exemplo.com", "senha-de-app")
    mensagem = servidor.send_message.call_args[0][0]
    assert mensagem["To"] == "destino@exemplo.com"
    assert mensagem["Subject"] == "Assunto"


def test_falha_smtp_retorna_false_sem_levantar(monkeypatch):
    _configurar_email(monkeypatch)
    with patch.object(email.smtplib, "SMTP", side_effect=OSError("rede")):
        assert email.enviar_email("Assunto", "corpo") is False


def test_notificar_vaga_email_monta_assunto_e_corpo(monkeypatch):
    _configurar_email(monkeypatch)
    with patch.object(email, "enviar_email", return_value=True) as enviar:
        assert email.notificar_vaga_email(_vaga()) is True
    assunto, corpo = enviar.call_args[0]
    assert "Customer Success Manager" in assunto
    assert "Empresa &lt;Teste&gt;" in corpo  # HTML escapado, como no Telegram
    assert "https://exemplo.com/vaga" in corpo


def test_digest_email_vazio_nao_envia(monkeypatch):
    _configurar_email(monkeypatch)
    with patch.object(email, "enviar_email") as enviar:
        assert email.enviar_digest_email([], "Brasil") is True
        enviar.assert_not_called()


def test_entrega_um_canal_ok_conta_como_entregue(monkeypatch):
    canais._avisos_enviados.clear()
    monkeypatch.setattr(canais, "telegram_ativo", lambda: True)
    monkeypatch.setattr(canais, "email_ativo", lambda: True)
    monkeypatch.setattr(canais.canal_telegram, "notificar_vaga", lambda job: True)
    monkeypatch.setattr(canais.canal_email, "notificar_vaga_email", lambda job, exploratoria=False: False)
    avisos = []
    monkeypatch.setattr(canais.canal_telegram, "enviar_mensagem", lambda texto: avisos.append(texto) or True)
    assert canais.notificar_vaga_canal(_vaga()) is True
    assert len(avisos) == 1  # quebra do e-mail não passa despercebida


def test_entrega_sem_canal_ativo_retorna_false(monkeypatch):
    monkeypatch.setattr(canais, "telegram_ativo", lambda: False)
    monkeypatch.setattr(canais, "email_ativo", lambda: False)
    assert canais.notificar_vaga_canal(_vaga()) is False


def test_so_email_quando_telegram_desligado(monkeypatch):
    monkeypatch.setattr(canais, "telegram_ativo", lambda: False)
    monkeypatch.setattr(canais, "email_ativo", lambda: True)
    monkeypatch.setattr(canais, "EMAIL_HEARTBEAT", False)
    enviados = []
    monkeypatch.setattr(
        canais.canal_email, "enviar_email",
        lambda assunto, texto: enviados.append(assunto) or True,
    )
    # Heartbeat vai por e-mail quando o Telegram está desligado.
    assert canais.enviar_alerta("💓 ativo", assunto="heartbeat", heartbeat=True) is True
    assert enviados == ["heartbeat"]


def test_heartbeat_nao_vai_por_email_com_telegram_ligado(monkeypatch):
    monkeypatch.setattr(canais, "telegram_ativo", lambda: True)
    monkeypatch.setattr(canais, "email_ativo", lambda: True)
    monkeypatch.setattr(canais, "EMAIL_HEARTBEAT", False)
    monkeypatch.setattr(canais.canal_telegram, "enviar_mensagem", lambda texto: True)
    with patch.object(canais.canal_email, "enviar_email") as enviar:
        assert canais.enviar_alerta("💓 ativo", assunto="heartbeat", heartbeat=True) is True
        enviar.assert_not_called()
