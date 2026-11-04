from django.contrib import admin

from . import models

for modelo in (
    models.Orgao, models.Modalidade, models.TipoDocumento, models.Empresa, models.Pessoa,
    models.ModeloJornada, models.EtapaModelo, models.Empreendimento, models.Pendencia, models.Protocolo,
):
    admin.site.register(modelo)
