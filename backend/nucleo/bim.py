"""
Inspeção automática de modelos BIM/IFC e ambiente comum de dados (CDE — ISO 19650).
Atende aos Critérios 2 e 6 do Edital CAIXA LC 243/7081-2026 (Hub de Moradia).
"""
from __future__ import annotations

import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from django.utils import timezone

CDE_ESTADOS = {
    "recebido": {"codigo": "WIP", "nome": "WIP · Trabalho em progresso", "tom": "warn", "norma": "ISO 19650-1, item 12.2"},
    "devolvido": {"codigo": "WIP", "nome": "WIP · Em revisão / devolvido", "tom": "risk", "norma": "ISO 19650-1, item 12.2"},
    "em_exigencia": {"codigo": "WIP", "nome": "WIP · Em exigência técnica", "tom": "risk", "norma": "ISO 19650-1, item 12.2"},
    "conferido": {"codigo": "SHARED", "nome": "SHARED · Compartilhado (conferido)", "tom": "info", "norma": "ISO 19650-1, item 12.3"},
    "protocolado": {"codigo": "PUBLISHED", "nome": "PUBLISHED · Submetido ao órgão", "tom": "brand", "norma": "ISO 19650-1, item 12.4"},
    "aprovado": {"codigo": "PUBLISHED", "nome": "PUBLISHED · Aprovado e publicado", "tom": "ok", "norma": "ISO 19650-1, item 12.4"},
    "superado": {"codigo": "ARCHIVED", "nome": "ARCHIVED · Arquivado (superado)", "tom": "neutral", "norma": "ISO 19650-1, item 12.5"},
}


def estado_cde(situacao: str | None) -> dict:
    return CDE_ESTADOS.get(
        situacao or "recebido",
        {"codigo": "WIP", "nome": "WIP · Em elaboração", "tom": "warn", "norma": "ISO 19650-1"},
    )


def _desescapar_ifc(texto: str) -> str:
    if not texto:
        return ""
    return texto.strip().strip("'")


@lru_cache(maxsize=256)
def _analisar_conteudo_ifc(sha256: str, texto: str) -> dict:
    esquema_m = re.search(r"FILE_SCHEMA\s*\(\s*\(\s*'([^']+)'", texto, re.IGNORECASE)
    esquema = esquema_m.group(1).upper() if esquema_m else "IFC4"

    fname_m = re.search(
        r"FILE_NAME\s*\(\s*'([^']*)'\s*,\s*'([^']*)'\s*,\s*\(([^)]*)\)\s*,\s*\(([^)]*)\)\s*,\s*'([^']*)'\s*,\s*'([^']*)'",
        texto,
        re.IGNORECASE,
    )
    data_modelo = fname_m.group(2)[:10] if fname_m and fname_m.group(2) else None
    ferramenta = _desescapar_ifc(fname_m.group(6)) if fname_m else "Exportador IFC"

    proj_m = re.search(r"IFCPROJECT\s*\([^,]*,[^,]*,\s*'([^']*)'", texto, re.IGNORECASE)
    projeto = proj_m.group(1) if proj_m else "Projeto BIM"

    pavimentos_nomes = re.findall(r"IFCBUILDINGSTOREY\s*\([^,]*,[^,]*,\s*'([^']*)'", texto, re.IGNORECASE)
    pavimentos_total = len(re.findall(r"=\s*IFCBUILDINGSTOREY\s*\(", texto, re.IGNORECASE))

    espacos_nomes = re.findall(r"IFCSPACE\s*\([^,]*,[^,]*,\s*'([^']*)'", texto, re.IGNORECASE)
    espacos_total = len(re.findall(r"=\s*IFCSPACE\s*\(", texto, re.IGNORECASE))

    # Unidades habitacionais: conta IFCSPACE com prefixo UH/Unidade/Apto ou, se todos forem unidades, o total de IFCSPACE
    unidades_uh = [
        n for n in espacos_nomes
        if any(p in n.lower() for p in ("uh", "unid", "apto", "apartamento", "casa", "lote"))
    ]
    unidades_ifc = len(unidades_uh) if unidades_uh else espacos_total

    elementos = {
        "paredes": len(re.findall(r"=\s*IFCWALL(?:STANDARDCASE)?\s*\(", texto, re.IGNORECASE)),
        "lajes": len(re.findall(r"=\s*IFCSLAB\s*\(", texto, re.IGNORECASE)),
        "portas": len(re.findall(r"=\s*IFCDOOR\s*\(", texto, re.IGNORECASE)),
        "janelas": len(re.findall(r"=\s*IFCWINDOW\s*\(", texto, re.IGNORECASE)),
        "pilares": len(re.findall(r"=\s*IFCCOLUMN\s*\(", texto, re.IGNORECASE)),
        "vigas": len(re.findall(r"=\s*IFCBEAM\s*\(", texto, re.IGNORECASE)),
    }
    total_entidades = len(re.findall(r"#\d+\s*=\s*IFC[A-Z0-9_]+\s*\(", texto, re.IGNORECASE))

    areas = [
        float(v)
        for v in re.findall(r"IFCQUANTITYAREA\s*\(\s*'[^']*'\s*,\s*[^,]*,\s*[^,]*,\s*([0-9]+(?:\.[0-9]+)?)", texto, re.IGNORECASE)
    ]
    area_construida_m2 = round(sum(areas), 2) if areas else None

    return {
        "valido_step": "ISO-10303-21" in texto[:200] or total_entidades > 0,
        "esquema": esquema,
        "projeto": projeto,
        "ferramenta": ferramenta or "Exportador IFC",
        "data_modelo": data_modelo,
        "pavimentos": pavimentos_total,
        "pavimentos_nomes": pavimentos_nomes[:20],
        "espacos": espacos_total,
        "unidades_ifc": unidades_ifc,
        "elementos": elementos,
        "total_elementos": sum(elementos.values()),
        "total_entidades": total_entidades,
        "area_construida_m2": area_construida_m2,
    }


