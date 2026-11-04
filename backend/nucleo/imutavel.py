"""
Registros de prova imutáveis (RNF-03).

Duas camadas de proteção:
1. Na aplicação: ModeloImutavel recusa update e delete pelo ORM.
2. No banco: gatilhos PostgreSQL (migração nucleo/0002) recusam UPDATE e DELETE
   mesmo para quem acessa o banco por fora da aplicação.
"""
from django.db import models


class RegistroImutavelError(Exception):
    pass


class ConsultaImutavel(models.QuerySet):
    def update(self, **kwargs):
        raise RegistroImutavelError("Registros de prova não podem ser alterados.")

    def delete(self):
        raise RegistroImutavelError("Registros de prova não podem ser apagados.")


class ModeloImutavel(models.Model):
    objects = ConsultaImutavel.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.pk is not None and not self._state.adding:
            raise RegistroImutavelError(f"{self._meta.verbose_name} é imutável e não pode ser alterado(a).")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RegistroImutavelError(f"{self._meta.verbose_name} é imutável e não pode ser apagado(a).")


SQL_FUNCAO = """
CREATE OR REPLACE FUNCTION prumo_bloqueia_alteracao() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'Registro imutavel (%): alteracao e exclusao nao sao permitidas.', TG_TABLE_NAME
        USING ERRCODE = 'integrity_constraint_violation';
END;
$$ LANGUAGE plpgsql;
"""


def sql_gatilho(tabela: str) -> tuple[str, str]:
    criar = (
        f"DROP TRIGGER IF EXISTS {tabela}_imutavel ON {tabela};"
        f"CREATE TRIGGER {tabela}_imutavel BEFORE UPDATE OR DELETE ON {tabela} "
        f"FOR EACH ROW EXECUTE FUNCTION prumo_bloqueia_alteracao();"
    )
    remover = f"DROP TRIGGER IF EXISTS {tabela}_imutavel ON {tabela};"
    return criar, remover
