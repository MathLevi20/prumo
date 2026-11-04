"""
Critérios de aceitação (Anexo C) e regras de negócio essenciais.

Executar: python manage.py test
"""
import shutil
import tempfile
from datetime import date, timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connection, transaction
from django.db.utils import IntegrityError, InternalError
from django.test import override_settings
from rest_framework.test import APITestCase

from contas.models import Usuario
from nucleo.imutavel import RegistroImutavelError
from nucleo.models import (
    AcessoEmpreendimento,
    Empreendimento,
    Empresa,
    EtapaEmpreendimento,
    Evento,
    ModeloJornada,
    Modalidade,
    Orgao,
    Pendencia,
    SituacaoDocumento,
    TipoDocumento,
    VersaoDocumento,
)

MIDIA = tempfile.mkdtemp(prefix="prumo-testes-")


def pdf(nome="arquivo.pdf", conteudo=b"%PDF-1.4 teste"):
    return SimpleUploadedFile(nome, conteudo, content_type="application/pdf")


@override_settings(MEDIA_ROOT=MIDIA)
class BaseTeste(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MIDIA, ignore_errors=True)

    @classmethod
    def setUpTestData(cls):
        call_command("carregar_base", verbosity=0)
        cls.admin = Usuario.objects.create_user("admin@t.local", "SenhaMuitoForte#1", nome="Admin", papel="admin", deve_trocar_senha=False)
        cls.equipe = Usuario.objects.create_user("equipe@t.local", "SenhaMuitoForte#1", nome="Equipe", papel="equipe", deve_trocar_senha=False)
        cls.cliente = Usuario.objects.create_user("cliente@t.local", "SenhaMuitoForte#1", nome="Cliente", papel="cliente", deve_trocar_senha=False)
        cls.prof = Usuario.objects.create_user("prof@t.local", "SenhaMuitoForte#1", nome="Prof", papel="profissional", deve_trocar_senha=False)
        cls.empresa_a = Empresa.objects.create(razao_social="Empresa A", tipo="incorporadora")
        cls.empresa_b = Empresa.objects.create(razao_social="Empresa B", tipo="construtora")
        cls.modalidade = Modalidade.objects.get(nome="Apoio à Produção — FGTS")
        cls.modelo = ModeloJornada.objects.get(situacao="ativo")
        cls.prefeitura = Orgao.objects.get(tipo="prefeitura")

    def criar_empreendimento(self, nome="Emp A", empresa=None, **carac):
        self.client.force_authenticate(self.equipe)
        dados = {"nome": nome, "empresa": (empresa or self.empresa_a).id, "modalidade": self.modalidade.id,
                 "modelo_jornada": self.modelo.id, **carac}
        r = self.client.post("/api/empreendimentos", dados, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return Empreendimento.objects.get(pk=r.data["id"])

    def etapa(self, emp, codigo):
        return emp.etapas.get(codigo=codigo)


class JornadaTeste(BaseTeste):
    def test_modelo_aplicado_com_47_etapas_e_nao_se_aplica(self):
        emp = self.criar_empreendimento(terreno_proprio=True, possui_spe=False, financiamento_caixa=False)
        self.assertEqual(emp.etapas.count(), 47)
        nsa = set(emp.etapas.filter(situacao="nao_se_aplica").values_list("codigo", flat=True))
        self.assertIn("s02", nsa)  # sem SPE
        self.assertIn("s03", nsa)  # terreno próprio
        self.assertIn("c01", nsa)  # sem financiamento
        self.assertNotIn("t01", nsa)
        self.assertTrue(all(e.justificativa for e in emp.etapas.filter(situacao="nao_se_aplica")))

    def test_conclusao_exige_dependencias_documentos_e_evidencia(self):
        emp = self.criar_empreendimento()
        t02 = self.etapa(emp, "t02")
        r = self.client.post(f"/api/etapas/{t02.id}/situacao", {"situacao": "concluida", "evidencia": "ok"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("Depende de", str(r.data))

        t01 = self.etapa(emp, "t01")
        r = self.client.post(f"/api/etapas/{t01.id}/situacao", {"situacao": "concluida"}, format="json")
        self.assertEqual(r.status_code, 400)  # sem evidência
        r = self.client.post(f"/api/etapas/{t01.id}/situacao", {"situacao": "concluida", "evidencia": "Terreno definido em reunião"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)

        r = self.client.post(f"/api/etapas/{t02.id}/situacao", {"situacao": "concluida", "evidencia": "ok"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("Estudo de viabilidade", str(r.data))  # documento esperado

        tipo = TipoDocumento.objects.get(nome__startswith="Estudo de viabilidade")
        r = self.client.post("/api/documentos", {"tipo": tipo.id, "titular": "empreendimento", "empreendimento": emp.id,
                                                  "etapa": t02.id, "arquivo": pdf()}, format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        versao_id = r.data["versao_atual"]["id"]
        self.client.post(f"/api/versoes/{versao_id}/situacao", {"situacao": "conferido"}, format="json")
        r = self.client.post(f"/api/etapas/{t02.id}/situacao", {"situacao": "concluida", "evidencia": "Estudo conferido"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)

    def test_reabrir_exige_motivo_e_marca_dependentes(self):
        emp = self.criar_empreendimento()
        t01, s01 = self.etapa(emp, "t01"), self.etapa(emp, "s01")
        for e in (t01, s01):
            self.client.post(f"/api/etapas/{e.id}/situacao", {"situacao": "concluida", "evidencia": "ok"}, format="json")
        r = self.client.post(f"/api/etapas/{t01.id}/situacao", {"situacao": "em_andamento"}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post(f"/api/etapas/{t01.id}/situacao", {"situacao": "em_andamento", "motivo": "Terreno mudou"}, format="json")
        self.assertEqual(r.status_code, 200)
        s01.refresh_from_db()
        self.assertTrue(s01.revisar)

    def test_ciclo_de_dependencia_recusado(self):
        emp = self.criar_empreendimento()
        t01, t02 = self.etapa(emp, "t01"), self.etapa(emp, "t02")
        r = self.client.post(f"/api/etapas/{t01.id}/dependencias", {"depende_de": [t02.id]}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("Ciclo", str(r.data))


class DocumentosTeste(BaseTeste):
    def test_nova_versao_preserva_anterior_e_e_imutavel(self):
        emp = self.criar_empreendimento()
        tipo = TipoDocumento.objects.get(nome="Alvará de construção")
        r = self.client.post("/api/documentos", {"tipo": tipo.id, "titular": "empreendimento", "empreendimento": emp.id,
                                                  "arquivo": pdf("v1.pdf", b"versao 1")}, format="multipart")
        doc_id = r.data["id"]
        v1 = VersaoDocumento.objects.get(documento_id=doc_id, numero=1)
        hash_v1 = v1.sha256
        r = self.client.post(f"/api/documentos/{doc_id}/versoes", {"arquivo": pdf("v2.pdf", b"versao 2")}, format="multipart")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["total_versoes"], 2)
        v1.refresh_from_db()
        self.assertEqual(v1.sha256, hash_v1)
        self.assertEqual(v1.situacoes.order_by("-registrado_em", "-id").first().situacao, "superado")
        with v1.arquivo.open("rb") as f:
            self.assertEqual(f.read(), b"versao 1")

        with self.assertRaises(RegistroImutavelError):
            v1.save()
        with self.assertRaises((IntegrityError, InternalError)):
            with transaction.atomic(), connection.cursor() as cur:
                cur.execute("UPDATE nucleo_versaodocumento SET sha256 = 'x' WHERE id = %s", [v1.id])

    def test_aprovacao_so_pela_equipe_com_orgao_data_e_evidencia(self):
        emp = self.criar_empreendimento()
        AcessoEmpreendimento.objects.create(usuario=self.prof, empreendimento=emp, pode_registrar=True)
        tipo = TipoDocumento.objects.get(nome="Alvará de construção")
        r = self.client.post("/api/documentos", {"tipo": tipo.id, "titular": "empreendimento", "empreendimento": emp.id,
                                                  "arquivo": pdf()}, format="multipart")
        vid = r.data["versao_atual"]["id"]
        r = self.client.post(f"/api/versoes/{vid}/situacao", {"situacao": "aprovado"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.client.force_authenticate(self.prof)
        r = self.client.post(f"/api/versoes/{vid}/situacao", {"situacao": "aprovado", "orgao": self.prefeitura.id,
                                                               "data_ato": "2026-11-01", "evidencia": "Alvará 123"}, format="json")
        self.assertEqual(r.status_code, 403)
        self.client.force_authenticate(self.equipe)
        r = self.client.post(f"/api/versoes/{vid}/situacao", {"situacao": "aprovado", "orgao": self.prefeitura.id,
                                                               "data_ato": "2026-11-01", "evidencia": "Alvará 123"}, format="json")
        self.assertEqual(r.status_code, 201)

    def test_tipo_de_arquivo_bloqueado(self):
        emp = self.criar_empreendimento()
        tipo = TipoDocumento.objects.get(nome="Alvará de construção")
        r = self.client.post("/api/documentos", {"tipo": tipo.id, "titular": "empreendimento", "empreendimento": emp.id,
                                                  "arquivo": SimpleUploadedFile("x.exe", b"MZ")}, format="multipart")
        self.assertEqual(r.status_code, 400)


class PendenciasTeste(BaseTeste):
    def test_concluir_exige_evidencia_e_registra_historico(self):
        emp = self.criar_empreendimento()
        r = self.client.post("/api/pendencias", {"empreendimento": emp.id, "titulo": "Enviar ECF", "origem": "caixa",
                                                  "fundamento": "Checklist GERIC", "proxima_providencia": "Cobrar contador",
                                                  "impeditiva": True}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        pid = r.data["id"]
        r = self.client.post(f"/api/pendencias/{pid}/concluir", {"como_atendida": "Enviado"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.client.post(f"/api/pendencias/{pid}/evidencias", {"descricao": "E-mail do contador", "arquivo": pdf()}, format="multipart")
        r = self.client.post(f"/api/pendencias/{pid}/concluir", {"como_atendida": "ECF recebida e conferida"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["situacao"], "concluida")
        evento = Evento.objects.filter(acao="conclusao", entidade_id=str(pid)).first()
        self.assertIsNotNone(evento)
        self.assertEqual(evento.antes["situacao"], "aberta")
        self.assertEqual(evento.depois["situacao"], "concluida")

    def test_cancelar_so_equipe_com_motivo(self):
        emp = self.criar_empreendimento()
        AcessoEmpreendimento.objects.create(usuario=self.prof, empreendimento=emp, pode_registrar=True)
        p = Pendencia.objects.create(empreendimento=emp, titulo="X", origem="consultoria", fundamento="f", proxima_providencia="y")
        self.client.force_authenticate(self.prof)
        self.assertEqual(self.client.post(f"/api/pendencias/{p.id}/cancelar", {"motivo": "m"}, format="json").status_code, 403)
        self.client.force_authenticate(self.equipe)
        self.assertEqual(self.client.post(f"/api/pendencias/{p.id}/cancelar", {}, format="json").status_code, 400)
        self.assertEqual(self.client.post(f"/api/pendencias/{p.id}/cancelar", {"motivo": "Duplicada"}, format="json").status_code, 200)


class CicloOrgaoTeste(BaseTeste):
    def test_protocolo_exigencia_resposta_manifestacao_decisao(self):
        emp = self.criar_empreendimento()
        l01 = self.etapa(emp, "l01")
        r = self.client.post("/api/protocolos", {"empreendimento": emp.id, "etapa": l01.id, "orgao": self.prefeitura.id,
                                                  "numero": "2026/1", "assunto": "Aprovação", "data_protocolo": "2026-10-01"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        pid = r.data["id"]
        r = self.client.post(f"/api/protocolos/{pid}/exigencias", {"descricao": "Ajustar recuos", "recebida_em": "2026-10-10",
                                                                    "prazo_resposta": "2026-10-20"}, format="json")
        self.assertEqual(r.status_code, 201)
        exig_id, pend_id = r.data["id"], r.data["pendencia"]
        pend = Pendencia.objects.get(pk=pend_id)
        self.assertTrue(pend.impeditiva)
        self.assertIn("2026/1", pend.fundamento)
        l01.refresh_from_db()
        self.assertEqual(l01.situacao, "em_exigencia")

        r = self.client.post(f"/api/exigencias/{exig_id}/resposta", {"descricao": "Pranchas revisadas", "enviada_em": "2026-10-15"}, format="multipart")
        self.assertEqual(r.status_code, 201)
        pend.refresh_from_db()
        self.assertEqual(pend.situacao, "aguardando")

        r = self.client.post(f"/api/exigencias/{exig_id}/manifestacao", {"atendida": True, "manifestacao": "Atendida", "data": "2026-10-18"}, format="json")
        self.assertEqual(r.status_code, 200)
        pend.refresh_from_db()
        self.assertEqual(pend.situacao, "concluida")
        l01.refresh_from_db()
        self.assertEqual(l01.situacao, "em_andamento")

        r = self.client.post("/api/decisoes", {"empreendimento": emp.id, "protocolo": pid, "orgao": self.prefeitura.id,
                                                "tipo": "aprovacao", "data": "2026-10-25", "descricao": "Projeto aprovado"}, format="multipart")
        self.assertEqual(r.status_code, 400)  # sem arquivo de evidência
        r = self.client.post("/api/decisoes", {"empreendimento": emp.id, "protocolo": pid, "orgao": self.prefeitura.id,
                                                "tipo": "aprovacao", "data": "2026-10-25", "descricao": "Projeto aprovado",
                                                "arquivo": pdf()}, format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        r = self.client.get(f"/api/protocolos/{pid}")
        self.assertEqual(r.data["situacao"], "deferido")


class AutorizacaoTeste(BaseTeste):
    def test_cliente_nao_acessa_outra_empresa(self):
        emp_a = self.criar_empreendimento("Emp A", self.empresa_a)
        emp_b = self.criar_empreendimento("Emp B", self.empresa_b)
        tipo = TipoDocumento.objects.get(nome="Alvará de construção")
        r = self.client.post("/api/documentos", {"tipo": tipo.id, "titular": "empreendimento", "empreendimento": emp_b.id,
                                                  "arquivo": pdf()}, format="multipart")
        doc_b, versao_b = r.data["id"], r.data["versao_atual"]["id"]
        AcessoEmpreendimento.objects.create(usuario=self.cliente, empreendimento=emp_a)

        self.client.force_authenticate(self.cliente)
        r = self.client.get("/api/empreendimentos")
        self.assertEqual([e["id"] for e in r.data], [emp_a.id])
        for url in (f"/api/empreendimentos/{emp_b.id}", f"/api/empreendimentos/{emp_b.id}/exportar",
                    f"/api/documentos/{doc_b}", f"/api/versoes/{versao_b}/arquivo", f"/api/pendencias?empreendimento={emp_b.id}"):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        r = self.client.get("/api/exportar/pendencias.csv")
        self.assertNotIn("Emp B", r.content.decode("utf-8"))
        self.assertEqual(self.client.get("/api/empresas").status_code, 403)

    def test_cliente_so_consulta(self):
        emp = self.criar_empreendimento()
        AcessoEmpreendimento.objects.create(usuario=self.cliente, empreendimento=emp)
        self.client.force_authenticate(self.cliente)
        r = self.client.post("/api/pendencias", {"empreendimento": emp.id, "titulo": "X", "origem": "cliente", "fundamento": "f",
                                                  "proxima_providencia": "y"}, format="json")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.get(f"/api/empreendimentos/{emp.id}/resumo").status_code, 200)

    def test_acesso_revogado_corta_na_hora(self):
        emp = self.criar_empreendimento()
        acesso = AcessoEmpreendimento.objects.create(usuario=self.cliente, empreendimento=emp)
        self.client.force_authenticate(self.admin)
        self.client.post(f"/api/acessos/{acesso.id}/revogar")
        self.client.force_authenticate(self.cliente)
        self.assertEqual(self.client.get(f"/api/empreendimentos/{emp.id}").status_code, 404)


class ContasTeste(BaseTeste):
    def entrar(self, email, senha):
        self.client.force_authenticate(None)
        return self.client.post("/api/auth/entrar", {"email": email, "senha": senha}, format="json")

    def test_bloqueio_apos_5_falhas(self):
        for _ in range(5):
            self.assertEqual(self.entrar("equipe@t.local", "errada").status_code, 400)
        self.assertEqual(self.entrar("equipe@t.local", "SenhaMuitoForte#1").status_code, 429)

    def test_senha_provisoria_exige_troca(self):
        self.client.force_authenticate(self.admin)
        r = self.client.post("/api/usuarios", {"nome": "Nova Pessoa", "email": "nova@t.local", "papel": "equipe"}, format="json")
        self.assertEqual(r.status_code, 201)
        provisoria = r.data["senha_provisoria"]
        r = self.entrar("nova@t.local", provisoria)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data["deve_trocar_senha"])
        self.assertEqual(self.client.get("/api/painel").status_code, 403)
        r = self.client.post("/api/auth/trocar-senha", {"nova_senha": "123456789012"}, format="json")
        self.assertEqual(r.status_code, 400)  # numérica
        r = self.client.post("/api/auth/trocar-senha", {"nova_senha": "girassol azul na varanda"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(self.client.get("/api/painel").status_code, 200)

    def test_cnpj_invalido(self):
        self.client.force_authenticate(self.equipe)
        r = self.client.post("/api/empresas", {"razao_social": "X", "tipo": "spe", "cnpj": "11.111.111/1111-11"}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/empresas", {"razao_social": "SPE em constituição", "tipo": "spe", "cnpj": ""}, format="json")
        self.assertEqual(r.status_code, 201)


class RelatoriosTeste(BaseTeste):
    def test_relatorio_mostra_impedimentos_responsavel_e_proxima_acao(self):
        emp = self.criar_empreendimento()
        Pendencia.objects.create(empreendimento=emp, titulo="Exigência cartório", origem="cartorio", fundamento="Nota 12",
                                 proxima_providencia="Responder nota", impeditiva=True, responsavel_usuario=self.equipe,
                                 prazo=date.today() + timedelta(days=3))
        r = self.client.get(f"/api/empreendimentos/{emp.id}/relatorio")
        self.assertEqual(r.status_code, 200)
        imp = r.data["impedimentos"]["pendencias"][0]
        self.assertEqual(imp["responsavel"], "Equipe")
        self.assertEqual(imp["proxima_providencia"], "Responder nota")
        r = self.client.get(f"/api/whatsapp?responsavel=usuario:{self.equipe.id}")
        self.assertIn("Responder nota", r.data["texto"])