def inspecionar_versao_ifc(versao) -> dict | None:
    """Se a versão for um arquivo .ifc, extrai os metadados BIM e o estado CDE (ISO 19650)."""
    if not versao or not versao.nome_original:
        return None
    ext = versao.nome_original.rsplit(".", 1)[-1].lower() if "." in versao.nome_original else ""
    if ext != "ifc":
        return None

    situacoes = list(versao.situacoes.all())
    situacao_atual = situacoes[0].situacao if situacoes else "recebido"
    cde = estado_cde(situacao_atual)

    texto = ""
    try:
        if versao.arquivo and Path(versao.arquivo.path).exists():
            with open(versao.arquivo.path, "r", encoding="utf-8", errors="ignore") as fp:
                texto = fp.read(2 * 1024 * 1024)
    except Exception:
        texto = ""

    info = _analisar_conteudo_ifc(versao.sha256, texto) if texto else {
        "valido_step": False,
        "esquema": "IFC4",
        "projeto": versao.nome_original,
        "ferramenta": "Não identificado",
        "data_modelo": None,
        "pavimentos": 0,
        "pavimentos_nomes": [],
        "espacos": 0,
        "unidades_ifc": 0,
        "elementos": {"paredes": 0, "lajes": 0, "portas": 0, "janelas": 0, "pilares": 0, "vigas": 0},
        "total_elementos": 0,
        "total_entidades": 0,
        "area_construida_m2": None,
    }
    return {
        **info,
        "cde": cde,
        "versao_id": versao.id,
        "versao_numero": versao.numero,
        "sha256": versao.sha256,
    }


def resumo_bim_empreendimento(emp) -> dict:
    """Consolida todos os modelos IFC vinculados ao empreendimento e verifica consistência."""
    from .models import VersaoDocumento
    from django.db.models import Prefetch

    vinculos = emp.vinculos_documento.select_related("documento__tipo", "etapa").prefetch_related(
        Prefetch("documento__versoes", queryset=VersaoDocumento.objects.order_by("-numero").prefetch_related("situacoes"))
    )
    modelos = []
    for v in vinculos:
        versoes = list(v.documento.versoes.all())
        ultima = versoes[0] if versoes else None
        if not ultima:
            continue
        inspecao = inspecionar_versao_ifc(ultima)
        if inspecao:
            modelos.append({
                "documento_id": v.documento_id,
                "titulo": str(v.documento),
                "tipo_nome": v.documento.tipo.nome,
                "etapa_codigo": v.etapa.codigo if v.etapa_id else None,
                "nome_original": ultima.nome_original,
                "tamanho": ultima.tamanho,
                "enviado_em": ultima.enviado_em,
                **inspecao,
            })

    unidades_cadastradas = emp.unidades.count() or (emp.unidades_previstas or 0)
    principal = modelos[0] if modelos else None
    divergencia_unidades = None
    if principal and principal["unidades_ifc"] > 0 and unidades_cadastradas > 0:
        if principal["unidades_ifc"] != unidades_cadastradas:
            divergencia_unidades = {
                "unidades_ifc": principal["unidades_ifc"],
                "unidades_cadastro": unidades_cadastradas,
                "diferenca": principal["unidades_ifc"] - unidades_cadastradas,
            }

    return {
        "usa_bim": emp.usa_bim,
        "total_modelos": len(modelos),
        "unidades_cadastro": unidades_cadastradas,
        "divergencia_unidades": divergencia_unidades,
        "modelos": modelos,
    }


