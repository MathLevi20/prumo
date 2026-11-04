import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

import { ACOES_HISTORICO } from '../../../core/labels';
import { PainelConformidade } from '../../../shared/conformidade.component';
import { Icon } from '../../../shared/icon.component';
import { DataBrPipe, EmptyState, PrazoPipe, RelativoPipe, StatusBadge, tomPrazo } from '../../../shared/ui';
import { PendenciaDetalhe } from '../../pendencias/pendencia-detalhe.component';
import { PendenciaItem } from '../../pendencias/pendencia-item.component';
import { EmpreendimentoAtual } from '../empreendimento.store';

@Component({
  selector: 'p-aba-resumo',
  imports: [RouterLink, PainelConformidade, Icon, StatusBadge, EmptyState, PrazoPipe, DataBrPipe, RelativoPipe, PendenciaItem, PendenciaDetalhe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './resumo.component.html',
  styleUrl: './resumo.component.scss',
})
export class AbaResumo {
  protected readonly atual = inject(EmpreendimentoAtual);
  protected readonly pendenciaAberta = signal<number | null>(null);
  protected readonly versao = signal(0);
  protected readonly acoes: Record<string, string | undefined> = ACOES_HISTORICO;

  protected readonly semImpedimentos = computed(() => {
    const i = this.atual.resumo()?.impedimentos;
    return !!i && !i.pendencias.length && !i.etapas_em_exigencia.length && !i.etapas_para_revisar.length;
  });

  protected tom(prazo: string | null): string {
    return tomPrazo(prazo);
  }
}
