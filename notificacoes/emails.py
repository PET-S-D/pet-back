"""
Envio de e-mail para eventos críticos (S4-06).

Eventos críticos = notificações de tipo CASO_CRIADO e TRANSICAO cujo
`estado_novo` seja RECUSADO ou ENCERRADO. Comentários NÃO geram e-mail.

O envio reaproveita a geração de notificações (S4-02): um receiver de
`post_save` em `Notificacao` decide, a partir do tipo/payload, se aquela
notificação é crítica e, em caso positivo, dispara o e-mail para o
destinatário — desde que ele tenha optado por receber (`receber_emails=True`)
e possua um e-mail válido.
"""

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.template.loader import render_to_string

from casos.models import Caso

from .models import Notificacao

# Rótulos legíveis dos estados do caso, para montar as mensagens.
ESTADO_ROTULOS = dict(Caso.Estado.choices)

# Estados de transição considerados críticos para envio de e-mail.
ESTADOS_CRITICOS = {"RECUSADO", "ENCERRADO"}


def _e_evento_critico(notificacao):
    """Retorna True se a notificação representa um evento crítico (S4-06)."""
    if notificacao.tipo == Notificacao.Tipo.CASO_CRIADO:
        return True
    if notificacao.tipo == Notificacao.Tipo.TRANSICAO:
        return notificacao.payload.get("estado") in ESTADOS_CRITICOS
    if notificacao.tipo == Notificacao.Tipo.CONVIDADO:
        return True
    if notificacao.tipo in (
        Notificacao.Tipo.DECISAO_DESATIVACAO,
        Notificacao.Tipo.DECISAO_CADASTRO,
        Notificacao.Tipo.DECISAO_ALOCACAO,
    ):
        return True
    return False


def montar_mensagem(notificacao):
    """
    Monta o assunto e o texto principal da notificação a partir do
    tipo/payload, no mesmo espírito das mensagens exibidas no app.
    """
    payload = notificacao.payload or {}
    prontuario = payload.get("prontuario", "")
    autor = payload.get("autor", "")

    if notificacao.tipo == Notificacao.Tipo.CASO_CRIADO:
        assunto = f"Novo caso de matriciamento (prontuário {prontuario})"
        mensagem = (
            "Um novo caso de matriciamento foi aberto para a sua unidade e "
            "aguarda análise."
        )
    elif notificacao.tipo == Notificacao.Tipo.TRANSICAO:
        estado = payload.get("estado", "")
        estado_rotulo = ESTADO_ROTULOS.get(estado, estado)
        assunto = f"Caso atualizado: {estado_rotulo} (prontuário {prontuario})"
        mensagem = f'O caso mudou de estado para "{estado_rotulo}".'
        if autor:
            mensagem += f" Ação realizada por {autor}."
    elif notificacao.tipo == Notificacao.Tipo.CONVIDADO:
        assunto = f"Você foi adicionado a uma discussão (prontuário {prontuario})"
        mensagem = (
            "Você foi convidado para participar da discussão de um caso de "
            "matriciamento. Acesse a plataforma para acompanhar."
        )
    elif notificacao.tipo == Notificacao.Tipo.DECISAO_DESATIVACAO:
        alvo = payload.get("alvo_nome", "o profissional")
        aceita = payload.get("status") == "ACEITA"
        decisao = "aceita" if aceita else "recusada"
        assunto = f"Solicitação de desativação {decisao}"
        mensagem = f"Sua solicitação de desativação de {alvo} foi {decisao}."
        if payload.get("motivo"):
            mensagem += f" Motivo: {payload['motivo']}."
    elif notificacao.tipo == Notificacao.Tipo.DECISAO_CADASTRO:
        alvo = payload.get("alvo_nome", "o profissional")
        aceita = payload.get("status") == "ACEITA"
        decisao = "aprovado" if aceita else "recusado"
        assunto = f"Cadastro {decisao}"
        mensagem = f"O cadastro de {alvo} foi {decisao}."
        if payload.get("motivo"):
            mensagem += f" Motivo: {payload['motivo']}."
    elif notificacao.tipo == Notificacao.Tipo.DECISAO_ALOCACAO:
        alvo = payload.get("alvo_nome", "o profissional")
        aceita = payload.get("status") == "ACEITA"
        decisao = "aprovada" if aceita else "recusada"
        assunto = f"Alocação {decisao}"
        mensagem = f"Sua solicitação de alocação de {alvo} foi {decisao}."
        if payload.get("motivo"):
            mensagem += f" Motivo: {payload['motivo']}."
    else:  # COMENTARIO — não é crítico, mas mantemos a mensagem por completude.
        assunto = f"Novo comentário no caso (prontuário {prontuario})"
        mensagem = "Há um novo comentário na discussão do caso."
        if autor:
            mensagem = f"{autor} comentou na discussão do caso."

    return assunto, mensagem


def enviar_email_evento(notificacao):
    """
    Envia um e-mail referente à `notificacao` ao seu destinatário.

    Só envia se o destinatário tiver `receber_emails=True` e um e-mail não
    vazio. Usa `EmailMultiAlternatives` com corpo em texto puro + HTML com a
    identidade visual do Matrici@mente.
    """
    destinatario = notificacao.destinatario
    if not getattr(destinatario, "receber_emails", False):
        return False
    if not destinatario.email:
        return False

    assunto, mensagem = montar_mensagem(notificacao)
    prontuario = (notificacao.payload or {}).get("prontuario", "")

    contexto = {
        "nome": destinatario.get_full_name() or destinatario.email,
        "mensagem": mensagem,
        "prontuario": prontuario,
    }

    html = render_to_string("notificacoes/email_evento.html", contexto)
    texto = (
        f"Olá, {contexto['nome']}.\n\n"
        f"{mensagem}\n\n"
        f"Consulte o prontuário {prontuario} na plataforma Matrici@mente.\n"
    )

    email = EmailMultiAlternatives(
        subject=assunto,
        body=texto,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[destinatario.email],
    )
    email.attach_alternative(html, "text/html")
    email.send()
    return True


@receiver(post_save, sender=Notificacao)
def enviar_email_para_evento_critico(sender, instance, created, **kwargs):
    """Dispara e-mail apenas para notificações críticas recém-criadas."""
    if not created:
        return
    if _e_evento_critico(instance):
        enviar_email_evento(instance)
