import { ChangeDetectionStrategy, Component, computed, input, signal } from '@angular/core';

/** Cores validadas (contraste ≥ 3:1 e separação para daltonismo): série 1 e série 2. */
export const SERIE_1 = '#0b7fa3';
export const SERIE_2 = '#b8731a';

export interface ItemBarra { rotulo: string; valor: number; sub?: string; destaque?: boolean; }

/** Barras horizontais de série única: rótulo à esquerda, valor direto ao fim da barra. */
@Component({
  selector: 'p-barras',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <ul class="flex flex-col gap-1" role="list">
      @for (i of itens(); track i.rotulo) {
        <li class="group grid grid-cols-[minmax(0,42%)_1fr] items-center gap-3 rounded-md px-1.5 py-1 transition hover:bg-ink-50"
            [attr.title]="i.rotulo + ': ' + i.valor + (unidade() ? ' ' + unidade() : '')">
          <span class="truncate text-[0.8125rem]" [class]="i.destaque ? 'font-semibold text-ink-900' : 'text-ink-600'">{{ i.rotulo }}</span>
          <span class="flex items-center gap-2">
            <span class="h-3 rounded-r-[4px] transition-[width] duration-500 group-hover:brightness-110"
                  [style.width.%]="largura(i.valor)" [style.minWidth.px]="i.valor ? 3 : 0" [style.background]="cor()"></span>
            <span class="text-xs font-semibold tabular-nums text-ink-700">{{ i.valor }}{{ unidade() ? ' ' + unidade() : '' }}</span>
            @if (i.sub) { <span class="truncate text-xs text-ink-400">{{ i.sub }}</span> }
          </span>
        </li>
      } @empty {
        <li class="py-6 text-center text-[0.8125rem] text-ink-500">Sem dados no período.</li>
      }
    </ul>
  `,
})
export class BarrasHorizontais {
  readonly itens = input.required<ItemBarra[]>();
  readonly cor = input(SERIE_1);
  readonly unidade = input('');
  private readonly maximo = computed(() => Math.max(1, ...this.itens().map(i => i.valor)));
  protected largura(v: number): number {
    return (78 * v) / this.maximo();
  }
}

export interface PontoColuna { rotulo: string; a: number; b: number; }

/** Colunas agrupadas de duas séries, um único eixo, com tooltip por grupo e legenda. */
@Component({
  selector: 'p-colunas',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-4 text-[0.8125rem] text-ink-600" role="list" aria-label="Legenda">
        <span class="flex items-center gap-1.5" role="listitem"><span class="size-2.5 rounded-sm" [style.background]="corA"></span>{{ nomeA() }}</span>
        <span class="flex items-center gap-1.5" role="listitem"><span class="size-2.5 rounded-sm" [style.background]="corB"></span>{{ nomeB() }}</span>
      </div>
      <button type="button" class="btn btn--ghost btn--sm" (click)="tabela.set(!tabela())">{{ tabela() ? 'Ver gráfico' : 'Ver tabela' }}</button>
    </div>

    @if (tabela()) {
      <div class="table-wrap mt-3">
        <table class="table">
          <thead><tr><th>Semana</th><th class="num">{{ nomeA() }}</th><th class="num">{{ nomeB() }}</th></tr></thead>
          <tbody>@for (p of pontos(); track p.rotulo) { <tr><td>{{ p.rotulo }}</td><td class="num">{{ p.a }}</td><td class="num">{{ p.b }}</td></tr> }</tbody>
        </table>
      </div>
    } @else {
      <div class="relative mt-3" (mouseleave)="ativo.set(-1)">
        <svg [attr.viewBox]="'0 0 ' + L + ' ' + A" class="h-56 w-full overflow-visible" role="img" [attr.aria-label]="titulo()">
          @for (g of grade(); track g) {
            <line [attr.x1]="ME" [attr.x2]="L" [attr.y1]="y(g)" [attr.y2]="y(g)" stroke="var(--color-ink-100)" stroke-width="1" />
            <text [attr.x]="ME - 8" [attr.y]="y(g) + 4" text-anchor="end" class="fill-ink-400 text-[11px]">{{ g }}</text>
          }
          @for (p of pontos(); track p.rotulo; let i = $index) {
            @if (ativo() === i) { <rect [attr.x]="xGrupo(i)" y="0" [attr.width]="banda()" [attr.height]="A - MB" fill="var(--color-ink-50)" /> }
            <path [attr.d]="barra(xGrupo(i) + banda() / 2 - largura() - 1, p.a)" [attr.fill]="corA" />
            <path [attr.d]="barra(xGrupo(i) + banda() / 2 + 1, p.b)" [attr.fill]="corB" />
            @if (i % passoRotulo() === 0) {
              <text [attr.x]="xGrupo(i) + banda() / 2" [attr.y]="A - MB + 16" text-anchor="middle" class="fill-ink-400 text-[11px]">{{ p.rotulo }}</text>
            }
            <rect [attr.x]="xGrupo(i)" y="0" [attr.width]="banda()" [attr.height]="A - MB" fill="transparent" (mouseenter)="ativo.set(i)" />
          }
          <line [attr.x1]="ME" [attr.x2]="L" [attr.y1]="A - MB" [attr.y2]="A - MB" stroke="var(--color-ink-200)" stroke-width="1" />
        </svg>
        @if (ativo() >= 0) {
          <div class="pointer-events-none absolute top-1 z-10 min-w-36 rounded-lg border border-ink-200 bg-white px-3 py-2 text-xs shadow-pop"
               [style.left.%]="posTooltip()">
            <p class="mb-1 font-semibold text-ink-900">Semana de {{ pontos()[ativo()].rotulo }}</p>
            <p class="flex items-center justify-between gap-4 text-ink-600"><span class="flex items-center gap-1.5"><span class="size-2 rounded-sm" [style.background]="corA"></span>{{ nomeA() }}</span><strong class="text-ink-900">{{ pontos()[ativo()].a }}</strong></p>
            <p class="flex items-center justify-between gap-4 text-ink-600"><span class="flex items-center gap-1.5"><span class="size-2 rounded-sm" [style.background]="corB"></span>{{ nomeB() }}</span><strong class="text-ink-900">{{ pontos()[ativo()].b }}</strong></p>
          </div>
        }
      </div>
    }
  `,
})
export class ColunasAgrupadas {
  readonly pontos = input.required<PontoColuna[]>();
  readonly nomeA = input('Série A');
  readonly nomeB = input('Série B');
  readonly titulo = input('');
  protected readonly corA = SERIE_1;
  protected readonly corB = SERIE_2;
  protected readonly L = 640;
  protected readonly A = 220;
  protected readonly ME = 32;
  protected readonly MB = 24;
  protected readonly ativo = signal(-1);
  protected readonly tabela = signal(false);

