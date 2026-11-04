import { ChangeDetectionStrategy, Component, computed, effect, inject, input, signal } from '@angular/core';
import { Router } from '@angular/router';

import { Api } from '../core/api.service';
import { AlertaConformidade, Conformidade, FaixaConformidade } from '../core/models';
import { Icon } from './icon.component';
import { RelativoPipe } from './ui';

const FAIXA: Record<FaixaConformidade, { rotulo: string; cor: string; texto: string; fundo: string }> = {
  boa: { rotulo: 'Em conformidade', cor: '#047857', texto: 'text-emerald-700', fundo: 'bg-emerald-50' },
  atencao: { rotulo: 'Pede atenção', cor: '#c8892b', texto: 'text-amber-700', fundo: 'bg-amber-50' },
  critica: { rotulo: 'Crítico', cor: '#b91c1c', texto: 'text-red-700', fundo: 'bg-red-50' },
};

/** Anel compacto com a nota de conformidade (0–100). Cor sempre acompanhada do número e do rótulo. */
@Component({
  selector: 'p-nota',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <span class="inline-flex items-center gap-2" [attr.title]="info().rotulo + ': ' + nota() + '/100'">
      <svg [attr.width]="tamanho()" [attr.height]="tamanho()" viewBox="0 0 36 36" class="-rotate-90" aria-hidden="true">
        <circle cx="18" cy="18" r="15" fill="none" stroke="var(--color-ink-100)" stroke-width="4" />
        <circle cx="18" cy="18" r="15" fill="none" [attr.stroke]="info().cor" stroke-width="4" stroke-linecap="round"
                [attr.stroke-dasharray]="(94.25 * nota()) / 100 + ' 94.25'" />
      </svg>
      <span class="leading-tight">
        <span class="block text-sm font-bold tabular-nums text-ink-900">{{ nota() }}</span>
        @if (comRotulo()) { <span class="block text-[11px]" [class]="info().texto">{{ info().rotulo }}</span> }
      </span>
    </span>
  `,
})
export class NotaConformidade {
  readonly nota = input.required<number>();
  readonly faixa = input.required<FaixaConformidade>();
  readonly tamanho = input(30);
  readonly comRotulo = input(false);
  protected readonly info = computed(() => FAIXA[this.faixa()]);
}

/** Painel de verificação automática de regras (rule-checking) de um empreendimento. */
@Component({
  selector: 'p-conformidade',
  imports: [Icon, RelativoPipe, NotaConformidade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="card overflow-hidden">
      <div class="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5">
        <div class="flex min-w-0 flex-1 items-center gap-3.5">
          @if (dados(); as d) {
            <p-nota [nota]="d.nota" [faixa]="d.faixa" [tamanho]="38" />
          } @else {
            <span class="grid size-9 place-items-center rounded-xl bg-brand-50 text-brand-600"><p-icon name="raio" [size]="18" /></span>
          }
          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-2">
              <h2 class="text-sm font-bold text-ink-900">Conformidade e regras</h2>
              @if (dados(); as d) {
                <span class="badge badge--plain" [class]="info().fundo + ' ' + info().texto">{{ info().rotulo }}</span>
                <span class="hidden text-xs text-ink-400 md:inline">· verificado {{ d.verificado_em | relativo }}</span>
              }
            </div>
            <p class="mt-0.5 truncate text-xs text-ink-500">
              @if (dados(); as d) {
                @if (d.alertas.length) {
                  {{ d.alertas.length }} ponto(s) de atenção na sequência legal, prazos, validades ou responsáveis.
                } @else {
                  Nenhuma regra violada. Sequência legal, prazos e responsáveis em dia.
                }
              } @else {
                Verificando consistência da jornada…
              }
            </p>
          </div>
        </div>

        @if (dados(); as d) {
          <div class="flex flex-wrap items-center gap-2">
            @if (d.contagem.alta) { <span class="badge badge--risk">{{ d.contagem.alta }} alta</span> }
            @if (d.contagem.media) { <span class="badge badge--warn">{{ d.contagem.media }} média</span> }
            @if (d.contagem.baixa) { <span class="badge">{{ d.contagem.baixa }} baixa</span> }
            @if (d.alertas.length) {
              <button type="button" class="btn btn--sm btn--ghost" (click)="expandido.set(!expandido())" [attr.aria-expanded]="expandido()">
                {{ expandido() ? 'Ocultar alertas' : 'Ver alertas (' + d.alertas.length + ')' }}
                <p-icon [name]="expandido() ? 'chevron-baixo' : 'chevron-direita'" [size]="14" />
              </button>
            }
          </div>
        }
      </div>

      @if (dados(); as d) {
        @if (expandido() && d.alertas.length) {
          <ul class="divide-y divide-ink-100 border-t border-ink-100">
            @for (a of d.alertas; track $index) {
              <li>
                <button type="button" (click)="ir(a)" class="flex w-full items-start gap-3 px-5 py-3 text-left transition hover:bg-surface-2">
                  <span class="mt-0.5 grid size-6 flex-none place-items-center rounded-md" [class]="icone(a).classe">
                    <p-icon [name]="icone(a).nome" [size]="14" />
                  </span>
                  <span class="min-w-0 flex-1">
                    <span class="flex flex-wrap items-center gap-x-2 gap-y-1">
                      <span class="font-medium text-ink-900">{{ a.titulo }}</span>
                      <span class="tag">{{ a.regra }}</span>
                    </span>
                    @if (a.detalhe) { <span class="mt-0.5 block text-[0.8125rem] text-ink-600">{{ a.detalhe }}</span> }
                    <span class="mt-0.5 block text-xs text-ink-400">{{ a.fonte }}</span>
                  </span>
                  <p-icon name="chevron-direita" [size]="16" class="mt-1 text-ink-300" />
                </button>
              </li>
            }
          </ul>
        }
      }
    </section>
  `,
})
export class PainelConformidade {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  readonly empreendimento = input.required<number>();
  readonly versao = input(0);
  protected readonly dados = signal<Conformidade | null>(null);
  protected readonly expandido = signal(false);
  protected readonly info = computed(() => FAIXA[this.dados()?.faixa ?? 'boa']);

  constructor() {
    effect(() => {
      this.versao();
      this.api.get<Conformidade>(`/empreendimentos/${this.empreendimento()}/conformidade`).subscribe(d => this.dados.set(d));
    });
  }

  protected icone(a: AlertaConformidade): { nome: string; classe: string } {
    if (a.severidade === 'alta') return { nome: 'alerta', classe: 'bg-red-50 text-red-700' };
    if (a.severidade === 'media') return { nome: 'alerta-circulo', classe: 'bg-amber-50 text-amber-700' };
    return { nome: 'info', classe: 'bg-ink-100 text-ink-500' };
  }

  protected ir(a: AlertaConformidade): void {
    const extras = a.aba === 'jornada' && a.ref ? { queryParams: { etapa: a.ref } } : {};
    this.router.navigate(['/empreendimentos', this.empreendimento(), a.aba], extras);
  }
}
