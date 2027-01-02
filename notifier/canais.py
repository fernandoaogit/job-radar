"""Entrega multicanal: Telegram e/ou e-mail, conforme configuração.

Regra de entrega: a vaga/digest conta como entregue se PELO MENOS UM
canal ativo confirmar. Exigir todos faria o ciclo repetir a vaga no
canal que funcionou (duplicata) quando o outro falhasse; o estado
(vaga vista/fila do digest) é único, não por canal. Falha de um canal
com sucesso do outro gera log de erro e um aviso único por execução no
canal que funcionou, para a quebra não passar despercebida.

Sem nenhum canal ativo, retorna False — mesmo comportamento de antes
quando o Telegram não estava configurado (tenta de novo no próximo
ciclo, sem marcar a vaga como vista).
"""

from core.config import EMAIL_HEARTBEAT, NOTIFICAR_TELEGRAM, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
from core.logger import get_logger
from notifier import email as canal_email
from notifier import telegram as canal_telegram

logger = get_logger()

_avisos_enviados: set[str] = set()


def telegram_ativo() -> bool:
    return bool(NOTIFICAR_TELEGRAM and TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)


def email_ativo() -> bool:
    return canal_email.email_configurado()


def _avisar_falha_canal(canal_falho: str, resultados: dict[str, bool]) -> None:
    if canal_falho in _avisos_enviados:
        return
    _avisos_enviados.add(canal_falho)
    texto = (
        f"⚠️ <b>JobRadar: canal {canal_falho} falhou</b>\n\n"
        "Uma entrega chegou por este canal, mas o outro falhou neste ciclo. "
        "Vale checar o log do GitHub Actions e as credenciais do canal."
    )
    if canal_falho == "e-mail" and resultados.get("telegram"):
        canal_telegram.enviar_mensagem(texto)
    elif canal_falho == "telegram" and resultados.get("email"):
        canal_email.enviar_email("⚠️ JobRadar: canal telegram falhou", texto)


def _entregar(resultados: dict[str, bool], descricao: str) -> bool:
    if not resultados:
        logger.warning(f"Nenhum canal de notificação ativo para {descricao}.")
        return False
    for canal, ok in resultados.items():
        if not ok:
            logger.error(f"Falha no canal {canal} ao entregar {descricao}.")
            if any(resultados.values()):
                _avisar_falha_canal(canal, resultados)
    return any(resultados.values())


def notificar_vaga_canal(job, exploratoria: bool = False) -> bool:
    resultados: dict[str, bool] = {}
    if telegram_ativo():
        if exploratoria:
            resultados["telegram"] = canal_telegram.notificar_vaga_exploratoria(job)
        else:
            resultados["telegram"] = canal_telegram.notificar_vaga(job)
    if email_ativo():
        resultados["email"] = canal_email.notificar_vaga_email(job, exploratoria=exploratoria)
    return _entregar(resultados, f"vaga '{job.titulo}'")


def enviar_digest_canal(vagas: list[tuple], rotulo_perfil: str) -> bool:
    if not vagas:
        return True
    resultados: dict[str, bool] = {}
    if telegram_ativo():
        resultados["telegram"] = canal_telegram.enviar_digest(vagas, rotulo_perfil)
    if email_ativo():
        resultados["email"] = canal_email.enviar_digest_email(vagas, rotulo_perfil)
    return _entregar(resultados, f"digest {rotulo_perfil}")


def enviar_alerta(texto: str, assunto: str, heartbeat: bool = False) -> bool:
    """Heartbeat, saúde e abortos.

    Heartbeat vai por e-mail só se EMAIL_HEARTBEAT estiver ligado ou se o
    Telegram estiver desligado (aí o e-mail é a única confirmação diária).
    Alertas de saúde/aborto vão para todos os canais ativos.
    """
    resultados: dict[str, bool] = {}
    if telegram_ativo():
        resultados["telegram"] = canal_telegram.enviar_mensagem(texto)
    if email_ativo() and (not heartbeat or EMAIL_HEARTBEAT or not telegram_ativo()):
        resultados["email"] = canal_email.enviar_email(assunto, texto)
    return _entregar(resultados, assunto)