def gerar_ifc_empreendimento(emp) -> bytes:
    """
    Gera um arquivo IFC4 (ISO-10303-21) paramétrico a partir dos dados reais do empreendimento
    (terreno, pavimentos, tipologias e unidades) para validação CDE / Rule-Checking.
    """
    agora = timezone.localtime(timezone.now()).strftime("%Y-%m-%dT%H:%M:%S")
    unidades = list(emp.unidades.select_related("tipologia").order_by("bloco", "andar", "identificacao"))
    total_unidades = len(unidades) or (emp.unidades_previstas or 16)
    andares_set = sorted({u.andar or 1 for u in unidades}) if unidades else [1, 2, 3, 4]
    area_media = 56.5
    tipologias = list(emp.tipologias.all())
    if tipologias and tipologias[0].area_privativa_m2:
        area_media = float(tipologias[0].area_privativa_m2)

    linhas = [
        "ISO-10303-21;",
        "HEADER;",
        "FILE_DESCRIPTION(('ViewDefinition [CoordinationView_V2.0]'),'2;1');",
        f"FILE_NAME('{emp.nome}.ifc','{agora}',('Equipe Técnica'),('{emp.empresa.razao_social}'),'Prumo CDE v1.0','Prumo BIM Generator (IFC4)','Autorizado');",
        "FILE_SCHEMA(('IFC4'));",
        "ENDSEC;",
        "DATA;",
        "#1=IFCPERSON($,'Responsavel Tecnico',$,$,$,$,$,$);",
        f"#2=IFCORGANIZATION($,'{emp.empresa.razao_social}',$,$,$);",
        "#3=IFCPERSONANDORGANIZATION(#1,#2,$);",
        "#4=IFCAPPLICATION(#2,'2026.1','Prumo BIM CDE','PRUMO_BIM');",
        f"#5=IFCOWNERHISTORY(#3,#4,$,.ADDED.,$,$,$,{int(datetime.now().timestamp())});",
        f"#10=IFCPROJECT('0PrumoProj{emp.id:05d}',#5,'{emp.nome}','Modelo federado de licenciamento habitacional',$,$,$,$,$);",
        f"#11=IFCSITE('0PrumoSite{emp.id:05d}',#5,'Terreno {emp.municipio}/{emp.uf}',$,$,$,$,$,.ELEMENT.,$,$,$,$,$);",
        f"#12=IFCBUILDING('0PrumoBldg{emp.id:05d}',#5,'Edificio Principal - {emp.nome}',$,$,$,$,$,.ELEMENT.,$,$,$);",
    ]

    seq = 100
    for idx, andar in enumerate(andares_set, start=1):
        linhas.append(
            f"#{seq}=IFCBUILDINGSTOREY('0Storey{emp.id:03d}{idx:02d}',#5,'Pavimento {andar:02d}',$,$,$,$,$,.ELEMENT.,{(andar - 1) * 3.0:.2f});"
        )
        seq += 1

    if unidades:
        for u in unidades:
            area_u = float(u.tipologia.area_privativa_m2) if u.tipologia and u.tipologia.area_privativa_m2 else area_media
            bloco_txt = f"Bloco {u.bloco} - " if u.bloco else ""
            linhas.append(
                f"#{seq}=IFCSPACE('0SpaceUH{u.id:05d}',#5,'UH {bloco_txt}{u.identificacao}','Unidade Habitacional',$,$,$,$,.ELEMENT.,.INTERNAL.,$);"
            )
            seq += 1
            linhas.append(
                f"#{seq}=IFCQUANTITYAREA('NetFloorArea','Area privativa da unidade',$,{area_u:.2f},$);"
            )
            seq += 1
    else:
        for i in range(1, total_unidades + 1):
            linhas.append(
                f"#{seq}=IFCSPACE('0SpaceUH{emp.id:02d}{i:03d}',#5,'UH {i:03d}','Unidade Habitacional',$,$,$,$,.ELEMENT.,.INTERNAL.,$);"
            )
            seq += 1
            linhas.append(
                f"#{seq}=IFCQUANTITYAREA('NetFloorArea','Area privativa da unidade',$,{area_media:.2f},$);"
            )
            seq += 1

    # Elementos construtivos representativos por pavimento
    for p_idx in range(1, len(andares_set) + 1):
        linhas.append(f"#{seq}=IFCSLAB('0Slab{p_idx:03d}',#5,'Laje Nivel {p_idx}',$,$,$,$,$,.FLOOR.);")
        seq += 1
        for w in range(1, 5):
            linhas.append(f"#{seq}=IFCWALLSTANDARDCASE('0Wall{p_idx:02d}{w:02d}',#5,'Alvenaria Estrutural {p_idx}.{w}',$,$,$,$,$);")
            seq += 1
        for d in range(1, 3):
            linhas.append(f"#{seq}=IFCDOOR('0Door{p_idx:02d}{d:02d}',#5,'Porta Corta-Fogo {p_idx}.{d}',$,$,$,$,$,2.10,0.90,$,$,$);")
            seq += 1
            linhas.append(f"#{seq}=IFCWINDOW('0Win{p_idx:02d}{d:02d}',#5,'Esquadria Aluminio {p_idx}.{d}',$,$,$,$,$,1.20,1.50,$,$,$);")
            seq += 1

    linhas.append("ENDSEC;")
    linhas.append("END-ISO-10303-21;")
    return ("\n".join(linhas) + "\n").encode("utf-8")
