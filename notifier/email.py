"""Canal de e-mail do JobRadar (SMTP, ex.: Gmail com senha de app).

Espelha as vagas do Telegram no Gmail de Fernando, sem serviço pago:
smtplib da biblioteca padrão, credenciais só por variável de ambiente
(secrets do GitHub Actions). Sem EMAIL_DESTINO/SMTP_USUARIO/SMTP_SENHA_APP
o canal fica inativo e nada muda no comportamento atual.

Desligar o Telegram no futuro = NOTIFICAR_TELEGRAM=0 (variável do repo);
o e-mail passa a ser o único canal e o heartbeat diário vai por e-mail.
"""

import html
import re
import smtplib
from email.message import EmailMessage

from core.config import (
    EMAIL_DESTINO,
    NOTIFICAR_EMAIL,
    SMTP_HOST,
    SMTP_PORTA,
    SMTP_SENHA_APP,
    SMTP_USUARIO,
)
from core.logger import get_logger
from notifier.telegram import montar_digest, montar_texto_vaga

logger = get_logger()


def email_configurado() -> bool:
    return bool(NOTIFICAR_EMAIL and EMAIL_DESTINO and SMTP_USUARIO and SMTP_SENHA_APP)


def _texto_puro(texto_html: str) -> str:
    sem_tags = re.sub(r"<[^>]+>", "", texto_html)
    return html.unescape(sem_tags)


def enviar_email(assunto: str, texto_html: str) -> bool:
    if not email_configurado():
        logger.warning("E-mail não configurado (destino/usuário/senha ausentes). Pulando envio.")
        return False

    mensagem = EmailMessage()
    mensagem["Subject"] = assunto
    mensagem["From"] = SMTP_USUARIO
    mensagem["To"] = EMAIL_DESTINO
    mensagem.set_content(_texto_puro(texto_html))
    corpo_html = texto_html.replace("\n", "<br>\n")
    mensagem.add_alternative(
        f'<div style="font-family: sans-serif; font-size: 15px; line-height: 1.5;">{corpo_html}</div>',
        subtype="html",
    )

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORTA, timeout=15) as servidor:
            servidor.starttls()
            servidor.login(SMTP_USUARIO, SMTP_SENHA_APP)
            servidor.send_message(mensagem)
        return True
    except Exception as e:  # noqa: BLE001 - canal não pode derrubar o ciclo
        logger.error(f"Erro ao enviar e-mail: {type(e).__name__} (sem detalhe de credencial)")
        return False


def notificar_vaga_email(job, exploratoria: bool = False) -> bool:
    prefixo = "🧭 Vaga exploratória" if exploratoria else "🚨 Nova vaga"
    assunto = f"{prefixo}: {job.titulo} — {job.empresa} ({job.relevancia}/10)"
    return enviar_email(assunto, montar_texto_vaga(job, exploratoria=exploratoria))


def enviar_digest_email(vagas: list[tuple], rotulo_perfil: str) -> bool:
    if not vagas:
        return True
    assunto = f"📋 Digest diário JobRadar — {rotulo_perfil} ({len(vagas)} vaga(s))"
    corpo = "\n\n".join(montar_digest(vagas, rotulo_perfil))
    return enviar_email(assunto, corpo)
