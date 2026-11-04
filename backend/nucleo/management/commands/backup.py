"""
Backup consistente do banco e dos arquivos, com manifesto de hashes (cap. 11.4 e RNF-08).

Uso: python manage.py backup [--destino /caminho/protegido]
"""
import json
import shutil
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from nucleo.arquivos import sha256_do_disco


class Command(BaseCommand):
    help = "Gera cópia consistente do banco (JSON) e dos arquivos privados, com manifesto SHA-256."

    def add_arguments(self, parser):
        parser.add_argument("--destino", default=str(settings.BACKUP_DIR))

    def handle(self, *args, destino, **opcoes):
        pasta = Path(destino).expanduser() / f"prumo-{timezone.localtime():%Y%m%d-%H%M%S}"
        (pasta / "arquivos").mkdir(parents=True)
        banco = pasta / "banco.json"
        with transaction.atomic():  # leitura em uma única transação = retrato consistente
            with open(banco, "w", encoding="utf-8") as fp:
                call_command("dumpdata", "--natural-foreign", "--exclude=contenttypes", "--exclude=auth.permission",
                             "--exclude=sessions", "--indent=1", stdout=fp)
        manifesto = {"criado_em": timezone.now().isoformat(), "banco": sha256_do_disco(banco), "arquivos": {}}
        origem = Path(settings.MEDIA_ROOT)
        if origem.exists():
            for arq in sorted(p for p in origem.rglob("*") if p.is_file()):
                rel = arq.relative_to(origem).as_posix()
                alvo = pasta / "arquivos" / rel
                alvo.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(arq, alvo)
                manifesto["arquivos"][rel] = sha256_do_disco(alvo)
        (pasta / "manifesto.json").write_text(json.dumps(manifesto, indent=1), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Backup criado em {pasta} ({len(manifesto['arquivos'])} arquivos)."))
        self.stdout.write(f"Confira com: python manage.py verificar_backup {pasta}")
