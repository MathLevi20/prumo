"""
Dados de demonstração — TODOS FICTÍCIOS (premissa 4.3: documentos reais nunca entram no repositório).

Uso: python manage.py dados_demo [--recriar]
"""
import math
import random
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace

from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from contas.models import Usuario
from incorporacao.models import Terreno, Tipologia, Unidade
from incorporacao.views import calcular_area_poligono_m2
from nucleo import auditoria, fluxos, jornada
from nucleo.models import (
    AcessoEmpreendimento,
    Documento,
    Empreendimento,
    Empresa,
    EtapaEmpreendimento,
    ModeloJornada,
    Modalidade,
    Orgao,
    Participacao,
    Pendencia,
    Pessoa,
    Protocolo,
    Reuniao,
    SituacaoDocumento,
    TipoDocumento,
    VinculoDocumento,
    VinculoSocietario,
)

SENHA_DEMO = "Prumo#Demo2026"
SD = SituacaoDocumento.Situacao
ES = EtapaEmpreendimento.Situacao


def pdf_ficticio(titulo: str) -> bytes:
    """PDF mínimo de uma página com o título — apenas para demonstração."""
    texto = titulo.encode("latin-1", "replace").decode("latin-1").replace("(", "[").replace(")", "]")
    conteudo = f"BT /F1 16 Tf 60 760 Td ({texto}) Tj 0 -28 Td /F1 11 Tf (Documento ficticio de demonstracao - Prumo) Tj ET"
    objetos = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(conteudo.encode('latin-1'))} >>\nstream\n{conteudo}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    saida = b"%PDF-1.4\n"
    posicoes = []
    for i, obj in enumerate(objetos, start=1):
        posicoes.append(len(saida))
        saida += f"{i} 0 obj\n{obj}\nendobj\n".encode("latin-1")
    xref = len(saida)
    saida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    for p in posicoes:
        saida += f"{p:010d} 00000 n \n".encode()
    saida += f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return saida


def gerar_cnpj(base8: str) -> str:
    numeros = [int(d) for d in base8 + "0001"]
    for pesos in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
        resto = sum(n * p for n, p in zip(numeros, pesos)) % 11
        numeros.append(0 if resto < 2 else 11 - resto)
    return "".join(map(str, numeros))


def gerar_cpf(base9: str) -> str:
    numeros = [int(d) for d in base9]
    for tamanho in (9, 10):
        soma = sum(numeros[i] * (tamanho + 1 - i) for i in range(tamanho))
        numeros.append((soma * 10 % 11) % 10)
    return "".join(map(str, numeros))


COORDENADAS = {
    "Residencial Parque das Carnaúbas": (-5.115020, -42.795310, True),
    "Edifício Mirante do Poty": (-5.072640, -42.784330, False),
    "Condomínio Jardins do Uruguai": (-5.043120, -42.765480, False),
}

TERRENOS_REFERENCIA = {
    "Residencial Parque das Carnaúbas": {
        "endereco": "Av. Prof. Valter Alencar, 2.100 — Monte Castelo",
        "matricula": "114.205",
        "cartorio": "1º Ofício de Registro de Imóveis de Teresina",
        "area_m2": Decimal("6400.00"),
        "forma_aquisicao": "permuta",
    },
    "Edifício Mirante do Poty": {
        "endereco": "Rua Ângelo Martins, 455 — Fátima",
        "matricula": "98.112",
        "cartorio": "1º Ofício de Registro de Imóveis de Teresina",
        "area_m2": Decimal("2400.00"),
        "forma_aquisicao": "proprio",
    },
    "Condomínio Jardins do Uruguai": {
        "endereco": "Rua Desembargador Flávio Furtado, 1.380",
        "matricula": "77.410",
        "cartorio": "2º Ofício de Registro de Imóveis de Teresina",
        "area_m2": Decimal("1840.00"),
        "forma_aquisicao": "proprio",
    },
}


