import math
from decimal import Decimal
from django.db import IntegrityError, transaction
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from nucleo import auditoria
from nucleo.acesso import empreendimentos_visiveis, exigir_registro, obter_empreendimento

from .models import Terreno, Tipologia, Unidade


def calcular_area_poligono_m2(poligono: list) -> float | None:
    """Calcula a área geodésica em m² de um polígono [[lat, lng], ...] por projeção tangente local (Shoelace)."""
    if not isinstance(poligono, list) or len(poligono) < 3:
        return None
    pts: list[tuple[float, float]] = []
    for item in poligono:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            try:
                pts.append((float(item[0]), float(item[1])))
            except (TypeError, ValueError):
                continue
        elif isinstance(item, dict) and "lat" in item and "lng" in item:
            try:
                pts.append((float(item["lat"]), float(item["lng"])))
            except (TypeError, ValueError):
                continue
    if len(pts) < 3:
        return None
    lat0 = sum(p[0] for p in pts) / len(pts)
    lng0 = sum(p[1] for p in pts) / len(pts)
    r = 6378137.0
    cos_lat = math.cos(math.radians(lat0))
    xy = [
        (math.radians(lng - lng0) * r * cos_lat, math.radians(lat - lat0) * r)
        for lat, lng in pts
    ]
    soma = 0.0
    n = len(xy)
    for i in range(n):
        x1, y1 = xy[i]
        x2, y2 = xy[(i + 1) % n]
        soma += x1 * y2 - x2 * y1
    return round(abs(soma) * 0.5, 2)


class TerrenoSerializer(serializers.ModelSerializer):
    forma_aquisicao_label = serializers.CharField(source="get_forma_aquisicao_display", read_only=True)
    divergencia_area_pct = serializers.SerializerMethodField()

    class Meta:
        model = Terreno
        fields = [
            "id", "empreendimento", "endereco", "matricula", "cartorio", "area_m2",
            "poligono", "area_calculada_m2", "divergencia_area_pct",
            "forma_aquisicao", "forma_aquisicao_label", "observacao",
        ]
        read_only_fields = ["area_calculada_m2", "divergencia_area_pct"]

    def get_divergencia_area_pct(self, obj) -> float | None:
        if obj.area_m2 and obj.area_calculada_m2 and float(obj.area_m2) > 0:
            mat = float(obj.area_m2)
            calc = float(obj.area_calculada_m2)
            return round(abs(calc - mat) / mat * 100.0, 1)
        return None

    def validate_poligono(self, valor):
        if not valor:
            return []
        if not isinstance(valor, list):
            raise serializers.ValidationError("O polígono deve ser uma lista de coordenadas [lat, lng].")
        limpo = []
        for p in valor:
            if isinstance(p, (list, tuple)) and len(p) >= 2:
                limpo.append([round(float(p[0]), 6), round(float(p[1]), 6)])
            elif isinstance(p, dict) and "lat" in p and "lng" in p:
                limpo.append([round(float(p["lat"]), 6), round(float(p["lng"]), 6)])
        if limpo and len(limpo) < 3:
            raise serializers.ValidationError("Informe ao menos 3 vértices para fechar o polígono do terreno.")
        return limpo

    def save(self, **kwargs):
        poligono = self.validated_data.get("poligono")
        if poligono is not None:
            area = calcular_area_poligono_m2(poligono)
            kwargs["area_calculada_m2"] = Decimal(str(area)) if area is not None else None
        return super().save(**kwargs)


class TipologiaSerializer(serializers.ModelSerializer):
    total_unidades = serializers.IntegerField(source="unidades.count", read_only=True)

    class Meta:
        model = Tipologia
        fields = ["id", "empreendimento", "nome", "area_privativa_m2", "quartos", "valor_estimado", "total_unidades"]


class UnidadeSerializer(serializers.ModelSerializer):
    tipologia_nome = serializers.CharField(source="tipologia.nome", read_only=True, default=None)
    situacao_label = serializers.CharField(source="get_situacao_display", read_only=True)

    class Meta:
        model = Unidade
        fields = ["id", "empreendimento", "tipologia", "tipologia_nome", "identificacao", "bloco", "andar", "situacao", "situacao_label"]


class EscopoEmpreendimentoViewSet(viewsets.ModelViewSet):
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    modelo = None

    def get_queryset(self):
        qs = self.modelo.objects.filter(empreendimento__in=empreendimentos_visiveis(self.request.user))
        if self.request.query_params.get("empreendimento"):
            qs = qs.filter(empreendimento=obter_empreendimento(self.request.user, self.request.query_params["empreendimento"]))
        return qs

    def perform_create(self, serializer):
        emp = obter_empreendimento(self.request.user, serializer.validated_data["empreendimento"].pk)
        exigir_registro(self.request.user, emp)
        obj = serializer.save()
        auditoria.registrar(self.request, "criacao", obj, f"{obj._meta.verbose_name.capitalize()} cadastrado(a)", depois=auditoria.foto(obj))

    def perform_update(self, serializer):
        exigir_registro(self.request.user, serializer.instance.empreendimento)
        antes = auditoria.foto(serializer.instance)
        obj = serializer.save()
        auditoria.registrar(self.request, "alteracao", obj, f"{obj._meta.verbose_name.capitalize()} alterado(a)", antes=antes, depois=auditoria.foto(obj))

    def perform_destroy(self, instance):
        exigir_registro(self.request.user, instance.empreendimento)
        auditoria.registrar(self.request, "exclusao", instance, f"{instance._meta.verbose_name.capitalize()} removido(a)", antes=auditoria.foto(instance))
        instance.delete()


