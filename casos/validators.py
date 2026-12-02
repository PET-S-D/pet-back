# -*- coding: utf-8 -*-
"""Validação e normalização de CPF (identificador do caso)."""

import re

from django.core.exceptions import ValidationError


def _digitos(valor):
    return re.sub(r"\D", "", valor or "")


def _dv(base):
    """Dígito verificador de uma base numérica (string)."""
    soma = sum(int(d) * p for d, p in zip(base, range(len(base) + 1, 1, -1)))
    resto = (soma * 10) % 11
    return "0" if resto == 10 else str(resto)


def cpf_valido(cpf):
    """True se os 11 dígitos formam um CPF válido (dígitos verificadores)."""
    cpf = _digitos(cpf)
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    return cpf[9] == _dv(cpf[:9]) and cpf[10] == _dv(cpf[:10])


def validar_cpf(valor):
    """
    Valida e NORMALIZA um CPF. Retorna os 11 dígitos (sem máscara).
    Levanta ValidationError se inválido.
    """
    cpf = _digitos(valor)
    if not cpf_valido(cpf):
        raise ValidationError("CPF inválido.")
    return cpf


def formatar_cpf(cpf):
    """Formata 11 dígitos como 000.000.000-00 (se possível)."""
    cpf = _digitos(cpf)
    if len(cpf) != 11:
        return cpf
    return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"
