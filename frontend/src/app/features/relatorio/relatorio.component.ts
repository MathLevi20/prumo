import { ChangeDetectionStrategy, Component, effect, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

import { Api } from '../../core/api.service';
import { Auth } from '../../core/auth.service';
import { RelatorioAndamento } from '../../core/models';
import { Icon } from '../../shared/icon.component';
import { DataBrPipe, PrazoPipe, StatusBadge } from '../../shared/ui';

@Component({
  selector: 'p-relatorio',
  imports: [RouterLink, Icon, DataBrPipe, PrazoPipe, StatusBadge],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './relatorio.component.html',
  styleUrl: './relatorio.component.scss',
})
export class Relatorio {
  private readonly api = inject(Api);
  protected readonly auth = inject(Auth);
  readonly id = input.required<string>();
  protected readonly r = signal<RelatorioAndamento | null>(null);
  protected readonly erro = signal(false);

  constructor() {
    effect(() => {
      this.api.get<RelatorioAndamento>(`/empreendimentos/${this.id()}/relatorio`).subscribe({
        next: r => this.r.set(r),
        error: () => this.erro.set(true),
      });
    });
  }

  protected imprimir(): void {
    window.print();
  }
}