class TerrenoViewSet(EscopoEmpreendimentoViewSet):
    modelo = Terreno
    serializer_class = TerrenoSerializer

    @action(detail=True, methods=["post"], url_path="demarcar")
    def demarcar(self, request, pk=None):
        """Gera um polígono georreferenciado inicial em torno das coordenadas do empreendimento proporcional à área da matrícula."""
        terreno = self.get_object()
        emp = terreno.empreendimento
        exigir_registro(request.user, emp)
        lat = float(emp.latitude) if emp.latitude is not None else -5.0892
        lng = float(emp.longitude) if emp.longitude is not None else -42.8016
        area_alvo = float(terreno.area_m2) if terreno.area_m2 and float(terreno.area_m2) > 0 else 2400.0
        # Retângulo de proporção 1 : 1.5 centrado em (lat, lng)
        lado_x = math.sqrt(area_alvo * 1.5)
        lado_y = area_alvo / lado_x
        r = 6378137.0
        dlat = math.degrees((lado_y / 2.0) / r)
        dlng = math.degrees((lado_x / 2.0) / (r * math.cos(math.radians(lat))))
        poligono = [
            [round(lat - dlat, 6), round(lng - dlng, 6)],
            [round(lat - dlat, 6), round(lng + dlng, 6)],
            [round(lat + dlat, 6), round(lng + dlng, 6)],
            [round(lat + dlat, 6), round(lng - dlng, 6)],
        ]
        area_calc = calcular_area_poligono_m2(poligono)
        antes = auditoria.foto(terreno)
        terreno.poligono = poligono
        terreno.area_calculada_m2 = Decimal(str(area_calc)) if area_calc else None
        terreno.save(update_fields=["poligono", "area_calculada_m2"])
        auditoria.registrar(
            request, "alteracao", terreno,
            f"Polígono georreferenciado do terreno demarcado ({area_calc} m²)",
            antes=antes, depois=auditoria.foto(terreno),
        )
        return Response(TerrenoSerializer(terreno).data)


class TipologiaViewSet(EscopoEmpreendimentoViewSet):
    modelo = Tipologia
    serializer_class = TipologiaSerializer


class UnidadeViewSet(EscopoEmpreendimentoViewSet):
    modelo = Unidade
    serializer_class = UnidadeSerializer
    filterset_fields = ["situacao", "tipologia", "bloco"]

    def get_queryset(self):
        return super().get_queryset().select_related("tipologia")

    @action(detail=False, methods=["post"])
    def lote(self, request):
        """Cria unidades em lote: prefixo + numeração por andar (ex.: 101..104, 201..204)."""
        emp = obter_empreendimento(request.user, request.data.get("empreendimento"))
        exigir_registro(request.user, emp)
        try:
            andares = int(request.data.get("andares", 1))
            por_andar = int(request.data.get("por_andar", 1))
            andar_inicial = int(request.data.get("andar_inicial", 1))
        except (TypeError, ValueError):
            raise ValidationError({"detail": "Informe números válidos para andares e unidades por andar."})
        if not (1 <= andares <= 60 and 1 <= por_andar <= 40):
            raise ValidationError({"detail": "Limite: até 60 andares e 40 unidades por andar."})
        bloco = (request.data.get("bloco") or "").strip()
        tipologia = None
        if request.data.get("tipologia"):
            tipologia = Tipologia.objects.filter(pk=request.data["tipologia"], empreendimento=emp).first()
        novas = [
            Unidade(empreendimento=emp, tipologia=tipologia, bloco=bloco, andar=a, identificacao=f"{a}{n:02d}")
            for a in range(andar_inicial, andar_inicial + andares)
            for n in range(1, por_andar + 1)
        ]
        try:
            with transaction.atomic():
                Unidade.objects.bulk_create(novas)
        except IntegrityError:
            raise ValidationError({"detail": "Algumas unidades já existem neste bloco. Ajuste o bloco ou os andares."})
        auditoria.registrar(request, "criacao", None, f"{len(novas)} unidades criadas em lote" + (f" (bloco {bloco})" if bloco else ""),
                            empreendimento=emp, entidade="unidade")
        return Response({"criadas": len(novas)}, status=status.HTTP_201_CREATED)
