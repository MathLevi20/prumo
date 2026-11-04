import { Injectable, inject, signal } from '@angular/core';

import { Api } from '../../core/api.service';
import { Empreendimento, Etapa, SeisPerguntas } from '../../core/models';

/** Estado do empreendimento aberto, compartilhado entre o cabeçalho e as abas. */
@Injectable()
export class EmpreendimentoAtual {
  private readonly api = inject(Api);

  readonly id = signal<number | null>(null);
  readonly emp = signal<Empreendimento | null>(null);
  readonly resumo = signal<SeisPerguntas | null>(null);
  readonly etapas = signal<Etapa[]>([]);
  readonly naoEncontrado = signal(false);

  abrir(id: number): void {
    if (this.id() === id) return;
    this.id.set(id);
    this.emp.set(null);
    this.resumo.set(null);
    this.etapas.set([]);
    this.naoEncontrado.set(false);
    this.recarregar();
  }

  recarregar(): void {
    const id = this.id();
    if (!id) return;
    this.api.get<Empreendimento>(`/empreendimentos/${id}`).subscribe({
      next: e => this.emp.set(e),
      error: () => this.naoEncontrado.set(true),
    });
    this.recarregarResumo();
  }

  recarregarResumo(): void {
    const id = this.id();
    if (id) this.api.get<SeisPerguntas>(`/empreendimentos/${id}/resumo`).subscribe(r => this.resumo.set(r));
  }

  carregarEtapas(): void {
    const id = this.id();
    if (id) this.api.get<Etapa[]>(`/empreendimentos/${id}/etapas`).subscribe(e => this.etapas.set(e));
  }

  /** Após qualquer registro que afete situação ou pendências. */
  alterado(): void {
    this.recarregarResumo();
    if (this.etapas().length) this.carregarEtapas();
  }
}
