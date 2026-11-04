from django.db import IntegrityError, InternalError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from .imutavel import RegistroImutavelError


def tratar_excecao(exc, contexto):
    resposta = exception_handler(exc, contexto)
    if resposta is not None:
        return resposta
    if isinstance(exc, RegistroImutavelError):
        return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
    if isinstance(exc, (IntegrityError, InternalError)):
        texto = str(exc)
        if "imutavel" in texto.lower():
            return Response({"detail": "Registros de prova não podem ser alterados nem apagados."}, status=status.HTTP_409_CONFLICT)
        if "unique" in texto.lower() or "duplicate" in texto.lower():
            return Response({"detail": "Já existe um registro com esses dados."}, status=status.HTTP_409_CONFLICT)
    return None
