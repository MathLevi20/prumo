from django.contrib import admin

from .models import Terreno, Tipologia, Unidade

admin.site.register([Terreno, Tipologia, Unidade])
