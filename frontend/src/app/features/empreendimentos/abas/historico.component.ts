import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';

import { Api } from '../../../core/api.service';
import { Evento } from '../../../core/models';
import { EventosLista } from '../../gestao/eventos-lista.component';
import { EmpreendimentoAtual } from '../empreendimento.store';

@Component({
  selector: 'p-aba-historico',
  imports: [EventosLista],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="between mb-3">
      <span class="small font-semibold text-ink-900">Trilha de auditoria imutável</span>
      <span class="badge badge--plain">{{ eventos().length }} evento(s)</span>
    </div>
    <p-eventos [eventos]="eventos()" [carregando]="carregando()" [mostrarEmpreendimento]="false" />
  `,
})
export class AbaHistorico {
  private readonly api = inject(Api);
  private readonly atual = inject(EmpreendimentoAtual);
  protected readonly eventos = signal<Evento[]>([]);
  protected readonly carregando = signal(true);

  constructor() {
    this.api.get<Evento[]>(`/empreendimentos/${this.atual.id()}/historico`).subscribe({
      next: e => { this.eventos.set(e); this.carregando.set(false); },
      error: () => this.carregando.set(false),
    });
  }
}
