"""Terrenos, tipologias e unidades: estrutura para comercialização e repasses futuros (RF-06)."""
from django.db import models

from nucleo.models import Empreendimento


class Terreno(models.Model):
    class FormaAquisicao(models.TextChoices):
        PROPRIO = "proprio", "Próprio"
        COMPRA = "compra", "Compra"
        PERMUTA = "permuta", "Permuta"
        INTEGRALIZACAO = "integralizacao", "Integralização"

    empreendimento = models.ForeignKey(Empreendimento, on_delete=models.CASCADE, related_name="terrenos")
    endereco = models.CharField(max_length=300)
    matricula = models.CharField(max_length=60, blank=True)
    cartorio = models.CharField(max_length=150, blank=True)
    area_m2 = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    poligono = models.JSONField(
        default=list,
        blank=True,
        help_text="Lista de coordenadas [[lat, lng], ...] do polígono georreferenciado da gleba/terreno.",
    )
    area_calculada_m2 = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Área planimétrica (m²) apurada automaticamente a partir do polígono georreferenciado.",
    )
    forma_aquisicao = models.CharField(max_length=20, choices=FormaAquisicao.choices, default=FormaAquisicao.PROPRIO)
    observacao = models.TextField(blank=True)

    class Meta:
        ordering = ["id"]


class Tipologia(models.Model):
    empreendimento = models.ForeignKey(Empreendimento, on_delete=models.CASCADE, related_name="tipologias")
    nome = models.CharField(max_length=120)
    area_privativa_m2 = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    quartos = models.PositiveSmallIntegerField(null=True, blank=True)
    valor_estimado = models.DecimalField(
        "valor (estimativa interna)", max_digits=12, decimal_places=2, null=True, blank=True
    )

    class Meta:
        ordering = ["nome"]
        unique_together = [("empreendimento", "nome")]

    def __str__(self):
        return self.nome


class Unidade(models.Model):
    class Situacao(models.TextChoices):
        DISPONIVEL = "disponivel", "Disponível"
        RESERVADA = "reservada", "Reservada"
        VENDIDA = "vendida", "Vendida"
        REPASSADA = "repassada", "Repassada"

    empreendimento = models.ForeignKey(Empreendimento, on_delete=models.CASCADE, related_name="unidades")
    tipologia = models.ForeignKey(Tipologia, null=True, blank=True, on_delete=models.SET_NULL, related_name="unidades")
    identificacao = models.CharField(max_length=40)
    bloco = models.CharField(max_length=40, blank=True)
    andar = models.SmallIntegerField(null=True, blank=True)
    situacao = models.CharField(max_length=20, choices=Situacao.choices, default=Situacao.DISPONIVEL)

    class Meta:
        ordering = ["bloco", "identificacao"]
        unique_together = [("empreendimento", "bloco", "identificacao")]