def gerar_poligono_referencia(lat: float, lng: float, area_m2: float) -> list[list[float]]:
    """Gera retângulo georreferenciado de proporção 1:1.5 centrado em (lat, lng) com área aproximada a area_m2."""
    lado_x = math.sqrt(area_m2 * 1.5)
    lado_y = area_m2 / lado_x
    r = 6378137.0
    dlat = math.degrees((lado_y / 2.0) / r)
    dlng = math.degrees((lado_x / 2.0) / (r * math.cos(math.radians(lat))))
    return [
        [round(lat - dlat, 6), round(lng - dlng, 6)],
        [round(lat - dlat, 6), round(lng + dlng, 6)],
        [round(lat + dlat, 6), round(lng + dlng, 6)],
        [round(lat + dlat, 6), round(lng - dlng, 6)],
    ]


def complementar_edital(admin):
    """Idempotente: coordenadas, polígonos de referência, BIM e usuários de órgão com acesso."""
    for nome, (lat, lng, bim) in COORDENADAS.items():
        Empreendimento.objects.filter(nome=nome).update(latitude=lat, longitude=lng, usa_bim=bim)
        emp = Empreendimento.objects.filter(nome=nome).first()
        cfg = TERRENOS_REFERENCIA.get(nome)
        if emp and cfg:
            poli = gerar_poligono_referencia(lat, lng, float(cfg["area_m2"]))
            area_calc = calcular_area_poligono_m2(poli)
            terreno = emp.terrenos.first()
            if not terreno:
                Terreno.objects.create(
                    empreendimento=emp,
                    poligono=poli,
                    area_calculada_m2=Decimal(str(area_calc)) if area_calc else None,
                    **cfg,
                )
            elif not terreno.poligono:
                terreno.poligono = poli
                terreno.area_calculada_m2 = Decimal(str(area_calc)) if area_calc else None
                terreno.save(update_fields=["poligono", "area_calculada_m2"])
    carnaubas = Empreendimento.objects.filter(nome__startswith="Residencial Parque").first()
    for email, nome, filtro in (
        ("analista.pmt@prumo.local", "Fernanda Lustosa (Prefeitura)", {"tipo": "prefeitura"}),
        ("gerente.caixa@prumo.local", "Ricardo Nunes (CAIXA)", {"tipo": "caixa", "nome__icontains": "relacionamento"}),
    ):
        orgao = Orgao.objects.filter(**filtro).first()
        u, _ = Usuario.objects.get_or_create(email=email, defaults={"nome": nome, "papel": "orgao", "orgao": orgao})
        u.set_password(SENHA_DEMO)
        u.deve_trocar_senha = False
        u.papel, u.orgao = "orgao", orgao
        u.save()
        if carnaubas:
            AcessoEmpreendimento.objects.get_or_create(usuario=u, empreendimento=carnaubas, revogado_em=None,
                                                       defaults={"concedido_por": admin})


