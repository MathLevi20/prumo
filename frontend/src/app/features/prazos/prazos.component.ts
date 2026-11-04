import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';

import { Api } from '../../core/api.service';
import { Auth } from '../../core/auth.service';
import { ItemPrazo } from '../../core/models';
import { Icon } from '../../shared/icon.component';
import { EmptyState, PrazoPipe } from '../../shared/ui';
import { PendenciaDetalhe } from '../pendencias/pendencia-detalhe.component';

const TIPOS: Record<ItemPrazo['tipo'], { nome: string; icone: string }> = {
  pendencia: { nome: 'Pendência', icone: 'tarefas' },
  etapa: { nome: 'Etapa', icone: 'ramo' },
  exigencia: { nome: 'Exigência', icone: 'alerta' },
  protocolo: { nome: 'Resposta de órgão', icone: 'carimbo' },
  validade: { nome: 'Validade', icone: 'arquivo' },
};

interface Grupo { chave: string; titulo: string; tom: string; itens: ItemPrazo[]; }

@Component({
  selector: 'p-prazos',
  imports: [FormsModule, Icon, EmptyState, PrazoPipe, PendenciaDetalhe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="page">
      <header class="page-header">
        <div>
          <p class="page-header__eyebrow">Acompanhamento</p>
          <h1>Prazos</h1>
          <p class="page-header__desc">Pendências, etapas, exigências, previsões de resposta de órgãos e validades de documentos — em ordem de data.</p>
        </div>
      </header>

      <div class="between mb-4 barra">
        <div class="row-wrap">
          <label class="small muted" for="janela">Próximos</label>
          <div class="segmented" role="group" aria-label="Janela de dias" id="janela">
            @for (d of janelas; track d) { <button type="button" [class.active]="dias() === d" (click)="mudarJanela(d)">{{ d }} dias</button> }
          </div>
        </div>
        <div class="row-wrap tipos" role="group" aria-label="Tipos">
          @for (t of tiposLista; track t.chave) {
            <label class="chip" [class.chip--on]="tiposAtivos().has(t.chave)">
              <input type="checkbox" [checked]="tiposAtivos().has(t.chave)" (change)="alternarTipo(t.chave)" />
              <p-icon [name]="t.icone" [size]="14" /> {{ t.nome }} <span class="muted">{{ contagem()[t.chave] || 0 }}</span>
            </label>
          }
        </div>
      </div>

      @if (carregando()) {
        <div class="skeleton" style="height: 360px"></div>
      } @else if (grupos().length) {
        <div class="stack">
          @for (g of grupos(); track g.chave) {
            <section class="card">
              <header class="card__header"><h2 [class]="'grupo grupo--' + g.tom">{{ g.titulo }}</h2><span class="badge badge--plain">{{ g.itens.length }}</span></header>
              <ul class="list">
                @for (i of g.itens; track i.tipo + i.ref + i.data) {
                  <li>
                    <button type="button" class="linha" (click)="abrir(i)">
                      <span class="data" [class]="'data data--' + tom(i)">
                        <span class="data__dia">{{ dia(i.data) }}</span>
                        <span class="data__mes">{{ mes(i.data) }}</span>
                      </span>
                      <span class="linha__main">
                        <span class="row-wrap">
                          <span class="badge badge--plain"><p-icon [name]="tipoInfo(i.tipo).icone" [size]="12" /> {{ tipoInfo(i.tipo).nome }}</span>
                          <span class="linha__title">{{ i.titulo }}</span>
                        </span>
                        <span class="linha__meta">
                          <span class="meta-item"><p-icon name="predio" [size]="13" />{{ i.empreendimento.nome }}</span>
                          @if (i.responsavel) { <span class="meta-item"><p-icon name="pessoa" [size]="13" />{{ i.responsavel }}</span> }
                          @if (i.detalhe) { <span class="truncate detalhe">{{ i.detalhe }}</span> }
                        </span>
                      </span>
                      <span class="linha__aside small strong" [class]="'linha__aside small strong txt--' + tom(i)">{{ i.data | prazo }}</span>
                    </button>
                  </li>
                }
              </ul>
            </section>
          }
        </div>
      } @else {
        <div class="card"><p-empty icone="calendario" titulo="Nenhum prazo na janela" texto="Aumente a janela de dias ou ative outros tipos." /></div>
      }
    </div>
    <p-pendencia-detalhe [id]="pendencia()" [podeRegistrar]="auth.interno()" (fechar)="pendencia.set(null)" (alterada)="carregar()" />
  `,
  styles: `
    .barra { flex-wrap: wrap; }
    .chip { display: inline-flex; align-items: center; gap: 6px; height: 30px; padding: 0 10px; border: 1px solid var(--line-200); border-radius: var(--radius-full); background: var(--surface); font-size: var(--text-sm); cursor: pointer; color: var(--ink-500); }
    .chip input { position: absolute; opacity: 0; pointer-events: none; }
    .chip:focus-within { box-shadow: var(--focus-ring); }
    .chip--on { border-color: var(--brand-500); background: var(--brand-50); color: var(--brand-700); }
    .grupo { font-size: var(--text-md); }
    .grupo--risk { color: var(--risk-700); }
    .grupo--warn { color: var(--warn-700); }
    .data { width: 48px; flex: none; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 6px 0; border-radius: 8px; background: var(--canvas); line-height: 1.1; }
    .data__dia { font-size: 1.125rem; font-weight: 700; }
    .data__mes { font-size: 10px; text-transform: uppercase; letter-spacing: .05em; color: var(--ink-500); }
    .data--risk { background: var(--risk-50); color: var(--risk-700); }
    .data--warn { background: var(--warn-50); color: var(--warn-700); }
    .txt--risk { color: var(--risk-700); }
    .txt--warn { color: var(--warn-700); }
    .detalhe { max-width: 420px; }
  `,
})
export class Prazos {
  private readonly api = inject(Api);
  protected readonly auth = inject(Auth);
  private readonly router = inject(Router);

  protected readonly janelas = [7, 15, 30, 60, 90];
  protected readonly dias = signal(30);
  protected readonly itens = signal<ItemPrazo[]>([]);
  protected readonly carregando = signal(true);
  protected readonly pendencia = signal<number | null>(null);
  protected readonly tiposLista = (Object.keys(TIPOS) as ItemPrazo['tipo'][]).map(chave => ({ chave, ...TIPOS[chave] }));
  protected readonly tiposAtivos = signal(new Set<ItemPrazo['tipo']>(Object.keys(TIPOS) as ItemPrazo['tipo'][]));

  protected readonly contagem = computed(() => {
    const c: Record<string, number> = {};
    for (const i of this.itens()) c[i.tipo] = (c[i.tipo] ?? 0) + 1;
    return c;
  });

  protected readonly grupos = computed<Grupo[]>(() => {
    const ativos = this.itens().filter(i => this.tiposAtivos().has(i.tipo));
    const g: Grupo[] = [
      { chave: 'atraso', titulo: 'Em atraso', tom: 'risk', itens: ativos.filter(i => i.dias < 0) },
      { chave: 'hoje', titulo: 'Hoje e amanhã', tom: 'warn', itens: ativos.filter(i => i.dias >= 0 && i.dias <= 1) },
      { chave: 'semana', titulo: 'Próximos 7 dias', tom: '', itens: ativos.filter(i => i.dias > 1 && i.dias <= 7) },
      { chave: 'depois', titulo: 'Mais adiante', tom: '', itens: ativos.filter(i => i.dias > 7) },
    ];
    return g.filter(x => x.itens.length);
  });

  constructor() {
    this.carregar();
  }

  protected carregar(): void {
    this.carregando.set(true);
    this.api.get<{ itens: ItemPrazo[] }>('/prazos', { dias: this.dias() }).subscribe({
      next: r => { this.itens.set(r.itens); this.carregando.set(false); },
      error: () => this.carregando.set(false),
    });
  }

  protected mudarJanela(d: number): void {
    this.dias.set(d);
    this.carregar();
  }

  protected alternarTipo(t: ItemPrazo['tipo']): void {
    this.tiposAtivos.update(s => {
      const n = new Set(s);
      if (n.has(t)) n.delete(t); else n.add(t);
      return n;
    });
  }

  protected tipoInfo(t: ItemPrazo['tipo']): { nome: string; icone: string } {
    return TIPOS[t];
  }

  protected tom(i: ItemPrazo): string {
    return i.dias < 0 ? 'risk' : i.dias <= 3 ? 'warn' : '';
  }

  protected dia(d: string): string { return d.slice(8, 10); }
  protected mes(d: string): string {
    return new Date(d + 'T00:00:00').toLocaleDateString('pt-BR', { month: 'short' }).replace('.', '');
  }

  protected abrir(i: ItemPrazo): void {
    if (i.tipo === 'pendencia') { this.pendencia.set(i.ref); return; }
    const aba = i.tipo === 'etapa' ? 'jornada' : i.tipo === 'validade' ? 'documentos' : 'protocolos';
    this.router.navigate(['/empreendimentos', i.empreendimento.id, aba], { queryParams: i.tipo === 'etapa' ? { etapa: i.ref } : {} });
  }
}
