import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from nucleo.arquivos import sha256_do_disco


class Command(BaseCommand):
    help = "Verifica a integridade de um backup comparando cada arquivo com o manifesto SHA-256."

    def add_arguments(self, parser):
        parser.add_argument("pasta")

    def handle(self, *args, pasta, **opcoes):
        base = Path(pasta).expanduser()
        manifesto = json.loads((base / "manifesto.json").read_text(encoding="utf-8"))
        falhas = []
        if sha256_do_disco(base / "banco.json") != manifesto["banco"]:
            falhas.append("banco.json")
        for rel, esperado in manifesto["arquivos"].items():
            alvo = base / "arquivos" / rel
            if not alvo.exists() or sha256_do_disco(alvo) != esperado:
                falhas.append(rel)
        if falhas:
            raise CommandError(f"{len(falhas)} item(ns) divergente(s): {', '.join(falhas[:10])}")
        self.stdout.write(self.style.SUCCESS(f"Backup íntegro: banco + {len(manifesto['arquivos'])} arquivos conferidos."))
