from django.core.management.base import BaseCommand
from django.db import transaction

from incorporacao.dados_base import ETAPAS, MODALIDADES, NOME_MODELO, ORGAOS, TIPOS_DOCUMENTO
from nucleo.models import EtapaModelo, ModeloJornada, Modalidade, Orgao, TipoDocumento


class Command(BaseCommand):
    help = "Carrega a configuração inicial (Anexos A e B): tipos de documento, modalidades, órgãos e o modelo de jornada base."

    @transaction.atomic
    def handle(self, *args, **opcoes):
        for nome, titular, fase, classificacao, fonte in TIPOS_DOCUMENTO:
            TipoDocumento.objects.update_or_create(
                nome=nome, defaults={"titular": titular, "fase": fase, "classificacao": classificacao, "fonte": fonte}
            )
        for nome, descricao, classificacao, financiamento in MODALIDADES:
            Modalidade.objects.update_or_create(
                nome=nome, defaults={"descricao": descricao, "classificacao": classificacao, "financiamento_caixa": financiamento}
            )
        for nome, tipo, uf in ORGAOS:
            Orgao.objects.update_or_create(nome=nome, defaults={"tipo": tipo, "uf": uf})

        modelo, criado = ModeloJornada.objects.get_or_create(
            nome=NOME_MODELO, versao=1,
            defaults={
                "situacao": ModeloJornada.Situacao.ATIVO,
                "descricao": "47 etapas em 13 fases, com dependências, condição de aplicação, fonte e classificação (Anexo A).",
            },
        )
        if criado:
            tipos = {t.nome: t for t in TipoDocumento.objects.all()}
            etapas = {}
            for ordem, (codigo, nome, fase, quem, _deps, condicao, classificacao, fonte, docs) in enumerate(ETAPAS, start=1):
                etapa = EtapaModelo.objects.create(
                    modelo=modelo, codigo=codigo, nome=nome, fase=fase, ordem=ordem * 10, quem_age=quem,
                    condicao=condicao, classificacao=classificacao, fonte=fonte,
                )
                etapa.documentos_esperados.set([tipos[d] for d in docs])
                etapas[codigo] = etapa
            for codigo, *_resto in ETAPAS:
                deps = _resto[3]
                etapas[codigo].depende_de.set([etapas[d] for d in deps])

        if opcoes.get("verbosity", 1) > 0:
            self.stdout.write(self.style.SUCCESS(
                f"Base carregada: {TipoDocumento.objects.count()} tipos de documento, {Modalidade.objects.count()} modalidades, "
                f"{Orgao.objects.count()} órgãos, modelo “{modelo}” com {modelo.etapas.count()} etapas."
            ))