  /** Passo "redondo" do eixo (1, 2, 5, 10, 20, 50…) para no máximo 5 divisões. */
  private readonly passo = computed(() => {
    const m = Math.max(1, ...this.pontos().flatMap(p => [p.a, p.b]));
    const bruto = m / 5;
    const potencia = 10 ** Math.floor(Math.log10(Math.max(bruto, 1)));
    return [1, 2, 5, 10].map(f => f * potencia).find(p => p >= bruto) ?? 10 * potencia;
  });
  private readonly maximo = computed(() => {
    const m = Math.max(1, ...this.pontos().flatMap(p => [p.a, p.b]));
    return Math.ceil(m / this.passo()) * this.passo();
  });
  protected readonly grade = computed(() => {
    const g: number[] = [];
    for (let v = 0; v <= this.maximo(); v += this.passo()) g.push(v);
    return g;
  });
  protected readonly banda = computed(() => (this.L - this.ME) / Math.max(1, this.pontos().length));
  protected readonly largura = computed(() => Math.min(16, this.banda() / 2 - 6));
  protected readonly passoRotulo = computed(() => (this.pontos().length > 8 ? 2 : 1));
  protected readonly posTooltip = computed(() => {
    const x = this.xGrupo(this.ativo()) + this.banda() / 2;
    return Math.min(70, Math.max(0, (100 * x) / this.L - 10));
  });

  protected y(v: number): number {
    return (this.A - this.MB) * (1 - v / this.maximo());
  }

  protected xGrupo(i: number): number {
    return this.ME + i * this.banda();
  }

  /** Coluna com topo arredondado (4px) e base reta no eixo. */
  protected barra(x: number, v: number): string {
    if (!v) return '';
    const w = this.largura();
    const base = this.A - this.MB;
    const topo = this.y(v);
    const r = Math.min(4, (base - topo) / 2, w / 2);
    return `M${x},${base} V${topo + r} Q${x},${topo} ${x + r},${topo} H${x + w - r} Q${x + w},${topo} ${x + w},${topo + r} V${base} Z`;
  }
}
