# -*- coding: utf-8 -*-
"""
Resumo automático (determinístico) de um caso de matriciamento.

Não usa IA: monta um texto e destaques a partir dos dados do próprio caso
(estado, tempo em aberto, última movimentação, contagens, reuniões). É
explicável e reprodutível — mesmas entradas, mesma saída.
"""

from django.utils import timezone

from .validators import formatar_cpf


def _dias(desde):
    if not desde:
        return 0
    return max((timezone.now() - desde).days, 0)


def _nome(user):
    if not user:
        return "—"
    return user.get_full_name() or user.get_username()


def resumo_caso(caso):
    """Devolve dict com `texto`, `destaques` (chips) e `ultima_movimentacao`."""
    estado_display = caso.get_estado_display()
    encerrado = caso.estado == caso.Estado.ENCERRADO
    recusado = caso.estado == caso.Estado.RECUSADO

    aberto_dias = _dias(caso.created_at)

    # Última movimentação (transição mais recente no histórico).
    ultima = caso.historico.select_related("autor").order_by("-created_at").first()
    ultima_mov = None
    if ultima:
        ultima_mov = {
            "texto": ultima.get_estado_novo_display(),
            "autor": _nome(ultima.autor),
            "data": ultima.created_at,
            "dias": _dias(ultima.created_at),
        }

    # Contagens.
    n_coment = caso.comentarios.count()
    n_msg = caso.mensagens.count()
    n_reun = caso.reunioes.count()
    n_anexos = caso.anexos.count()

    # Reuniões: próxima futura e última passada.
    agora = timezone.now()
    proxima = caso.reunioes.filter(data_hora__gte=agora).order_by("data_hora").first()
    ultima_reun = (
        caso.reunioes.filter(data_hora__lt=agora).order_by("-data_hora").first()
    )

    # ── Texto ────────────────────────────────────────────────────────────
    origem = caso.unidade_origem.nome if caso.unidade_origem_id else "—"
    destino = caso.unidade_destino.nome if caso.unidade_destino_id else "—"
    espec = caso.especialidade.nome if caso.especialidade_id else None

    frases = []
    abertura = (
        f"Caso {formatar_cpf(caso.prontuario)} encaminhado de {origem} para {destino}"
    )
    if espec:
        abertura += f" ({espec})"
    abertura += "."
    frases.append(abertura)

    if encerrado:
        frases.append(
            f"Encerrado após {ultima_mov['dias']} dia(s) sem movimentação"
            if ultima_mov
            else "Caso encerrado."
        )
        if caso.parecer_final:
            frases.append(f"Parecer: {caso.parecer_final}")
    elif recusado:
        frases.append("Encaminhamento recusado.")
    else:
        frases.append(
            f"Em andamento ({estado_display}), aberto há {aberto_dias} dia(s)."
        )
        if ultima_mov:
            frases.append(
                f"Última movimentação: {ultima_mov['texto']} por "
                f"{ultima_mov['autor']}, há {ultima_mov['dias']} dia(s)."
            )

    if proxima:
        frases.append(
            "Próxima reunião em "
            f"{timezone.localtime(proxima.data_hora):%d/%m/%Y às %H:%M}."
        )
    elif ultima_reun and not encerrado:
        frases.append(
            "Última reunião em "
            f"{timezone.localtime(ultima_reun.data_hora):%d/%m/%Y}."
        )

    interacoes = []
    if n_coment:
        interacoes.append(f"{n_coment} comentário(s)")
    if n_msg:
        interacoes.append(f"{n_msg} mensagem(ns) no chat")
    if n_anexos:
        interacoes.append(f"{n_anexos} anexo(s)")
    if interacoes:
        frases.append("Registra " + ", ".join(interacoes) + ".")

    # ── Destaques (chips) ────────────────────────────────────────────────
    destaques = [{"label": "Estado", "valor": estado_display}]
    if not encerrado and not recusado:
        destaques.append({"label": "Aberto há", "valor": f"{aberto_dias} dia(s)"})
    destaques.append({"label": "Reuniões", "valor": str(n_reun)})
    destaques.append({"label": "Anexos", "valor": str(n_anexos)})
    destaques.append({"label": "Comentários", "valor": str(n_coment)})

    return {
        "texto": " ".join(frases),
        "destaques": destaques,
        "ultima_movimentacao": ultima_mov,
        "proxima_reuniao": (
            timezone.localtime(proxima.data_hora).isoformat() if proxima else None
        ),
    }
