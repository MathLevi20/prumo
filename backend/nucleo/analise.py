"""Análise de dados da carteira e central de avisos (critério 6: dashboards e análise de dados)."""
from collections import Counter, defaultdict
from datetime import timedelta

from django.db.models import Count
from django.utils import timezone

from . import jornada
from .models import (
    EtapaEmpreendimento,
    Exigencia,
    Fase,
    Pendencia,
    SituacaoDocumento,
)
from .relatorios import prazos


def avisos(usuario, empreendimentos_qs) -> dict:
    """Central de avisos: atrasos, vencimentos próximos, exigências e revisões."""
    itens = []
    for i in prazos(empreendimentos_qs, dias=3):
        meu = bool(i["responsavel"]) and i["responsavel"] == getattr(usuario, "nome", None)
        itens.append({
            "tipo": i["tipo"], "titulo": i["titulo"], "empreendimento": i["empreendimento"], "data": i["data"],
            "dias": i["dias"], "gravidade": "alta" if i["dias"] < 0 else "media", "meu": meu, "ref": i["ref"],
        })
    for e in EtapaEmpreendimento.objects.filter(empreendimento__in=empreendimentos_qs, revisar=True).select_related("empreendimento"):
        itens.append({
            "tipo": "revisao", "titulo": f"Revisar etapa {e.codigo} · {e.nome}",
            "empreendimento": {"id": e.empreendimento_id, "nome": e.empreendimento.nome},
            "data": None, "dias": None, "gravidade": "media", "meu": e.responsavel_id == usuario.id, "ref": e.id,
        })
    itens.sort(key=lambda i: (i["gravidade"] != "alta", not i["meu"], i["dias"] if i["dias"] is not None else 99))
    return {"total": len(itens), "altas": sum(1 for i in itens if i["gravidade"] == "alta"), "itens": itens[:40]}


def analise(empreendimentos_qs) -> dict:
    hoje = timezone.localdate()
    emps = list(empreendimentos_qs.filter(situacao="ativo").prefetch_related("etapas__depende_de"))

    # carteira por fase atual
    por_fase = Counter(jornada.fase_atual(list(e.etapas.all())) or "concluido" for e in emps)
    fases = [{"fase": f.value, "nome": f.label, "total": por_fase.get(f.value, 0)} for f in Fase]

    # pendências
    pend = Pendencia.objects.filter(empreendimento__in=empreendimentos_qs)
    por_situacao = dict(pend.values_list("situacao").annotate(n=Count("id")))
    abertas = pend.filter(situacao__in=Pendencia.ABERTAS)
    origem_label = dict(Pendencia.Origem.choices)
    por_origem = [{"origem": o, "nome": origem_label.get(o, o), "total": n}
                  for o, n in abertas.values_list("origem").annotate(n=Count("id")).order_by("-n")]

    # fluxo semanal: criadas x concluídas (últimas 12 semanas)
    inicio = hoje - timedelta(weeks=11, days=hoje.weekday())
    semanas = [inicio + timedelta(weeks=i) for i in range(12)]
    criadas, concluidas = defaultdict(int), defaultdict(int)
    for c in pend.filter(criado_em__date__gte=inicio).values_list("criado_em", flat=True):
        d = timezone.localtime(c).date()
        criadas[d - timedelta(days=d.weekday())] += 1
    for c in pend.filter(concluida_em__date__gte=inicio).values_list("concluida_em", flat=True):
        d = timezone.localtime(c).date()
        concluidas[d - timedelta(days=d.weekday())] += 1
    fluxo = [{"semana": s, "criadas": criadas[s], "concluidas": concluidas[s]} for s in semanas]

    # exigências por órgão e tempo de resposta
    orgaos = defaultdict(lambda: {"total": 0, "abertas": 0, "tempos": []})
    for x in Exigencia.objects.filter(protocolo__empreendimento__in=empreendimentos_qs).select_related(
            "protocolo__orgao").prefetch_related("respostas"):
        o = orgaos[x.protocolo.orgao.nome]
        o["total"] += 1
        if x.situacao in ("aberta", "nao_atendida", "respondida"):
            o["abertas"] += 1
        respostas = sorted(r.enviada_em for r in x.respostas.all())
        if respostas:
            o["tempos"].append((respostas[0] - x.recebida_em).days)
    por_orgao = sorted(
        [{"orgao": k, "total": v["total"], "abertas": v["abertas"],
          "tempo_medio": round(sum(v["tempos"]) / len(v["tempos"]), 1) if v["tempos"] else None} for k, v in orgaos.items()],
        key=lambda i: -i["total"],
    )

    # retrabalho documental por tipo
    devolucoes = (SituacaoDocumento.objects.filter(
        situacao__in=["devolvido", "em_exigencia"], versao__documento__vinculos__empreendimento__in=empreendimentos_qs)
        .values("versao__documento__tipo__nome").annotate(n=Count("id", distinct=True)).order_by("-n")[:8])

    # progresso por empreendimento
    progresso = []
    for e in emps:
        p = jornada.progresso(list(e.etapas.all()))
        progresso.append({"id": e.id, "nome": e.nome, "percentual": p["percentual"], "concluidas": p["concluidas"], "aplicaveis": p["aplicaveis"]})

    return {
        "fases": fases,
        "pendencias": {
            "por_situacao": por_situacao,
            "por_origem": por_origem,
            "fluxo": fluxo,
            "atrasadas": sum(1 for p in abertas if p.prazo and p.prazo < hoje),
        },
        "orgaos": por_orgao,
        "devolucoes": [{"tipo": d["versao__documento__tipo__nome"], "total": d["n"]} for d in devolucoes],
        "progresso": sorted(progresso, key=lambda x: -x["percentual"]),
    }
