import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { Api } from '../../../core/api.service';
import { Pendencia, PendenciaResumo } from '../../../core/models';
import { Icon } from '../../../shared/icon.component';
import { EmptyState } from '../../../shared/ui';
import { PendenciaDetalhe } from '../../pendencias/pendencia-detalhe.component';
import { PendenciaForm } from '../../pendencias/pendencia-form.component';
import { PendenciaItem } from '../../pendencias/pendencia-item.component';
import { EmpreendimentoAtual } from '../empreendimento.store';

type Filtro = 'abertas' | 'impeditivas' | 'atrasadas' | 'encerradas' | 'todas';

@Component({
  selector: 'p-aba-pendencias',
  imports: [FormsModule, Icon, EmptyState, PendenciaItem, PendenciaDetalhe, PendenciaForm],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="between mb-4 barra">
      <div class="segmented" role="group" aria-label="Filtro">
        @for (f of filtros; track f.valor) {
          <button type="button" [class.active]="filtro() === f.valor" (click)="filtro.set(f.valor)">{{ f.nome }} <span class="muted">{{ contagem()[f.valor] }}</span></button>
        }
      </div>
      <div class="row-wrap">
        <div class="input-search" style="width: 260px; max-width: 100%">
          <p-icon name="busca" [size]="16" />
          <input type="search" class="input" placeholder="Buscar" aria-label="Buscar pendências" [ngModel]="busca()" (ngModelChange)="busca.set($event)" />
        </div>
        @if (atual.emp()?.pode_registrar) {
          <button type="button" class="btn btn--primary" (click)="novaAberta.set(true)"><p-icon name="mais" [size]="16" /> Nova pendência</button>
        }
      </div>
    </div>

    <section class="card">
      @if (carregando()) {
        <div class="card__body"><div class="skeleton" style="height: 200px"></div></div>
      } @else if (filtradas().length) {
        <ul class="list">
          @for (p of filtradas(); track p.id) {
            <li><p-pendencia-item [p]="p" [mostrarEmpreendimento]="false" (abrir)="aberta.set($event)" /></li>
          }
        </ul>
      } @else {
        <p-empty icone="tarefas" titulo="Nenhuma pendência aqui" [texto]="filtro() === 'abertas' ? 'Nada em aberto neste empreendimento.' : 'Nenhuma pendência para este filtro.'" />
      }
    </section>

    <p-pendencia-detalhe [id]="aberta()" [podeRegistrar]="atual.emp()?.pode_registrar ?? false" (fechar)="aberta.set(null)" (alterada)="aoAlterar()" />
    @if (atual.id(); as id) {
      <p-pendencia-form [aberto]="novaAberta()" [empreendimento]="id" [etapas]="atual.etapas()" (fechar)="novaAberta.set(false)" (salvo)="novaAberta.set(false); aoAlterar()" />
    }
  `,
  styles: `.barra { flex-wrap: wrap; }`,
})
export class AbaPendencias {
  private readonly api = inject(Api);
  protected readonly atual = inject(EmpreendimentoAtual);

  protected readonly filtros: { valor: Filtro; nome: string }[] = [
    { valor: 'abertas', nome: 'Em aberto' },
    { valor: 'impeditivas', nome: 'Impeditivas' },
    { valor: 'atrasadas', nome: 'Em atraso' },
    { valor: 'encerradas', nome: 'Encerradas' },
    { valor: 'todas', nome: 'Todas' },
  ];
  protected readonly filtro = signal<Filtro>('abertas');
  protected readonly busca = signal('');
  protected readonly todas = signal<Pendencia[]>([]);
  protected readonly carregando = signal(true);
  protected readonly aberta = signal<number | null>(null);
  protected readonly novaAberta = signal(false);

  private readonly resumos = computed<PendenciaResumo[]>(() =>
    this.todas().map(p => ({
      id: p.id, titulo: p.titulo, empreendimento: { id: p.empreendimento, nome: p.empreendimento_nome }, etapa: p.etapa_info,
      origem: p.origem, origem_label: p.origem_label, fundamento: p.fundamento, responsavel: p.responsavel_nome,
      responsavel_chave: p.responsavel_chave, prazo: p.prazo, dias_para_prazo: null, atrasada: p.atrasada,
      prioridade: p.prioridade, impeditiva: p.impeditiva, situacao: p.situacao, proxima_providencia: p.proxima_providencia,
    })),
  );

  private aberto(s: string): boolean {
    return ['aberta', 'em_andamento', 'aguardando'].includes(s);
  }

  protected readonly contagem = computed(() => {
    const l = this.resumos();
    return {
      abertas: l.filter(p => this.aberto(p.situacao)).length,
      impeditivas: l.filter(p => this.aberto(p.situacao) && p.impeditiva).length,
      atrasadas: l.filter(p => p.atrasada).length,
      encerradas: l.filter(p => !this.aberto(p.situacao)).length,
      todas: l.length,
    } as Record<Filtro, number>;
  });

  protected readonly filtradas = computed(() => {
    const t = this.busca().toLowerCase();
    const f = this.filtro();
    return this.resumos().filter(p => {
      const ok =
        f === 'todas' ||
        (f === 'abertas' && this.aberto(p.situacao)) ||
        (f === 'impeditivas' && this.aberto(p.situacao) && p.impeditiva) ||
        (f === 'atrasadas' && p.atrasada) ||
        (f === 'encerradas' && !this.aberto(p.situacao));
      return ok && (!t || `${p.titulo} ${p.fundamento} ${p.responsavel} ${p.proxima_providencia}`.toLowerCase().includes(t));
    });
  });

  constructor() {
    if (!this.atual.etapas().length) this.atual.carregarEtapas();
    this.carregar();
  }

  protected aoAlterar(): void {
    this.carregar();
    this.atual.alterado();
  }

  private carregar(): void {
    this.api.get<Pendencia[]>('/pendencias', { empreendimento: this.atual.id() }).subscribe({
      next: l => { this.todas.set(l); this.carregando.set(false); },
      error: () => this.carregando.set(false),
    });
  }
}