class Command(BaseCommand):
    help = "Cria usuários, empresas e três empreendimentos fictícios para demonstração."

    def add_arguments(self, parser):
        parser.add_argument("--recriar", action="store_true", help="Recria mesmo se já houver empreendimentos.")

    def handle(self, *args, recriar=False, **opcoes):
        call_command("carregar_base", verbosity=0)
        if Empreendimento.objects.exists() and not recriar:
            raise CommandError("Já existem empreendimentos. Use --recriar apenas em banco de desenvolvimento vazio.")
        random.seed(42)
        with transaction.atomic():
            self.criar()
        self.stdout.write(self.style.SUCCESS("Dados de demonstração criados."))
        self.stdout.write(f"Senha de todas as contas demo: {SENHA_DEMO}")
        for u in Usuario.objects.all():
            self.stdout.write(f"  · {u.email:32} {u.get_papel_display()}")

    # ------------------------------------------------------------------
    def criar(self):
        hoje = timezone.localdate()
        d = lambda dias: hoje + timedelta(days=dias)  # noqa: E731

        def usuario(email, nome, papel, telefone=""):
            u, _ = Usuario.objects.get_or_create(email=email, defaults={"nome": nome, "papel": papel, "telefone": telefone})
            u.set_password(SENHA_DEMO)
            u.deve_trocar_senha = False
            u.save()
            return u

        admin = usuario("admin@prumo.local", "Helena Albuquerque", "admin", "86999990001")
        marina = usuario("marina@prumo.local", "Marina Coutinho", "equipe", "86999990002")
        rafael = usuario("rafael@prumo.local", "Rafael Brandão", "equipe", "86999990003")
        prof = usuario("paulo.sena@prumo.local", "Paulo Sena", "profissional", "86999990004")
        cliente = usuario("lucia@prumo.local", "Lúcia Andrade", "cliente", "86999990005")

        self.req = SimpleNamespace(user=marina, META={"REMOTE_ADDR": "127.0.0.1"})
        orgaos = {o.tipo + (":eng" if "engenharia" in o.nome else ""): o for o in Orgao.objects.all()}
        agua = Orgao.objects.get(nome__icontains="água")
        modelo = ModeloJornada.objects.get(situacao="ativo")
        tipos = {t.nome: t for t in TipoDocumento.objects.all()}

        # Empresas e pessoas ------------------------------------------------
        horizonte = Empresa.objects.create(razao_social="Horizonte Incorporações e Construções Ltda", nome_fantasia="Horizonte",
                                           cnpj=gerar_cnpj("11222333"), tipo="incorp_constr", municipio="Teresina", uf="PI",
                                           email="contato@horizonte.exemplo", telefone="8632210000")
        spe = Empresa.objects.create(razao_social="Parque das Carnaúbas Empreendimento SPE Ltda", nome_fantasia="SPE Carnaúbas",
                                     cnpj=gerar_cnpj("44555666"), tipo="spe", municipio="Teresina", uf="PI")
        poty = Empresa.objects.create(razao_social="Poty Engenharia e Construções Ltda", nome_fantasia="Poty Engenharia",
                                      cnpj=gerar_cnpj("77888999"), tipo="construtora", municipio="Teresina", uf="PI",
                                      email="obras@poty.exemplo", telefone="8632320000")

        def pessoa(nome, atuacao, base9, registro="", telefone=""):
            return Pessoa.objects.create(nome=nome, atuacao=atuacao, cpf=gerar_cpf(base9), registro_profissional=registro,
                                         telefone=telefone, municipio="Teresina", email=f"{nome.split()[0].lower()}@exemplo.com")

        socio1 = pessoa("Lúcia Andrade", "socio", "123456789", telefone="86988880001")
        socio2 = pessoa("Gilberto Meireles", "socio", "234567891", telefone="86988880002")
        socio3 = pessoa("Otávio Rangel", "socio", "345678912", telefone="86988880003")
        arquiteta = pessoa("Beatriz Falcão", "arquiteto", "456789123", "CAU A123456-7", "86988880004")
        engenheiro = pessoa("Paulo Sena", "engenheiro", "567891234", "CREA-PI 1912345", "86999990004")
        contador = pessoa("Severino Lacerda", "contador", "678912345", "CRC-PI 004567", "86988880006")
        advogada = pessoa("Camila Teixeira", "advogado", "789123456", "OAB-PI 9876", "86988880007")
        despachante = pessoa("Joaquim Moura", "despachante", "891234567", "", "86988880008")

        VinculoSocietario.objects.create(empresa=horizonte, socio_pessoa=socio1, qualificacao="Sócia administradora", percentual=60)
        VinculoSocietario.objects.create(empresa=horizonte, socio_pessoa=socio2, qualificacao="Sócio", percentual=40)
        VinculoSocietario.objects.create(empresa=spe, socio_empresa=horizonte, qualificacao="Sócia", percentual=99)
        VinculoSocietario.objects.create(empresa=spe, socio_pessoa=socio1, qualificacao="Administradora", percentual=1)
        VinculoSocietario.objects.create(empresa=poty, socio_pessoa=socio3, qualificacao="Sócio administrador", percentual=100)

        # Documentos da empresa (cadastro único, reaproveitados) -------------
        self.docs_empresa = {}
        for empresa in (horizonte, poty, spe):
            for nome in ("Contrato social e alterações (últimos 5 anos)", "Cartão CNPJ", "ECF (dois últimos exercícios)",
                         "Balanço patrimonial e DRE (regime de competência)"):
                doc = self.documento(tipos[nome], "empresa", f"{nome} — {empresa}", marina, empresa=empresa)
                self.docs_empresa[(empresa.id, nome)] = doc

        modal = {m.nome: m for m in Modalidade.objects.all()}

        # ===================================================================
        # 1. Residencial Parque das Carnaúbas — em licenciamento, com exigência
        # ===================================================================
        e1 = self.empreendimento(
            "Residencial Parque das Carnaúbas", spe, modal["Apoio à Produção — FGTS"], modelo, marina,
            endereco="Av. Prof. Valter Alencar, 2.100 — Monte Castelo", possui_spe=True, patrimonio_afetacao=True,
            financiamento_caixa=True, terreno_proprio=False, vgv_estimado=38_400_000, unidades_previstas=192,
            descricao="Condomínio vertical com 6 torres de 8 pavimentos (estimativas internas).",
        )
        for papel, alvo in (("incorporadora", horizonte), ("construtora", horizonte)):
            Participacao.objects.create(empreendimento=e1, papel=papel, empresa=alvo)
        for papel, alvo in (("socio", socio1), ("arquiteto", arquiteta), ("resp_tecnico", engenheiro), ("contador", contador),
                            ("advogado", advogada), ("despachante", despachante)):
            Participacao.objects.create(empreendimento=e1, papel=papel, pessoa=alvo)
        self.concluir(e1, ["t01", "t02", "t03", "s01", "s02", "s03", "s04", "h01", "h02", "h03", "h04", "g01", "p01", "p02", "p03", "p04"],
                      marina, spe, tipos, inicio=-120)
        self.situacao(e1, {"p05": ES.EM_ANDAMENTO, "l03": ES.EM_ANDAMENTO, "l04": ES.EM_ANDAMENTO, "c01": ES.EM_ANDAMENTO,
                           "r03": ES.EM_ANDAMENTO})
        self.prazo(e1, {"l01": (d(12), marina), "l04": (d(-3), rafael), "c01": (d(9), marina), "p05": (d(20), None)})

        l01 = e1.etapas.get(codigo="l01")
        proto_pref = Protocolo.objects.create(
            empreendimento=e1, etapa=l01, orgao=orgaos["prefeitura"], numero="2026/018.442",
            assunto="Aprovação do projeto arquitetônico e de implantação", data_protocolo=d(-26), previsao_resposta=d(-4),
            criado_por=marina,
        )
        proto_pref.documentos.set([v.documento.versoes.first() for v in e1.vinculos_documento.filter(etapa__codigo="p01")])
        l01.situacao = ES.EM_ANDAMENTO
        l01.save()
        exig = fluxos.registrar_exigencia(proto_pref, marina, {
            "descricao": "Ajustar recuo frontal das torres 5 e 6 ao Plano Diretor e reapresentar o quadro de áreas revisado.",
            "recebida_em": d(-6), "prazo_resposta": d(4), "responsavel_pessoa": arquiteta,
            "proxima_providencia": "Arquiteta revisar implantação e enviar pranchas 03 e 04 corrigidas",
        })
        auditoria.registrar(self.req, "exigencia", proto_pref, "Exigência recebida da Prefeitura (protocolo 2026/018.442); pendência impeditiva criada", empreendimento=e1)

        Protocolo.objects.create(
            empreendimento=e1, etapa=e1.etapas.get(codigo="c01"), orgao=orgaos["caixa"], numero="PRE-0045/2026",
            assunto="Cadastro da proposta de pré-contratação", data_protocolo=d(-8), previsao_resposta=d(7), criado_por=marina,
        )
        reuniao = Reuniao.objects.create(
            empreendimento=e1, data=timezone.now() - timedelta(days=9), titulo="Reunião quinzenal de acompanhamento",
            participantes="Lúcia Andrade (SPE), Beatriz Falcão (arquiteta), Marina Coutinho (Repasse CCA)",
            ata="1. Projeto protocolado na prefeitura; aguardando análise.\n2. Kit Empresa aprovado; resultado GERIC favorável.\n"
                "3. Concessionária de água ainda não emitiu a carta de viabilidade.\n4. Definir laboratório para sondagem.",
            criado_por=marina,
        )
        self.pendencia(e1, "Carta de viabilidade de água e esgoto", "consultoria", "Pedido nº AGT-77812 de 02/10",
                       "Cobrar resposta da concessionária pelo canal empresarial", d(-3), "alta", True, marina,
                       etapa="l04", orgao=agua, situacao="aguardando")
        self.pendencia(e1, "Contratar sondagem SPT para laudo geotécnico", "reuniao", "Ata da reunião quinzenal",
                       "Solicitar 3 orçamentos de laboratórios", d(6), "media", False, marina, etapa="p05", pessoa=engenheiro,
                       reuniao=reuniao)
        self.pendencia(e1, "Atualizar certidões negativas dos sócios", "caixa", "Checklist GERIC — e-mail SEH/PI",
                       "Emitir certidões federais e trabalhistas atualizadas", d(11), "media", False, marina, pessoa=contador)
        self.pendencia(e1, "Minuta do termo de afetação", "consultoria", "Lei 4.591/64, arts. 31-A e 31-B",
                       "Advogada enviar minuta para revisão", d(15), "baixa", False, marina, etapa="r03", pessoa=advogada)

        # ===================================================================
        # 2. Edifício Mirante do Poty — início da jornada, habilitação
        # ===================================================================
        e2 = self.empreendimento(
            "Edifício Mirante do Poty", poty, modal["Apoio à Produção — SBPE"], modelo, rafael,
            endereco="Rua Ângelo Martins, 455 — Fátima", terreno_proprio=True, financiamento_caixa=True,
            vgv_estimado=21_600_000, unidades_previstas=48, descricao="Edifício residencial de alto padrão, 12 pavimentos.",
        )
        Participacao.objects.create(empreendimento=e2, papel="construtora", empresa=poty)
        Participacao.objects.create(empreendimento=e2, papel="socio", pessoa=socio3)
        Participacao.objects.create(empreendimento=e2, papel="contador", pessoa=contador)
        Participacao.objects.create(empreendimento=e2, papel="resp_tecnico", pessoa=engenheiro)
        self.concluir(e2, ["t01", "t02"], rafael, poty, tipos, inicio=-40)
        self.situacao(e2, {"t03": ES.EM_ANDAMENTO, "h01": ES.EM_ANDAMENTO, "p01": ES.EM_ANDAMENTO, "g01": ES.EM_ANDAMENTO,
                           "s01": ES.EM_ANDAMENTO})
        self.prazo(e2, {"h01": (d(5), rafael), "t03": (d(2), rafael), "p01": (d(25), None)})
        h01 = e2.etapas.get(codigo="h01")
        contrato = self.docs_empresa[(poty.id, "Contrato social e alterações (últimos 5 anos)")]
        cartao = self.docs_empresa[(poty.id, "Cartão CNPJ")]
        ecf = self.docs_empresa[(poty.id, "ECF (dois últimos exercícios)")]
        for doc in (contrato, cartao, ecf):
            VinculoDocumento.objects.create(documento=doc, empreendimento=e2, etapa=h01)
        fluxos.registrar_situacao_documento(contrato.versoes.first(), rafael, {"situacao": SD.CONFERIDO})
        fluxos.registrar_situacao_documento(cartao.versoes.first(), rafael, {"situacao": SD.DEVOLVIDO,
                                            "motivo": "Cartão emitido há mais de 90 dias; emitir novamente."})
        g01 = e2.etapas.get(codigo="g01")
        cert = self.documento(tipos["Certidões negativas do imóvel, alienantes e incorporador"], "empreendimento",
                              "Certidões negativas — Mirante do Poty", rafael, empreendimento=e2, etapa=g01, validade=d(9))
        fluxos.registrar_situacao_documento(cert.versoes.first(), rafael, {"situacao": SD.CONFERIDO})
        inteiro = self.documento(tipos["Certidão de inteiro teor da matrícula"], "empreendimento",
                                 "Inteiro teor — matrícula 98.112", rafael, empreendimento=e2, etapa=g01, validade=d(-2))
        fluxos.registrar_situacao_documento(inteiro.versoes.first(), rafael, {"situacao": SD.CONFERIDO})
        self.pendencia(e2, "Reemitir cartão CNPJ", "consultoria", "Conferência do checklist GERIC", "Construtora emitir cartão atualizado",
                       d(2), "media", False, rafael, etapa="h01", pessoa=socio3)
        self.pendencia(e2, "Enviar ECF 2025 com recibo de entrega", "caixa", "Checklist GERIC — e-mail SEH/PI",
                       "Contador enviar ECF e recibo", d(-4), "alta", True, rafael, etapa="h01", pessoa=contador)
        self.pendencia(e2, "Definir calculista para os quadros NBR 12.721", "reuniao", "Alinhamento interno de 28/10",
                       "Indicar profissional e pedir proposta", d(10), "media", False, rafael)
        self.pendencia(e2, "Renovar certidão de inteiro teor (vencida)", "consultoria", "Validade registrada na versão 1",
                       "Solicitar nova certidão ao Cartório", d(1), "alta", False, rafael, etapa="g01", usuario=rafael)

        # ===================================================================
        # 3. Condomínio Jardins do Uruguai — sem financiamento, em obra e vendas
        # ===================================================================
        e3 = self.empreendimento(
            "Condomínio Jardins do Uruguai", horizonte, modal["Incorporação sem financiamento à produção"], modelo, marina,
            endereco="Rua Desembargador Flávio Furtado, 1.380 — Uruguai", terreno_proprio=True, patrimonio_afetacao=True,
            financiamento_caixa=False, vgv_estimado=12_800_000, unidades_previstas=16,
            descricao="Residencial de 4 pavimentos, 16 apartamentos (estimativas internas).",
        )
        Participacao.objects.create(empreendimento=e3, papel="construtora", empresa=horizonte)
        Participacao.objects.create(empreendimento=e3, papel="socio", pessoa=socio1)
        Participacao.objects.create(empreendimento=e3, papel="arquiteto", pessoa=arquiteta)
        Participacao.objects.create(empreendimento=e3, papel="advogado", pessoa=advogada)
        self.concluir(e3, ["t01", "t02", "t03", "s01", "s04", "h01", "g01", "p01", "p02", "p03", "p04", "p05", "l01", "l02", "l03",
                           "l04", "l05", "r01", "r02", "r03", "r04", "o01"], marina, horizonte, tipos, inicio=-400)
        self.situacao(e3, {"o03": ES.EM_ANDAMENTO, "v01": ES.EM_ANDAMENTO, "f04": ES.NAO_INICIADA})
        self.prazo(e3, {"o03": (d(18), marina)})
        r02 = e3.etapas.get(codigo="r02")
        proto_ri = Protocolo.objects.create(
            empreendimento=e3, etapa=r02, orgao=orgaos["cartorio"], numero="PRENOT 412.889", assunto="Registro da incorporação",
            data_protocolo=d(-150), previsao_resposta=d(-136), situacao=Protocolo.Situacao.DEFERIDO, criado_por=marina,
        )
        fluxos.registrar_decisao(marina, {
            "empreendimento": e3, "protocolo": proto_ri, "etapa": r02, "orgao": orgaos["cartorio"], "tipo": "registro",
            "data": d(-138), "descricao": "Incorporação registrada na matrícula 77.410, R-5.",
        }, ContentFile(pdf_ficticio("Certidao de registro da incorporacao"), name="certidao-registro-R5.pdf"))
        terreno = Terreno.objects.create(empreendimento=e3, endereco="Rua Desembargador Flávio Furtado, 1.380", matricula="77.410",
                                         cartorio="2º Ofício de Registro de Imóveis de Teresina", area_m2=1840, forma_aquisicao="proprio")
        t2q = Tipologia.objects.create(empreendimento=e3, nome="2 quartos · 58 m²", area_privativa_m2=58, quartos=2, valor_estimado=690_000)
        t3q = Tipologia.objects.create(empreendimento=e3, nome="3 quartos · 82 m²", area_privativa_m2=82, quartos=3, valor_estimado=920_000)
        for andar in range(1, 5):
            for n in range(1, 5):
                Unidade.objects.create(empreendimento=e3, tipologia=t2q if n <= 2 else t3q, bloco="A", andar=andar,
                                       identificacao=f"{andar}{n:02d}",
                                       situacao=random.choice(["vendida", "vendida", "reservada", "disponivel"]))
        self.pendencia(e3, "Constituir comissão de representantes", "consultoria", "Lei 4.591/64, art. 50",
                       "Convocar adquirentes para assembleia", d(18), "media", False, marina, etapa="o03", usuario=marina)
        self.pendencia(e3, "Atualizar tabela de vendas no plano comercial", "cliente", "Pedido da incorporadora em 25/10",
                       "Revisar preços das unidades de 3 quartos", d(-1), "baixa", False, marina, etapa="v01", pessoa=socio1)
        del terreno

        # Georreferenciamento, BIM e perfis de órgão (Edital LC 243/2026) --------
        complementar_edital(admin)

        # Acessos restritos --------------------------------------------------
        AcessoEmpreendimento.objects.create(usuario=prof, empreendimento=e1, pode_registrar=True, concedido_por=admin)
        AcessoEmpreendimento.objects.create(usuario=prof, empreendimento=e2, pode_registrar=True, concedido_por=admin)
        AcessoEmpreendimento.objects.create(usuario=cliente, empreendimento=e1, pode_registrar=False, concedido_por=admin)
        AcessoEmpreendimento.objects.create(usuario=cliente, empreendimento=e3, pode_registrar=False, concedido_por=admin)
        del exig

    # ------------------------------------------------------------------
    def empreendimento(self, nome, empresa, modalidade, modelo, responsavel, **campos):
        e = Empreendimento.objects.create(nome=nome, empresa=empresa, modalidade=modalidade, modelo_jornada=modelo,
                                          responsavel_interno=responsavel, criado_por=responsavel, **campos)
        Participacao.objects.create(empreendimento=e, papel="spe" if empresa.tipo == "spe" else "proponente", empresa=empresa)
        total = jornada.aplicar_modelo(e)
        auditoria.registrar(self.req, "criacao", e, f"Empreendimento criado com {total} etapas ({modelo})", empreendimento=e)
        return e

    def documento(self, tipo, titular, titulo, usuario, empresa=None, pessoa=None, empreendimento=None, etapa=None, validade=None):
        doc = Documento.objects.create(tipo=tipo, titulo=titulo, titular=titular, empresa=empresa, pessoa=pessoa,
                                       empreendimento=empreendimento if titular == "empreendimento" else None, criado_por=usuario)
        nome_arquivo = "".join(ch if ch.isalnum() else "-" for ch in tipo.nome.lower())[:60].strip("-") + ".pdf"
        fluxos.enviar_versao(doc, ContentFile(pdf_ficticio(titulo[:70]), name=nome_arquivo), usuario, validade)
        if empreendimento is not None:
            VinculoDocumento.objects.create(documento=doc, empreendimento=empreendimento, etapa=etapa)
        return doc

    def concluir(self, emp, codigos, usuario, empresa, tipos, inicio):
        """Conclui etapas criando e conferindo os documentos esperados (respeitando a ordem de dependência)."""
        for i, codigo in enumerate(codigos):
            etapa = emp.etapas.get(codigo=codigo)
            for req in etapa.requisitos.select_related("tipo_documento"):
                tipo = req.tipo_documento
                if tipo.titular == "empresa":
                    doc = self.docs_empresa.get((empresa.id, tipo.nome))
                    if doc is None:
                        doc = self.documento(tipo, "empresa", f"{tipo.nome} — {empresa}", usuario, empresa=empresa)
                        self.docs_empresa[(empresa.id, tipo.nome)] = doc
                    VinculoDocumento.objects.get_or_create(documento=doc, empreendimento=emp, defaults={"etapa": etapa})
                else:
                    doc = self.documento(tipo, "empreendimento", tipo.nome, usuario, empreendimento=emp, etapa=etapa)
                versao = doc.versoes.first()
                atual = jornada.situacao_atual(versao)
                if atual not in (SD.CONFERIDO, SD.APROVADO):
                    if tipo.fase in ("licenciamento", "registro") and tipo.titular == "empreendimento":
                        orgao = Orgao.objects.filter(tipo="cartorio" if tipo.fase == "registro" else "prefeitura").first()
                        fluxos.registrar_situacao_documento(versao, usuario, {
                            "situacao": SD.APROVADO, "orgao": orgao, "data_ato": timezone.localdate() + timedelta(days=inicio + i * 6),
                            "evidencia": "Ato publicado e registrado no protocolo correspondente.",
                        })
                    else:
                        fluxos.registrar_situacao_documento(versao, usuario, {"situacao": SD.CONFERIDO})
            jornada.alterar_situacao(etapa, ES.EM_ANDAMENTO, usuario)
            jornada.alterar_situacao(etapa, ES.CONCLUIDA, usuario,
                                     evidencia="Documentos conferidos e ato registrado pela equipe (dados de demonstração).")
            EtapaEmpreendimento.objects.filter(pk=etapa.pk).update(
                concluida_em=timezone.now() + timedelta(days=inicio + i * 6)
            )
            auditoria.registrar(self.req, "situacao", etapa, f"Etapa {etapa.codigo} · concluída", empreendimento=emp)

    def situacao(self, emp, mapa):
        for codigo, sit in mapa.items():
            EtapaEmpreendimento.objects.filter(empreendimento=emp, codigo=codigo).exclude(situacao=ES.NAO_SE_APLICA).update(situacao=sit)

    def prazo(self, emp, mapa):
        for codigo, (data, resp) in mapa.items():
            EtapaEmpreendimento.objects.filter(empreendimento=emp, codigo=codigo).update(prazo=data, responsavel=resp)

    def pendencia(self, emp, titulo, origem, fundamento, proxima, prazo, prioridade, impeditiva, criador, *, etapa=None,
                  pessoa=None, orgao=None, usuario=None, reuniao=None, situacao="aberta"):
        p = Pendencia.objects.create(
            empreendimento=emp, titulo=titulo, origem=origem, fundamento=fundamento, proxima_providencia=proxima, prazo=prazo,
            prioridade=prioridade, impeditiva=impeditiva, criado_por=criador, situacao=situacao, reuniao=reuniao,
            etapa=emp.etapas.get(codigo=etapa) if etapa else None, responsavel_pessoa=pessoa, responsavel_orgao=orgao,
            responsavel_usuario=usuario,
        )
        auditoria.registrar(self.req, "criacao", p, f"Pendência criada: {titulo}" + (" (impeditiva)" if impeditiva else ""), empreendimento=emp)
        return p
