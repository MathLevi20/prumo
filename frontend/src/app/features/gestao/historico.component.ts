import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { Api } from '../../core/api.service';
import { ACOES_HISTORICO } from '../../core/labels';
import { Empreendimento, Evento } from '../../core/models';
import { Icon } from '../../shared/icon.component';
import { EventosLista } from './eventos-lista.component';

@Component({
  selector: 'p-historico',
  imports: [FormsModule, Icon, EventosLista],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="page">
      <header class="page-header">
        <div>
          <p class="page-header__eyebrow">Trilha de auditoria</p>
          <h1>Histórico</h1>
          <p class="page-header__desc">Alterações relevantes com autor, data, IP, antes e depois. Os registros são imutáveis também no banco de dados.</p>
        </div>
      </header>
      <div class="filters mb-4">
        <div class="input-search grow" style="max-width: 360px">
          <p-icon name="busca" [size]="16" />
          <input type="search" class="input" placeholder="Buscar descrição ou usuário" aria-label="Buscar no histórico" [(ngModel)]="busca" (keyup.enter)="carregar()" />
        </div>
        <select class="select" aria-label="Empreendimento" [(ngModel)]="empreendimento" (ngModelChange)="carregar()">
          <option value="">Todos os empreendimentos</option>
          @for (e of empreendimentos(); track e.id) { <option [value]="'' + e.id">{{ e.nome }}</option> }
        </select>
        <select class="select" aria-label="Ação" [(ngModel)]="acao" (ngModelChange)="carregar()">
          <option value="">Todas as ações</option>
          @for (a of acoes; track a[0]) { <option [value]="a[0]">{{ a[1] }}</option> }
        </select>
        <button type="button" class="btn" (click)="carregar()">Filtrar</button>
      </div>
      <p-eventos [eventos]="eventos()" [carregando]="carregando()" />
      <p class="xsmall muted mt-4">Exibindo até 500 eventos mais recentes.</p>
    </div>
  `,
})
export class Historico {
  private readonly api = inject(Api);
  protected readonly eventos = signal<Evento[]>([]);
  protected readonly empreendimentos = signal<Empreendimento[]>([]);
  protected readonly carregando = signal(true);
  protected readonly acoes = Object.entries(ACOES_HISTORICO);
  protected busca = '';
  protected empreendimento = '';
  protected acao = '';

  constructor() {
    this.api.get<Empreendimento[]>('/empreendimentos').subscribe(e => this.empreendimentos.set(e));
    this.carregar();
  }

  protected carregar(): void {
    this.carregando.set(true);
    this.api.get<Evento[]>('/historico', { busca: this.busca, empreendimento: this.empreendimento, acao: this.acao }).subscribe({
      next: e => { this.eventos.set(e); this.carregando.set(false); },
      error: () => this.carregando.set(false),
    });
  }
}
