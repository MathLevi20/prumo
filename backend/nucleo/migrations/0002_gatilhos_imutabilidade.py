"""Gatilhos PostgreSQL que impedem UPDATE e DELETE nos registros de prova (RNF-03)."""
from django.db import migrations

from nucleo.imutavel import SQL_FUNCAO, sql_gatilho

TABELAS = [
    "nucleo_versaodocumento",
    "nucleo_situacaodocumento",
    "nucleo_evidencia",
    "nucleo_resposta",
    "nucleo_decisao",
    "nucleo_evento",
    "nucleo_medicaoindicador",
    "contas_registroacesso",
]


def operacoes():
    ops = [migrations.RunSQL(SQL_FUNCAO, "DROP FUNCTION IF EXISTS prumo_bloqueia_alteracao() CASCADE;")]
    for tabela in TABELAS:
        criar, remover = sql_gatilho(tabela)
        ops.append(migrations.RunSQL(criar, remover))
    return ops


class Migration(migrations.Migration):
    dependencies = [
        ("nucleo", "0001_initial"),
        ("contas", "0001_initial"),
    ]

    operations = operacoes()
