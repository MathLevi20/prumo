import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';

import { PendenciaResumo } from '../../core/models';
import { Icon } from '../../shared/icon.component';
import { PrazoPipe, StatusBadge, tomPrazo } from '../../shared/ui';

/** Linha de pendência usada em listas (painel, resumo, responsáveis). */
@Component({
  selector: 'p-pendencia-item',
  imports: [Icon, PrazoPipe, StatusBadge],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" class="linha item" (click)="abrir.emit(p().id)">
      <span class="marcador" [class]="'marcador marcador--' + (p().impeditiva ? 'risk' : tom())" aria-hidden="true"></span>
      <span class="linha__main">
        <span class="row-wrap">
          <span class="linha__title">{{ p().titulo }}</span>
          @if (p().impeditiva) { <span class="badge badge--risk badge--plain"><p-icon name="impedimento" [size]="12" /> Impede o avanço</span> }
          @if (mostrarSituacao() && p().situacao !== 'aberta') { <p-status tipo="pendencia" [valor]="p().situacao" /> }
        </span>
        <span class="linha__meta">
          @if (mostrarEmpreendimento()) { <span class="meta-item"><p-icon name="predio" [size]="13" />{{ p().empreendimento.nome }}</span> }
          @if (p().etapa) { <span class="meta-item"><span class="tag">{{ p().etapa!.codigo }}</span></span> }
          <span class="meta-item" [class.text-warn]="!p().responsavel">
            <p-icon name="pessoa" [size]="13" />{{ p().responsavel || 'Sem responsável' }}
          </span>
          <span class="meta-item" title="Fundamento"><p-icon name="clipe" [size]="13" />{{ p().fundamento }}</span>
        </span>
        <span class="proxima"><p-icon name="seta-direita" [size]="13" />{{ p().proxima_providencia }}</span>
      </span>
      <span class="linha__aside">
        <span class="prazo" [class]="'prazo prazo--' + tom()">
          <p-icon name="relogio" [size]="13" /> {{ p().prazo | prazo }}
        </span>
      </span>
    </button>
  `,
  styles: `
    .item { align-items: flex-start; position: relative; }
    .marcador { width: 3px; align-self: stretch; border-radius: 3px; background: var(--line-200); flex: none; }
    .marcador--risk { background: var(--risk-700); }
    .marcador--warn { background: var(--brass-600); }
    .proxima { display: flex; gap: 6px; align-items: center; margin-top: 6px; font-size: var(--text-sm); color: var(--ink-700); }
    .proxima p-icon { color: var(--brand-500); }
    .prazo { display: inline-flex; align-items: center; gap: 5px; font-size: var(--text-sm); font-weight: 560; color: var(--ink-500); white-space: nowrap; }
    .prazo--risk { color: var(--risk-700); }
    .prazo--warn { color: var(--warn-700); }
    @media (max-width: 640px) { .linha__aside { display: none; } }
  `,
})
export class PendenciaItem {
  readonly p = input.required<PendenciaResumo>();
  readonly mostrarEmpreendimento = input(true);
  readonly mostrarSituacao = input(true);
  readonly abrir = output<number>();
  protected readonly tom = computed(() => tomPrazo(this.p().prazo));
}
