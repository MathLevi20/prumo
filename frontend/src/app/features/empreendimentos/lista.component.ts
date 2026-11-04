import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { Api } from '../../core/api.service';
import { Auth } from '../../core/auth.service';
import { ItemCarteira, Painel } from '../../core/models';
import { NotaConformidade } from '../../shared/conformidade.component';
import { Icon } from '../../shared/icon.component';
import { EmptyState, PrazoPipe, ProgressBar, StatusBadge } from '../../shared/ui';

@Component({
  selector: 'p-lista-empreendimentos',
  imports: [FormsModule, RouterLink, Icon, EmptyState, ProgressBar, StatusBadge, PrazoPipe, NotaConformidade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="page">
      <header class="page-header">
        <div>
          <p class="page-header__eyebrow">Carteira</p>
          <h1>Empreendimentos</h1>
          <p class="page-header__desc">Fase, pendências e responsável de cada empreendimento.</p>
        </div>
        @if (auth.interno()) {
          <div class="page-header__actions">
            <a class="btn btn--primary" routerLink="/empreendimentos/novo"><p-icon name="mais" [size]="16" /> Novo empreendimento</a>
          </div>
        }
      </header>

      <div class="between mb-4 barra">
        <div class="input-search grow" style="max-width: 420px">
          <p-icon name="busca" [size]="16" />
          <input type="search" class="input" placeholder="Buscar por nome, empresa ou município" aria-label="Buscar empreendimentos"
                 [ngModel]="busca()" (ngModelChange)="busca.set($event)" />
        </div>
        <div class="segmented" role="group" aria-label="Situação">
          @for (s of situacoes; track s.valor) {
            <button type="button" [class.active]="situacao() === s.valor" [attr.aria-pressed]="situacao() === s.valor" (click)="mudarSituacao(s.valor)">{{ s.nome }}</button>
          }
        </div>
      </div>

      @if (carregando()) {
        <div class="grade">@for (i of [1, 2, 3]; track i) { <div class="skeleton" style="height: 220px"></div> }</div>
      } @else if (filtrados().length) {
        <div class="grade">
          @for (e of filtrados(); track e.id) {
            <a class="card cartao" [routerLink]="['/empreendimentos', e.id]">
              <div class="cartao__topo">
                <span class="cartao__icone"><p-icon name="predio" [size]="20" /></span>
                <span class="flex items-center gap-1.5">
                  @if (e.usa_bim) { <span class="badge badge--violet badge--plain">BIM</span> }
                  <p-status tipo="empreendimento" [valor]="e.situacao" />
                </span>
              </div>
              <h2 class="cartao__nome">{{ e.nome }}</h2>
              <p class="muted small">{{ e.empresa }}</p>
              <p class="muted xsmall row"><p-icon name="local" [size]="13" /> {{ e.municipio }}/{{ e.uf }} · {{ e.modalidade }}</p>

              <div class="cartao__fase">
                <div class="between small"><span class="strong">{{ e.fase_atual_nome }}</span><span class="muted">{{ e.progresso.percentual }}%</span></div>
                <p-progress [valor]="e.progresso.percentual" class="mt-2" />
              </div>

              <div class="cartao__rodape">
                <div class="flex items-center justify-between gap-2">
                  <p-nota [nota]="e.conformidade.nota" [faixa]="e.conformidade.faixa" [comRotulo]="true" />
                  @if (!e.latitude) { <span class="text-xs text-ink-400" title="Sem coordenadas"><p-icon name="mapa" [size]="14" /></span> }
                </div>
                <span class="row-wrap">
                  @if (e.impeditivas) { <span class="badge badge--risk">{{ e.impeditivas }} impedimento(s)</span> }
                  @if (e.atrasadas) { <span class="badge badge--warn">{{ e.atrasadas }} em atraso</span> }
                  @if (!e.impeditivas && !e.atrasadas) { <span class="badge badge--ok">Sem impedimentos</span> }
                </span>
                <span class="xsmall muted">{{ e.pendencias_abertas }} pendência(s) · {{ e.proximo_prazo | prazo: 'sem prazo' }}</span>
              </div>
            </a>
          }
        </div>
      } @else {
        <div class="card">
          <p-empty icone="predio" titulo="Nenhum empreendimento encontrado"
                   [texto]="busca() ? 'Ajuste a busca ou a situação.' : 'Os empreendimentos autorizados para você aparecerão aqui.'">
            @if (auth.interno() && !busca()) { <a class="btn btn--primary" routerLink="/empreendimentos/novo">Criar empreendimento</a> }
          </p-empty>
        </div>
      }
    </div>
  `,
  styles: `
    .barra { flex-wrap: wrap; }
    .grade { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: var(--space-4); }
    .cartao { display: flex; flex-direction: column; gap: 4px; padding: var(--space-5); color: inherit; text-decoration: none !important; transition: border-color .15s, box-shadow .15s, transform .15s; }
    .cartao:hover { border-color: var(--color-brand-300); box-shadow: var(--shadow-md); transform: translateY(-2px); }
    .cartao__topo { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
    .cartao__icone { width: 40px; height: 40px; border-radius: 10px; display: grid; place-items: center; background: var(--brand-50); color: var(--brand-600); }
    .cartao__nome { font-size: var(--text-md); }
    .cartao__fase { margin: 14px 0 12px; padding-top: 14px; border-top: 1px solid var(--line-100); }
    .cartao__rodape { margin-top: auto; display: flex; flex-direction: column; gap: 8px; }
  `,
})
export class ListaEmpreendimentos {
  private readonly api = inject(Api);
  protected readonly auth = inject(Auth);

  protected readonly situacoes = [
    { valor: 'ativo', nome: 'Ativos' },
    { valor: 'pausado', nome: 'Pausados' },
    { valor: 'encerrado', nome: 'Encerrados' },
    { valor: 'todos', nome: 'Todos' },
  ];
  protected readonly situacao = signal('ativo');
  protected readonly busca = signal('');
  protected readonly itens = signal<ItemCarteira[]>([]);
  protected readonly carregando = signal(true);

  protected readonly filtrados = computed(() => {
    const t = this.busca().normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
    return this.itens().filter(e =>
      !t || `${e.nome} ${e.empresa} ${e.municipio}`.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().includes(t),
    );
  });

  constructor() {
    this.carregar();
  }

  protected mudarSituacao(valor: string): void {
    this.situacao.set(valor);
    this.carregar();
  }

  private carregar(): void {
    this.carregando.set(true);
    this.api.get<Painel>('/painel', { situacao: this.situacao() }).subscribe({
      next: d => { this.itens.set(d.carteira); this.carregando.set(false); },
      error: () => this.carregando.set(false),
    });
  }
}
