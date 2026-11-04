import { ChangeDetectionStrategy, Component, computed, effect, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { Api, lerErro } from '../../core/api.service';
import { Auth } from '../../core/auth.service';
import { Pendencia } from '../../core/models';
import { Toasts } from '../../core/toast.service';
import { Icon } from '../../shared/icon.component';
import { DataBrPipe, Modal, PrazoPipe, StatusBadge, tomPrazo } from '../../shared/ui';
import { PendenciaForm } from './pendencia-form.component';

type Acao = '' | 'evidencia' | 'concluir' | 'cancelar' | 'reabrir';

/** Painel lateral de uma pendência: dados, evidências e ciclo de vida (cap. 9.1). */
@Component({
  selector: 'p-pendencia-detalhe',
  imports: [FormsModule, Modal, Icon, StatusBadge, DataBrPipe, PrazoPipe, RouterLink, PendenciaForm],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './pendencia-detalhe.component.html',
  styleUrl: './pendencia-detalhe.component.scss',
})
export class PendenciaDetalhe {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  protected readonly auth = inject(Auth);

  readonly id = input<number | null>(null);
  readonly podeRegistrar = input(true);
  readonly fechar = output<void>();
  readonly alterada = output<void>();

  protected readonly p = signal<Pendencia | null>(null);
  protected readonly carregando = signal(false);
  protected readonly acao = signal<Acao>('');
  protected readonly enviando = signal(false);
  protected readonly erro = signal('');
  protected readonly editando = signal(false);

  protected texto = '';
  protected arquivo: File | null = null;

  protected readonly aberta = computed(() => ['aberta', 'em_andamento', 'aguardando'].includes(this.p()?.situacao ?? ''));
  protected readonly tom = computed(() => tomPrazo(this.p()?.prazo, this.aberta()));

  constructor() {
    effect(() => {
      const id = this.id();
      this.acao.set('');
      this.p.set(null);
      if (id) this.carregar(id);
    });
  }

  private carregar(id: number): void {
    this.carregando.set(true);
    this.api.get<Pendencia>(`/pendencias/${id}`).subscribe({
      next: p => { this.p.set(p); this.carregando.set(false); },
      error: e => { this.carregando.set(false); this.toasts.erro(lerErro(e).mensagem); this.fechar.emit(); },
    });
  }

  protected iniciar(acao: Acao): void {
    this.acao.set(acao);
    this.texto = '';
    this.arquivo = null;
    this.erro.set('');
  }

  protected selecionarArquivo(ev: Event): void {
    this.arquivo = (ev.target as HTMLInputElement).files?.[0] ?? null;
  }

  protected mudarSituacao(situacao: string): void {
    this.executar(this.api.post<Pendencia>(`/pendencias/${this.p()!.id}/situacao`, { situacao }), 'Situação atualizada.');
  }

  protected confirmar(): void {
    const id = this.p()!.id;
    switch (this.acao()) {
      case 'evidencia':
        this.executar(this.api.upload<Pendencia>(`/pendencias/${id}/evidencias`, { descricao: this.texto, arquivo: this.arquivo }), 'Evidência registrada.');
        break;
      case 'concluir':
        this.executar(this.api.post<Pendencia>(`/pendencias/${id}/concluir`, { como_atendida: this.texto }), 'Pendência concluída.');
        break;
      case 'cancelar':
        this.executar(this.api.post<Pendencia>(`/pendencias/${id}/cancelar`, { motivo: this.texto }), 'Pendência cancelada.');
        break;
      case 'reabrir':
        this.executar(this.api.post<Pendencia>(`/pendencias/${id}/reabrir`, { motivo: this.texto }), 'Pendência reaberta.');
        break;
    }
  }

  protected download(evidenciaId: number): string {
    return this.api.url(`/evidencias/${evidenciaId}/arquivo`);
  }

  protected aposEditar(): void {
    this.editando.set(false);
    this.carregar(this.p()!.id);
    this.alterada.emit();
  }

  private executar(req: ReturnType<Api['post']>, sucesso: string): void {
    this.enviando.set(true);
    this.erro.set('');
    req.subscribe({
      next: p => {
        this.p.set(p as Pendencia);
        this.enviando.set(false);
        this.acao.set('');
        this.toasts.ok(sucesso);
        this.alterada.emit();
      },
      error: e => {
        this.enviando.set(false);
        this.erro.set(lerErro(e).mensagem);
      },
    });
  }
}
