"""
Leituras consolidadas: painel, as seis perguntas, prazos, responsáveis,
relatório de andamento, resumo para reunião e texto para WhatsApp (cap. 10).

Todos os textos são gerados por modelo estruturado, sem IA.
"""
from collections import OrderedDict
from datetime import date, timedelta

from django.db.models import Prefetch, Q
from django.utils import timezone

from . import jornada
from .models import (
    EtapaEmpreendimento,
    Evento,
    Exigencia,
    Fase,
    Pendencia,
    Protocolo,
    Reuniao,
    SituacaoDocumento,
    VersaoDocumento,
    VinculoDocumento,
)

ABERTAS = Pendencia.ABERTAS


def _br(d: date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else "sem prazo"


def pendencia_resumo(p: Pendencia) -> dict:
    hoje = timezone.localdate()
    return {
        "id": p.id,
        "titulo": p.titulo,
        "empreendimento": {"id": p.empreendimento_id, "nome": p.empreendimento.nome},
        "etapa": {"id": p.etapa_id, "codigo": p.etapa.codigo, "nome": p.etapa.nome} if p.etapa_id else None,
        "origem": p.origem,
        "origem_label": p.get_origem_display(),
        "fundamento": p.fundamento,
        "responsavel": p.responsavel_nome,
        "responsavel_chave": p.responsavel_chave,
        "prazo": p.prazo,
        "dias_para_prazo": (p.prazo - hoje).days if p.prazo else None,
        "atrasada": p.atrasada,
        "prioridade": p.prioridade,
        "impeditiva": p.impeditiva,
        "situacao": p.situacao,
        "proxima_providencia": p.proxima_providencia,
    }


def _pendencias_abertas(empreendimentos):
    return (
        Pendencia.objects.filter(empreendimento__in=empreendimentos, situacao__in=ABERTAS)
        .select_related("empreendimento", "etapa", "responsavel_usuario", "responsavel_pessoa", "responsavel_orgao")
        .order_by("-impeditiva", "prazo", "id")
    )


def _ordenar_por_prazo(pendencias):
    return sorted(pendencias, key=lambda p: (not p.impeditiva, p.prazo or date.max, p.id))


def versoes_atuais_com_validade(empreendimentos):
    """Versão vigente de cada documento vinculado, com validade registrada."""
    vinculos = (
        VinculoDocumento.objects.filter(empreendimento__in=empreendimentos)
        .select_related("documento__tipo", "empreendimento")
        .prefetch_related(Prefetch("documento__versoes", queryset=VersaoDocumento.objects.order_by("-numero")))
    )
    itens = []
    for v in vinculos:
        versoes = list(v.documento.versoes.all())
        if versoes and versoes[0].validade:
            itens.append((v, versoes[0]))
    return itens


# ---------------------------------------------------------------------------
# Painel da carteira (RF-22)
# ---------------------------------------------------------------------------
def painel(empreendimentos_qs) -> dict:
    from .conformidade import verificar

    hoje = timezone.localdate()
    empreendimentos = list(
        empreendimentos_qs.select_related("empresa", "modalidade", "responsavel_interno").prefetch_related(
            Prefetch("etapas", queryset=EtapaEmpreendimento.objects.prefetch_related("depende_de")),
        )
    )
    abertas = list(_pendencias_abertas(empreendimentos_qs))
    por_emp: dict[int, list[Pendencia]] = {}
    for p in abertas:
        por_emp.setdefault(p.empreendimento_id, []).append(p)

    carteira = []
    for e in empreendimentos:
        etapas = list(e.etapas.all())
        pend = por_emp.get(e.id, [])
        fase = jornada.fase_atual(etapas)
        prazos = sorted(p.prazo for p in pend if p.prazo)
        carteira.append(
            {
                "id": e.id,
                "nome": e.nome,
                "empresa": str(e.empresa),
                "empresa_id": e.empresa_id,
                "municipio": e.municipio,
                "uf": e.uf,
                "modalidade": e.modalidade.nome,
                "situacao": e.situacao,
                "responsavel_interno": e.responsavel_interno.nome if e.responsavel_interno else None,
                "responsavel_interno_id": e.responsavel_interno_id,
                "fase_atual": fase,
                "fase_atual_nome": Fase(fase).label if fase else "Concluído",
                "progresso": jornada.progresso(etapas),
                "pendencias_abertas": len(pend),
                "impeditivas": sum(1 for p in pend if p.impeditiva),
                "atrasadas": sum(1 for p in pend if p.atrasada),
                "sem_responsavel": sum(1 for p in pend if p.responsavel_chave == "sem"),
                "em_exigencia": sum(1 for x in etapas if x.situacao == EtapaEmpreendimento.Situacao.EM_EXIGENCIA),
                "proximo_prazo": prazos[0] if prazos else None,
                "latitude": float(e.latitude) if e.latitude is not None else None,
                "longitude": float(e.longitude) if e.longitude is not None else None,
                "usa_bim": e.usa_bim,
                "conformidade": {k: v for k, v in verificar(e).items() if k in ("nota", "faixa", "contagem")},
            }
        )

    validades = versoes_atuais_com_validade(empreendimentos_qs)
    vencidos = sum(1 for _, ver in validades if ver.validade < hoje)
    a_vencer = sum(1 for _, ver in validades if hoje <= ver.validade <= hoje + timedelta(days=30))

    impedimentos = [pendencia_resumo(p) for p in abertas if p.impeditiva][:12]
    proximas = [pendencia_resumo(p) for p in _ordenar_por_prazo([p for p in abertas if not p.impeditiva])][:10]

    return {
        "indicadores": {
            "empreendimentos_ativos": sum(1 for e in empreendimentos if e.situacao == "ativo"),
            "pendencias_abertas": len(abertas),
            "impeditivas": sum(1 for p in abertas if p.impeditiva),
            "atrasadas": sum(1 for p in abertas if p.atrasada),
            "sem_responsavel": sum(1 for p in abertas if p.responsavel_chave == "sem"),
            "documentos_vencidos": vencidos,
            "documentos_a_vencer": a_vencer,
            "exigencias_abertas": Exigencia.objects.filter(
                protocolo__empreendimento__in=empreendimentos_qs,
                situacao__in=[Exigencia.Situacao.ABERTA, Exigencia.Situacao.NAO_ATENDIDA],
            ).count(),
        },
        "impedimentos": impedimentos,
        "proximas_providencias": proximas,
        "carteira": carteira,
    }


# ---------------------------------------------------------------------------
# As seis perguntas (cap. 1)
# ---------------------------------------------------------------------------
def ultima_reuniao(empreendimento) -> Reuniao | None:
    return empreendimento.reunioes.order_by("-data").first()


def mudancas_desde(empreendimento, desde) -> list[dict]:
    eventos = (
        Evento.objects.filter(empreendimento=empreendimento, criado_em__gte=desde)
        .exclude(acao__in=["download", "exportacao", "texto_gerado"])
        .select_related("usuario")
        .order_by("-criado_em")[:40]
    )
    return [
        {
            "quando": ev.criado_em,
            "acao": ev.acao,
            "descricao": ev.descricao,
            "usuario": ev.usuario.nome if ev.usuario else "Sistema",
        }
        for ev in eventos
    ]


def seis_perguntas(empreendimento) -> dict:
    etapas = list(empreendimento.etapas.prefetch_related("depende_de"))
    pend = list(_pendencias_abertas([empreendimento]))
    fase = jornada.fase_atual(etapas)
    ativas = [e for e in etapas if e.situacao in ("em_andamento", "em_exigencia")]
    disponiveis = jornada.etapas_disponiveis(etapas)
    impeditivas = [p for p in pend if p.impeditiva]
    reuniao = ultima_reuniao(empreendimento)
    desde = reuniao.data if reuniao else empreendimento.criado_em
    ordenadas = _ordenar_por_prazo(pend)
    proxima = ordenadas[0] if ordenadas else None

    def etapa_dict(e):
        return {"id": e.id, "codigo": e.codigo, "nome": e.nome, "fase": e.fase, "situacao": e.situacao, "prazo": e.prazo}

    return {
        "etapa": {
            "fase_atual": fase,
            "fase_atual_nome": Fase(fase).label if fase else "Jornada concluída",
            "progresso": jornada.progresso(etapas),
            "em_curso": [etapa_dict(e) for e in ativas],
            "disponiveis": [etapa_dict(e) for e in disponiveis[:8]],
            "fases": jornada.fases_resumo(etapas),
        },
        "impedimentos": {
            "pendencias": [pendencia_resumo(p) for p in impeditivas],
            "etapas_em_exigencia": [etapa_dict(e) for e in etapas if e.situacao == "em_exigencia"],
            "etapas_para_revisar": [
                {**etapa_dict(e), "motivo": e.motivo_revisao} for e in etapas if e.revisar
            ],
        },
        "quem_age": _agrupar_por_responsavel(pend),
        "proxima_providencia": pendencia_resumo(proxima) if proxima else None,
        "mudancas": {
            "desde": desde,
            "referencia": f"reunião de {timezone.localtime(reuniao.data):%d/%m/%Y}" if reuniao else "criação do empreendimento",
            "itens": mudancas_desde(empreendimento, desde),
        },
    }


def _agrupar_por_responsavel(pendencias) -> list[dict]:
    grupos: OrderedDict[str, dict] = OrderedDict()
    for p in sorted(pendencias, key=lambda p: (p.responsavel_chave != "sem", p.prazo or date.max)):
        chave = p.responsavel_chave
        if chave not in grupos:
            telefone = ""
            if p.responsavel_usuario_id:
                telefone = p.responsavel_usuario.telefone
            elif p.responsavel_pessoa_id:
                telefone = p.responsavel_pessoa.telefone
            grupos[chave] = {
                "chave": chave,
                "nome": p.responsavel_nome or "Sem responsável definido",
                "tipo": chave.split(":")[0],
                "telefone": telefone,
                "pendencias": [],
                "atrasadas": 0,
                "proximo_prazo": None,
            }
        g = grupos[chave]
        g["pendencias"].append(pendencia_resumo(p))
        g["atrasadas"] += 1 if p.atrasada else 0
        if p.prazo and (g["proximo_prazo"] is None or p.prazo < g["proximo_prazo"]):
            g["proximo_prazo"] = p.prazo
    return list(grupos.values())


def por_responsavel(empreendimentos_qs) -> list[dict]:
    return _agrupar_por_responsavel(list(_pendencias_abertas(empreendimentos_qs)))


# ---------------------------------------------------------------------------
# Prazos (RF-23)
# ---------------------------------------------------------------------------
def prazos(empreendimentos_qs, dias: int = 30) -> list[dict]:
    hoje = timezone.localdate()
    limite = hoje + timedelta(days=dias)
    itens = []

    def item(tipo, data, titulo, emp, detalhe="", responsavel="", ref=None, situacao=""):
        itens.append(
            {
                "tipo": tipo,
                "data": data,
                "titulo": titulo,
                "detalhe": detalhe,
                "responsavel": responsavel,
                "situacao": situacao,
                "empreendimento": {"id": emp.id, "nome": emp.nome},
                "ref": ref,
                "atrasado": data < hoje,
                "dias": (data - hoje).days,
            }
        )

    for p in _pendencias_abertas(empreendimentos_qs).filter(prazo__lte=limite):
        item("pendencia", p.prazo, p.titulo, p.empreendimento, p.proxima_providencia, p.responsavel_nome, p.id, p.situacao)

    etapas = EtapaEmpreendimento.objects.filter(
        empreendimento__in=empreendimentos_qs, prazo__lte=limite
    ).exclude(situacao__in=["concluida", "nao_se_aplica"]).select_related("empreendimento", "responsavel")
    for e in etapas:
        item("etapa", e.prazo, f"{e.codigo} · {e.nome}", e.empreendimento, e.get_fase_display(),
             e.responsavel.nome if e.responsavel else "", e.id, e.situacao)

    exigencias = Exigencia.objects.filter(
        protocolo__empreendimento__in=empreendimentos_qs,
        prazo_resposta__lte=limite,
        situacao__in=[Exigencia.Situacao.ABERTA, Exigencia.Situacao.NAO_ATENDIDA],
    ).select_related("protocolo__empreendimento", "protocolo__orgao")
    for x in exigencias:
        item("exigencia", x.prazo_resposta, f"Responder exigência — {x.protocolo.orgao.nome}",
             x.protocolo.empreendimento, x.descricao[:140], "", x.protocolo_id, x.situacao)

    protocolos = Protocolo.objects.filter(
        empreendimento__in=empreendimentos_qs, previsao_resposta__lte=limite,
        situacao__in=[Protocolo.Situacao.EM_ANALISE],
    ).select_related("empreendimento", "orgao")
    for pr in protocolos:
        item("protocolo", pr.previsao_resposta, f"Previsão de resposta — {pr.orgao.nome}", pr.empreendimento,
             f"Protocolo nº {pr.numero}: {pr.assunto}", pr.orgao.nome, pr.id, pr.situacao)

    for vinculo, versao in versoes_atuais_com_validade(empreendimentos_qs):
        if versao.validade <= limite:
            item("validade", versao.validade, f"Validade — {vinculo.documento}", vinculo.empreendimento,
                 f"Versão {versao.numero} · {versao.nome_original}", "", vinculo.documento_id, "")

    itens.sort(key=lambda i: (i["data"], i["tipo"]))
    return itens


# ---------------------------------------------------------------------------
# Textos estruturados
# ---------------------------------------------------------------------------
def texto_whatsapp(grupo: dict) -> str:
    if grupo["tipo"] == "orgao":
        saudacao = f"Olá, equipe da {grupo['nome']}! Tudo bem?"
    elif grupo["tipo"] == "sem":
        saudacao = "Olá! Tudo bem?"
    else:
        saudacao = f"Olá, {grupo['nome'].split(' ')[0]}! Tudo bem?"
    linhas = [saudacao, ""]
    linhas.append("Seguem as providências em aberto com você, para acompanharmos juntos:")
    por_emp: OrderedDict[str, list] = OrderedDict()
    for p in grupo["pendencias"]:
        por_emp.setdefault(p["empreendimento"]["nome"], []).append(p)
    for nome, lista in por_emp.items():
        linhas += ["", f"*{nome}*"]
        for p in lista:
            prazo = _br(p["prazo"])
            alerta = " ⚠️ *atrasada*" if p["atrasada"] else ""
            linhas.append(f"• {p['titulo']} — prazo {prazo}{alerta}")
            linhas.append(f"  ↳ {p['proxima_providencia']}")
    linhas += ["", "Qualquer dúvida, estamos à disposição.", "Equipe Repasse CCA"]
    return "\n".join(linhas)


def texto_resumo_reuniao(empreendimento, desde) -> str:
    dados = seis_perguntas(empreendimento)
    etapa = dados["etapa"]
    linhas = [
        f"RESUMO PARA REUNIÃO — {empreendimento.nome}",
        f"Gerado em {timezone.localtime():%d/%m/%Y %H:%M}",
        "",
        f"Fase atual: {etapa['fase_atual_nome']} · {etapa['progresso']['concluidas']} de "
        f"{etapa['progresso']['aplicaveis']} etapas concluídas ({etapa['progresso']['percentual']}%)",
    ]
    if etapa["em_curso"]:
        linhas.append("Em curso: " + "; ".join(f"{e['codigo']} {e['nome']}" for e in etapa["em_curso"]))
    linhas += ["", "IMPEDIMENTOS"]
    imp = dados["impedimentos"]["pendencias"]
    if imp:
        for p in imp:
            linhas.append(f"- {p['titulo']} · resp.: {p['responsavel'] or 'SEM RESPONSÁVEL'} · prazo {_br(p['prazo'])}")
            linhas.append(f"  Fundamento: {p['fundamento']}")
    else:
        linhas.append("- Nenhuma pendência impeditiva em aberto.")
    linhas += ["", "PRÓXIMAS PROVIDÊNCIAS"]
    grupos = dados["quem_age"]
    if grupos:
        for g in grupos:
            for p in g["pendencias"][:5]:
                linhas.append(f"- [{g['nome']}] {p['proxima_providencia']} (até {_br(p['prazo'])})")
    else:
        linhas.append("- Nenhuma pendência em aberto.")
    linhas += ["", f"O QUE MUDOU DESDE {desde:%d/%m/%Y}"]
    mudancas = mudancas_desde(empreendimento, desde)
    if mudancas:
        for m in mudancas[:25]:
            linhas.append(f"- {timezone.localtime(m['quando']):%d/%m} · {m['descricao']} ({m['usuario']})")
    else:
        linhas.append("- Nenhum registro no período.")
    return "\n".join(linhas)


def relatorio_andamento(empreendimento) -> dict:
    dados = seis_perguntas(empreendimento)
    hoje = timezone.localdate()
    pend = [pendencia_resumo(p) for p in _ordenar_por_prazo(list(_pendencias_abertas([empreendimento])))]
    protocolos = [
        {
            "id": pr.id,
            "orgao": pr.orgao.nome,
            "numero": pr.numero,
            "assunto": pr.assunto,
            "data_protocolo": pr.data_protocolo,
            "previsao_resposta": pr.previsao_resposta,
            "situacao": pr.situacao,
            "situacao_label": pr.get_situacao_display(),
        }
        for pr in empreendimento.protocolos.select_related("orgao").exclude(
            situacao__in=[Protocolo.Situacao.DEFERIDO, Protocolo.Situacao.INDEFERIDO]
        )
    ]
    validades = [
        {
            "documento": str(v.documento),
            "versao": ver.numero,
            "validade": ver.validade,
            "vencido": ver.validade < hoje,
        }
        for v, ver in versoes_atuais_com_validade([empreendimento])
        if ver.validade <= hoje + timedelta(days=60)
    ]
    return {
        "empreendimento": {
            "id": empreendimento.id,
            "nome": empreendimento.nome,
            "empresa": str(empreendimento.empresa),
            "modalidade": empreendimento.modalidade.nome,
            "municipio": f"{empreendimento.municipio}/{empreendimento.uf}",
            "responsavel_interno": empreendimento.responsavel_interno.nome if empreendimento.responsavel_interno else None,
        },
        "gerado_em": timezone.now(),
        "etapa": dados["etapa"],
        "impedimentos": dados["impedimentos"],
        "pendencias": pend,
        "protocolos": protocolos,
        "validades": sorted(validades, key=lambda v: v["validade"]),
        "mudancas": dados["mudancas"],
    }


# ---------------------------------------------------------------------------
# Indicadores do piloto (10.2)
# ---------------------------------------------------------------------------
def indicadores_apurados(empreendimentos_qs) -> dict:
    hoje = timezone.localdate()
    abertas = Pendencia.objects.filter(empreendimento__in=empreendimentos_qs, situacao__in=ABERTAS)
    sem_resp = abertas.filter(
        responsavel_usuario__isnull=True, responsavel_pessoa__isnull=True, responsavel_orgao__isnull=True
    ).count()

    devolucoes = SituacaoDocumento.objects.filter(
        situacao__in=[SituacaoDocumento.Situacao.DEVOLVIDO, SituacaoDocumento.Situacao.EM_EXIGENCIA],
        versao__documento__vinculos__empreendimento__in=empreendimentos_qs,
        registrado_em__date__gte=hoje - timedelta(days=90),
    ).distinct().count()

    tempos = []
    for x in Exigencia.objects.filter(protocolo__empreendimento__in=empreendimentos_qs).prefetch_related("respostas"):
        respostas = sorted(x.respostas.all(), key=lambda r: r.enviada_em)
        if respostas:
            tempos.append((respostas[0].enviada_em - x.recebida_em).days)
    tempo_exigencia = round(sum(tempos) / len(tempos), 1) if tempos else None

    return {
        "sem_responsavel": sem_resp,
        "devolucoes": devolucoes,
        "tempo_exigencia": tempo_exigencia,
        "tempo_exigencia_amostras": len(tempos),
        "tempo_dossie": None,
    }


def filtro_busca(qs, termo: str, campos: list[str]):
    if not termo:
        return qs
    condicao = Q()
    for campo in campos:
        condicao |= Q(**{f"{campo}__icontains": termo})
    return qs.filter(condicao)
