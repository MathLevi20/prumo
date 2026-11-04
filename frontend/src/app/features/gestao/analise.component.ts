import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

import { Api } from '../../core/api.service';
import { Analise } from '../../core/models';
import { BarrasHorizontais, ColunasAgrupadas, ItemBarra, PontoColuna, SERIE_2 } from '../../shared/graficos.component';
import { Icon } from '../../shared/icon.component';

@Component({
  selector: 'p-analise',
  imports: [RouterLink, Icon, BarrasHorizontais, ColunasAgrupadas],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="page">
      <header class="page-header">
        <div>
          <p class="page-header__eyebrow">Inteligência</p>
          <h1>Análise da carteira</h1>
          <p class="page-header__desc">Onde a jornada concentra trabalho, quais órgãos demoram mais e onde nasce o retrabalho documental. Dados apurados automaticamente.</p>
        </div>
        <a routerLink="/indicadores" class="btn"><p-icon name="grafico" [size]="16" /> Indicadores do piloto</a>
      </header>

      @if (!dados()) {
        <div class="stats">@for (i of [1, 2, 3, 4]; track i) { <div class="skeleton h-24"></div> }</div>
        <div class="mt-5 grid gap-5 lg:grid-cols-2"><div class="skeleton h-80"></div><div class="skeleton h-80"></div></div>
      } @else {
        @let d = dados()!;
        <section class="stats" aria-label="Resumo">
          <div class="stat"><span class="stat__label">Pendências em aberto</span><span class="stat__value">{{ abertas() }}</span><span class="stat__hint">{{ d.pendencias.atrasadas }} em atraso</span></div>
          <div class="stat"><span class="stat__label">Pendências concluídas</span><span class="stat__value">{{ concluidas() }}</span><span class="stat__hint">todas com evidência registrada</span></div>
          <div class="stat"><span class="stat__label">Exigências recebidas</span><span class="stat__value">{{ totalExigencias() }}</span><span class="stat__hint">{{ abertasExigencias() }} ainda em aberto</span></div>
          <div class="stat"><span class="stat__label">Resposta a exigências</span><span class="stat__value">{{ tempoMedio() ?? '—' }}@if (tempoMedio() !== null) {<span class="ml-1 text-sm font-medium tracking-normal text-ink-500">dias</span>}</span><span class="stat__hint">tempo médio até responder</span></div>
        </section>

        <div class="mt-5 grid gap-5 lg:grid-cols-2">
          <section class="card">
            <header class="card__header"><div><h2>Fluxo semanal de pendências</h2><p class="card__subtitle">Criadas × concluídas nas últimas 12 semanas</p></div></header>
            <div class="card__body"><p-colunas [pontos]="fluxo()" nomeA="Criadas" nomeB="Concluídas" titulo="Pendências criadas e concluídas por semana" /></div>
          </section>

          <section class="card">
            <header class="card__header"><div><h2>Carteira por fase atual</h2><p class="card__subtitle">Empreendimentos ativos na primeira fase ainda não resolvida</p></div></header>
            <div class="card__body"><p-barras [itens]="fases()" /></div>
          </section>

          <section class="card">
            <header class="card__header"><div><h2>Pendências abertas por origem</h2><p class="card__subtitle">De onde vem a cobrança</p></div></header>
            <div class="card__body"><p-barras [itens]="origens()" /></div>
          </section>

          <section class="card">
            <header class="card__header"><div><h2>Retrabalho documental</h2><p class="card__subtitle">Devoluções e exigências por tipo de documento</p></div></header>
            <div class="card__body"><p-barras [itens]="devolucoes()" [cor]="serie2" /></div>
          </section>

          <section class="card lg:col-span-2">
            <header class="card__header"><div><h2>Exigências por órgão</h2><p class="card__subtitle">Volume, pendentes e tempo médio entre receber e responder</p></div></header>
            @if (d.orgaos.length) {
              <div class="table-wrap">
                <table class="table">
                  <thead><tr><th>Órgão</th><th class="num">Exigências</th><th class="num">Em aberto</th><th class="num">Tempo médio de resposta</th></tr></thead>
                  <tbody>
                    @for (o of d.orgaos; track o.orgao) {
                      <tr>
                        <td class="cell-title">{{ o.orgao }}</td>
                        <td class="num">{{ o.total }}</td>
                        <td class="num">@if (o.abertas) { <span class="badge badge--risk">{{ o.abertas }}</span> } @else { 0 }</td>
                        <td class="num">{{ o.tempo_medio !== null ? o.tempo_medio + ' dias' : '—' }}</td>
                      </tr>
                    }
                  </tbody>
                </table>
              </div>
            } @else {
              <p class="card__body text-ink-500">Nenhuma exigência registrada.</p>
            }
          </section>

          <section class="card lg:col-span-2">
            <header class="card__header"><div><h2>Progresso por empreendimento</h2><p class="card__subtitle">Etapas aplicáveis concluídas</p></div></header>
            <div class="card__body"><p-barras [itens]="progresso()" unidade="%" /></div>
          </section>
        </div>
        <p class="mt-4 text-xs text-ink-500">Progresso documental mede trabalho feito, não chance de aprovação.</p>
      }
    </div>
  `,
})
export class AnalisePage {
  private readonly api = inject(Api);
  protected readonly dados = signal<Analise | null>(null);
  protected readonly serie2 = SERIE_2;

  protected readonly abertas = computed(() => {
    const s = this.dados()?.pendencias.por_situacao ?? {};
    return (s['aberta'] ?? 0) + (s['em_andamento'] ?? 0) + (s['aguardando'] ?? 0);
  });
  protected readonly concluidas = computed(() => this.dados()?.pendencias.por_situacao['concluida'] || 0);
  protected readonly totalExigencias = computed(() => (this.dados()?.orgaos ?? []).reduce((n, o) => n + o.total, 0));
  protected readonly abertasExigencias = computed(() => (this.dados()?.orgaos ?? []).reduce((n, o) => n + o.abertas, 0));
  protected readonly tempoMedio = computed(() => {
    const t = (this.dados()?.orgaos ?? []).filter(o => o.tempo_medio !== null);
    return t.length ? Math.round((10 * t.reduce((n, o) => n + o.tempo_medio!, 0)) / t.length) / 10 : null;
  });
  protected readonly fluxo = computed<PontoColuna[]>(() =>
    (this.dados()?.pendencias.fluxo ?? []).map(f => ({
      rotulo: new Date(f.semana + 'T00:00:00').toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' }),
      a: f.criadas,
      b: f.concluidas,
    })),
  );
  protected readonly fases = computed<ItemBarra[]>(() => (this.dados()?.fases ?? []).map(f => ({ rotulo: f.nome, valor: f.total, destaque: f.total > 0 })));
  protected readonly origens = computed<ItemBarra[]>(() => (this.dados()?.pendencias.por_origem ?? []).map(o => ({ rotulo: o.nome, valor: o.total })));
  protected readonly devolucoes = computed<ItemBarra[]>(() => (this.dados()?.devolucoes ?? []).map(d => ({ rotulo: d.tipo, valor: d.total })));
  protected readonly progresso = computed<ItemBarra[]>(() =>
    (this.dados()?.progresso ?? []).map(p => ({ rotulo: p.nome, valor: p.percentual, sub: `${p.concluidas}/${p.aplicaveis} etapas` })),
  );

  constructor() {
    this.api.get<Analise>('/analise').subscribe(d => this.dados.set(d));
  }
}
