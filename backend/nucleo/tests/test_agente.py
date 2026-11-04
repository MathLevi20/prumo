"""Agente Prumo: verificação de status, documentos, notificações e conversa."""
from datetime import timedelta

from django.utils import timezone

from .test_aceitacao import BaseTeste

from nucleo.models import MensagemAgente, NotificacaoAgente, Pendencia


class AgenteTeste(BaseTeste):
    def setUp(self):
        self.emp = self.criar_empreendimento(nome="Empresa do Agente")
        Pendencia.objects.create(
            empreendimento=self.emp,
            titulo="Reemitir cartão CNPJ",
            origem=Pendencia.Origem.CAIXA,
            fundamento="Checklist GERIC",
            proxima_providencia="Enviar cartão atualizado",
            prazo=timezone.localdate() - timedelta(days=2),
            impeditiva=True,
            responsavel_usuario=self.equipe,
        )
        self.client.force_authenticate(self.equipe)

    def test_visao_traz_processos_quadrante_e_documentos(self):
        r = self.client.get("/api/agente/visao")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data["resumo"]["processos"], 1)
        self.assertEqual(len(r.data["quadrante"]), 4)
        self.assertEqual(
            {q["chave"] for q in r.data["quadrante"]},
            {"agir", "planejar", "resolver", "monitorar"},
        )
        self.assertTrue(r.data["processos"][0]["achados"])
        self.assertIn("documentos", r.data)
        self.assertIn("sugestoes", r.data)

    def test_verificar_persiste_e_deduplica_notificacoes(self):
        r1 = self.client.post("/api/agente/verificar", {}, format="json")
        self.assertEqual(r1.status_code, 200, r1.content)
        total = r1.data["notificacoes"]["total"]
        self.assertGreater(total, 0)
        self.assertEqual(r1.data["notificacoes_criadas"], total)
        self.assertEqual(NotificacaoAgente.objects.filter(usuario=self.equipe).count(), total)

        r2 = self.client.post("/api/agente/verificar", {}, format="json")
        self.assertEqual(r2.status_code, 200, r2.content)
        self.assertEqual(r2.data["notificacoes_criadas"], 0)
        self.assertEqual(NotificacaoAgente.objects.filter(usuario=self.equipe).count(), total)

    def test_chat_responde_quadrante_e_guarda_historico(self):
        r = self.client.post("/api/agente/chat", {"mensagem": "Mostre o quadrante"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertIn("Agir agora", r.data["conteudo"])
        self.assertEqual(r.data["dados"]["tipo"], "quadrante")

        historico = self.client.get("/api/agente/conversa")
        self.assertEqual(historico.status_code, 200)
        self.assertEqual(len(historico.data["mensagens"]), 2)
        self.assertEqual(historico.data["mensagens"][0]["papel"], "usuario")
        self.assertEqual(historico.data["mensagens"][1]["papel"], "agente")
        self.assertEqual(MensagemAgente.objects.filter(usuario=self.equipe).count(), 2)

    def test_chat_de_status_dispara_verificacao(self):
        r = self.client.post("/api/agente/chat", {"mensagem": "Como está a carteira?"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.data["dados"]["tipo"], "verificacao")
        self.assertGreater(NotificacaoAgente.objects.filter(usuario=self.equipe).count(), 0)

    def test_dossie_edital_tem_oito_itens_do_item_9(self):
        r = self.client.get("/api/agente/edital", {"empreendimento": self.emp.id})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(len(r.data["itens"]), 8)
        self.assertIn("ok", r.data["resumo"])
        self.assertIn("faltantes", r.data["resumo"])
        self.assertTrue(
            all(i["base"].startswith("Edital LC 0243/7081-2026") for i in r.data["itens"])
        )

    def test_notificacao_pode_ser_marcada_como_lida(self):
        self.client.post("/api/agente/verificar", {}, format="json")
        notificacao = NotificacaoAgente.objects.filter(usuario=self.equipe).first()
        self.assertIsNotNone(notificacao)

        r = self.client.post(f"/api/agente/notificacoes/{notificacao.id}/ler", {}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.data["lida"])

        lista = self.client.get("/api/agente/notificacoes")
        self.assertEqual(lista.status_code, 200, lista.content)
        self.assertEqual(lista.data["nao_lidas"], lista.data["total"] - 1)

    def test_pacote_dossie_zip_com_manifesto_sha256(self):
        import io
        import json
        import zipfile

        r = self.client.get(f"/api/empreendimentos/{self.emp.id}/pacote-dossie?escopo=habilitacao")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/zip")
        with zipfile.ZipFile(io.BytesIO(r.content), "r") as zf:
            nomes = zf.namelist()
            self.assertIn("00_MANIFESTO_SHA256.json", nomes)
            self.assertIn("00_FOLHA_DE_ROSTO_DOSSIE.html", nomes)
            manifesto = json.loads(zf.read("00_MANIFESTO_SHA256.json").decode("utf-8"))
            self.assertEqual(manifesto["empreendimento"]["id"], self.emp.id)
            self.assertEqual(len(manifesto["declaracoes_edital"]), 2)

    def test_geracao_e_inspecao_bim_ifc_cde(self):
        r = self.client.post(f"/api/empreendimentos/{self.emp.id}/bim", {}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.data["total_modelos"], 1)
        modelo = r.data["modelos"][0]
        self.assertEqual(modelo["esquema"], "IFC4")
        self.assertGreater(modelo["pavimentos"], 0)
        self.assertGreater(modelo["unidades_ifc"], 0)
        self.assertEqual(modelo["cde"]["codigo"], "WIP")

    def test_declaracao_edital_caixa_item_9(self):
        r_html = self.client.get(f"/api/empreendimentos/{self.emp.id}/declaracao-edital?tipo=menor_aprendiz")
        self.assertEqual(r_html.status_code, 200)
        self.assertIn("DECLARA", r_html.content.decode("utf-8"))

        r_post = self.client.post(
            f"/api/empreendimentos/{self.emp.id}/declaracao-edital",
            {"tipo": "menor_aprendiz"},
            format="json",
        )
        self.assertEqual(r_post.status_code, 201, r_post.content)
        self.assertGreaterEqual(r_post.data["resumo"]["ok"], 1)

    def test_mesa_analise_orgao_b2g(self):
        r = self.client.get("/api/mesa-orgao")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertIn("resumo", r.data)
        self.assertIn("protocolos", r.data)

    def test_poligono_terreno_georreferenciado_e_regra_r15(self):
        from incorporacao.models import Terreno
        from nucleo import conformidade

        t = Terreno.objects.create(
            empreendimento=self.emp,
            endereco="Av. Frei Serafim, 1000",
            matricula="12345",
            area_m2=2500,
        )
        r = self.client.post(f"/api/terrenos/{t.id}/demarcar", {}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(len(r.data["poligono"]), 4)
        self.assertIsNotNone(r.data["area_calculada_m2"])
        self.assertLessEqual(r.data["divergencia_area_pct"], 5.0)

        # Força polígono divergente (> 15%) para disparar a Regra R15
        t.area_m2 = 5000
        t.save(update_fields=["area_m2"])
        conf = conformidade.verificar(self.emp)
        regras = {a["regra"] for a in conf["alertas"]}
        self.assertIn("R15", regras)

