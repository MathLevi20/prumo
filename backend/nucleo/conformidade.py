"""
Verificação automática de regras (rule-checking) — critério 6 do Edital LC 243/2026.

Cada regra informa a natureza da sua fonte (norma oficial, orientação, método da
consultoria). Os alertas são apoio à decisão: a plataforma não decide por nenhum órgão.
"""
from datetime import timedelta

from django.utils import timezone

from .models import Exigencia, Pendencia, Protocolo, SituacaoDocumento
from .relatorios import versoes_atuais_com_validade

PESOS = {"alta": 15, "media": 6, "baixa": 2}


def _alerta(regra, severidade, titulo, detalhe, fonte, aba="resumo", ref=None):
    return {"regra": regra, "severidade": severidade, "titulo": titulo, "detalhe": detalhe,
            "fonte": fonte, "aba": aba, "ref": ref}


def verificar(emp) -> dict:
    hoje = timezone.localdate()
    alertas = []
    etapas = {e.codigo: e for e in emp.etapas.prefetch_related("depende_de")}

    def situacao(codigo):
        e = etapas.get(codigo)
        return e.situacao if e else None

    # --- Regras legais e de sequência (Lei 4.591/64 e COT) -----------------------------
    vendidas = emp.unidades.filter(situacao__in=["reservada", "vendida", "repassada"]).count()
    if vendidas and situacao("r02") not in ("concluida", "nao_se_aplica"):
        alertas.append(_alerta(
            "R10", "alta", f"{vendidas} unidade(s) comercializada(s) antes do registro da incorporação",
            "A venda de unidades só pode ocorrer após o registro do memorial (art. 32).",
            "Norma oficial · Lei 4.591/64, art. 32", "unidades"))
    if situacao("o01") in ("em_andamento", "concluida") and situacao("l02") != "concluida":
        alertas.append(_alerta(
            "R11", "alta", "Obra iniciada sem alvará de construção concluído",
            "A etapa o01 avançou, mas l02 (alvará) não está concluída.", "Orientação operacional · COT 091, Anexo I",
            "jornada", etapas["o01"].id))
    if situacao("k02") == "concluida" and situacao("r02") != "concluida":
        alertas.append(_alerta(
            "R13", "alta", "Contrato de financiamento sem registro da incorporação",
            "O registro da incorporação é exigido na contratação.", "Orientação operacional · decisão 13.3",
            "jornada", etapas["k02"].id))

    # --- Consistência da jornada ---------------------------------------------------------
    for e in etapas.values():
        if e.situacao == "concluida":
            pendentes = [d.codigo for d in e.depende_de.all() if not d.resolvida]
            if pendentes:
                alertas.append(_alerta(
                    "R05", "alta", f"Etapa {e.codigo} concluída com dependência em aberto",
                    f"Depende de {', '.join(pendentes)}, que foi reaberta ou não concluída.",
                    "Método da consultoria · princípio de dependências", "jornada", e.id))
        if e.revisar:
            alertas.append(_alerta("R06", "media", f"Etapa {e.codigo} marcada para revisão", e.motivo_revisao,
                                   "Método da consultoria · retornos", "jornada", e.id))

    # --- Pendências ----------------------------------------------------------------------
    abertas = list(emp.pendencias.filter(situacao__in=Pendencia.ABERTAS).select_related(
        "responsavel_usuario", "responsavel_pessoa", "responsavel_orgao"))
    for p in abertas:
        if p.responsavel_chave == "sem":
            alertas.append(_alerta("R02", "alta" if p.impeditiva else "media", "Pendência sem responsável",
                                   p.titulo, "Meta do piloto · nenhuma pendência sem dono", "pendencias", p.id))
        if p.atrasada:
            dias = (hoje - p.prazo).days
            alertas.append(_alerta("R03", "alta" if p.impeditiva else "media", f"Pendência em atraso há {dias} dia(s)",
                                   p.titulo, "Método da consultoria · prazos", "pendencias", p.id))

    # --- Exigências e protocolos ---------------------------------------------------------
    for x in Exigencia.objects.filter(protocolo__empreendimento=emp, situacao__in=["aberta", "nao_atendida"],
                                      prazo_resposta__isnull=False).select_related("protocolo__orgao"):
        dias = (x.prazo_resposta - hoje).days
        if dias < 0:
            alertas.append(_alerta("R04", "alta", f"Exigência de {x.protocolo.orgao} sem resposta e vencida",
                                   x.descricao[:160], "Orientação operacional · ciclo do órgão", "protocolos", x.protocolo_id))
        elif dias <= 3:
            alertas.append(_alerta("R04", "media", f"Exigência de {x.protocolo.orgao} vence em {dias} dia(s)",
                                   x.descricao[:160], "Orientação operacional · ciclo do órgão", "protocolos", x.protocolo_id))
    for pr in emp.protocolos.filter(situacao=Protocolo.Situacao.EM_ANALISE, previsao_resposta__lt=hoje).select_related("orgao"):
        alertas.append(_alerta("R09", "media", f"Previsão de resposta de {pr.orgao} ultrapassada",
                               f"Protocolo nº {pr.numero} — cobrar posição do órgão.", "Método da consultoria",
                               "protocolos", pr.id))

    # --- Documentos ----------------------------------------------------------------------
    for vinculo, versao in versoes_atuais_com_validade([emp]):
        if versao.validade < hoje:
            alertas.append(_alerta("R01", "alta", f"Documento vencido: {vinculo.documento}",
                                   f"Validade {versao.validade:%d/%m/%Y} (versão {versao.numero}).",
                                   "Orientação operacional · validade por versão", "documentos", vinculo.documento_id))
        elif versao.validade <= hoje + timedelta(days=15):
            alertas.append(_alerta("R01", "media", f"Documento vence em {(versao.validade - hoje).days} dia(s)",
                                   str(vinculo.documento), "Orientação operacional · validade por versão",
                                   "documentos", vinculo.documento_id))
    for vinculo in emp.vinculos_documento.select_related("documento"):
        ultima = vinculo.documento.versoes.order_by("-numero").first()
        if not ultima:
            continue
        sit = ultima.situacoes.order_by("-registrado_em", "-id").first()
        if sit and sit.situacao == SituacaoDocumento.Situacao.DEVOLVIDO:
            alertas.append(_alerta("R07", "media", f"Documento devolvido aguardando nova versão: {vinculo.documento}",
                                   sit.motivo, "Método da consultoria · retrabalho", "documentos", vinculo.documento_id))

    # --- Cadastro, Georreferenciamento e BIM/CDE -----------------------------------------
    if not emp.responsavel_interno_id:
        alertas.append(_alerta("R12", "baixa", "Empreendimento sem responsável interno", "Defina quem conduz na consultoria.",
                               "Método da consultoria"))
    if emp.latitude is None:
        alertas.append(_alerta("R14", "baixa", "Localização não informada", "Informe as coordenadas para o mapa da carteira.",
                               "Método da consultoria · georreferenciamento"))

    # Regra R15: Georreferenciamento — divergência entre área do polígono e matrícula (Lei 6.015/73, art. 213)
    for terreno in emp.terrenos.all():
        if terreno.area_m2 and terreno.area_calculada_m2 and float(terreno.area_m2) > 0:
            mat = float(terreno.area_m2)
            calc = float(terreno.area_calculada_m2)
            diff_pct = abs(calc - mat) / mat * 100.0
            if diff_pct > 5.0:
                sev = "alta" if diff_pct > 15.0 else "media"
                alertas.append(_alerta(
                    "R15", sev,
                    f"Divergência de {diff_pct:.1f}% entre área georreferenciada ({calc:,.0f} m²) e matrícula ({mat:,.0f} m²)",
                    "Verifique o levantamento topográfico ou avalie retificação administrativa de área no registro de imóveis.",
                    "Norma oficial · Lei 6.015/73, art. 213 (Georreferenciamento)", "unidades", terreno.id,
                ))

    # Regra R16: Rule-checking BIM / IFC (CDE ISO 19650 — Critérios 2 e 6 do Edital CAIXA LC 243/2026)
    from .bim import resumo_bim_empreendimento
    bim_res = resumo_bim_empreendimento(emp)
    if emp.usa_bim and bim_res["total_modelos"] == 0:
        alertas.append(_alerta(
            "R16", "baixa", "Empreendimento marcado com BIM, mas sem modelo IFC vinculado",
            "Anexe o arquivo .ifc ou gere o modelo paramétrico IFC4 na aba Documentos para habilitar o rule-checking.",
            "Critérios 2 e 6 · Edital CAIXA LC 243/7081-2026 (CDE/BIM)", "documentos",
        ))
    elif bim_res["divergencia_unidades"]:
        div = bim_res["divergencia_unidades"]
        alertas.append(_alerta(
            "R16", "media",
            f"Modelo BIM/IFC ({div['unidades_ifc']} unid.) diverge do cadastro ({div['unidades_cadastro']} unid.)",
            "O número de espaços habitacionais (IfcSpace) no arquivo IFC difere das unidades do empreendimento.",
            "Rule-checking BIM · ISO 19650 / Edital CAIXA LC 243/7081-2026", "documentos",
        ))

    ordem = {"alta": 0, "media": 1, "baixa": 2}
    alertas.sort(key=lambda a: ordem[a["severidade"]])
    nota = max(0, 100 - sum(PESOS[a["severidade"]] for a in alertas))
    return {
        "nota": nota,
        "faixa": "boa" if nota >= 80 else "atencao" if nota >= 50 else "critica",
        "contagem": {s: sum(1 for a in alertas if a["severidade"] == s) for s in PESOS},
        "alertas": alertas,
        "verificado_em": timezone.now(),
    }
