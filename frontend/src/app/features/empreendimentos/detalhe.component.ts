import { ChangeDetectionStrategy, Component, ElementRef, computed, effect, inject, input, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

import { Api, lerErro } from '../../core/api.service';
import { Auth } from '../../core/auth.service';
import { GrupoResponsavel } from '../../core/models';
import { Toasts } from '../../core/toast.service';
import { Icon } from '../../shared/icon.component';
import { EmptyState, Modal, MoedaPipe, StatusBadge } from '../../shared/ui';
import { EmpreendimentoAtual } from './empreendimento.store';

@Component({
  selector: 'p-detalhe-empreendimento',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, FormsModule, Icon, StatusBadge, Modal, EmptyState, MoedaPipe],
  providers: [EmpreendimentoAtual],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '(document:click)': 'cliqueFora($event)' },
  templateUrl: './detalhe.component.html',
})
export class DetalheEmpreendimento {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  protected readonly auth = inject(Auth);
  protected readonly atual = inject(EmpreendimentoAtual);

  readonly id = input.required<string>();

  protected readonly menuAberto = signal(false);
  private readonly areaMenu = viewChild<ElementRef<HTMLElement>>('areaMenu');

  // Resumo para reunião
  protected readonly reuniaoAberta = signal(false);
  protected readonly textoReuniao = signal('');
  protected desdeReuniao = '';

  // WhatsApp
  protected readonly zapAberto = signal(false);
  protected readonly grupos = signal<GrupoResponsavel[]>([]);
  protected readonly zapChave = signal('');
  protected readonly zapTexto = signal('');
  protected readonly zapTelefone = signal('');

  protected readonly abas = computed(() => {
    const r = this.atual.resumo();
    const abertas = r ? r.quem_age.reduce((n, g) => n + g.pendencias.length, 0) : null;
    const imp = r?.impedimentos.pendencias.length ?? 0;
    return [
      { rota: 'resumo', rotulo: 'Resumo', icone: 'painel' },
      { rota: 'jornada', rotulo: 'Jornada', icone: 'ramo' },
      { rota: 'documentos', rotulo: 'Documentos', icone: 'arquivo' },
      { rota: 'pendencias', rotulo: 'Pendências', icone: 'tarefas', count: abertas, risco: imp > 0 },
      { rota: 'protocolos', rotulo: 'Protocolos', icone: 'carimbo' },
      { rota: 'reunioes', rotulo: 'Reuniões', icone: 'reuniao' },
      { rota: 'participantes', rotulo: 'Participantes', icone: 'pessoas' },
      { rota: 'unidades', rotulo: 'Terreno e unidades', icone: 'terreno' },
      { rota: 'historico', rotulo: 'Histórico', icone: 'historico' },
    ];
  });

  constructor() {
    effect(() => this.atual.abrir(Number(this.id())));
  }

  protected cliqueFora(ev: MouseEvent): void {
    if (this.menuAberto() && !this.areaMenu()?.nativeElement.contains(ev.target as Node)) this.menuAberto.set(false);
  }

  protected corFase(estado: string, atual: boolean): string {
    const base: Record<string, string> = {
      concluida: 'bg-emerald-600',
      em_andamento: 'bg-[linear-gradient(90deg,var(--color-brand-500)_50%,var(--color-brand-100)_50%)]',
      em_exigencia: 'bg-red-600',
      nao_se_aplica: 'bg-[repeating-linear-gradient(135deg,var(--color-ink-200)_0_4px,var(--color-ink-50)_4px_8px)]',
      nao_iniciada: 'bg-ink-200',
    };
    return (base[estado] ?? 'bg-ink-200') + (atual ? ' ring-2 ring-brand-500 ring-offset-2' : '');
  }

  protected exportarJson(): string {
    return this.api.url(`/empreendimentos/${this.id()}/exportar`);
  }

  // ----- Resumo para reunião -----
  protected abrirReuniao(): void {
    this.reuniaoAberta.set(true);
    this.gerarResumo();
  }

  protected gerarResumo(): void {
    this.textoReuniao.set('');
    this.api.get<{ texto: string; desde: string }>(`/empreendimentos/${this.id()}/resumo-reuniao`, { desde: this.desdeReuniao }).subscribe({
      next: r => {
        this.textoReuniao.set(r.texto);
        if (!this.desdeReuniao) this.desdeReuniao = r.desde.slice(0, 10);
      },
      error: e => this.toasts.erro(lerErro(e).mensagem),
    });
  }

  // ----- WhatsApp -----
  protected abrirZap(): void {
    this.zapAberto.set(true);
    this.zapTexto.set('');
    this.api.get<GrupoResponsavel[]>('/responsaveis', { empreendimento: this.id() }).subscribe(g => {
      this.grupos.set(g);
      const primeiro = g.find(x => x.chave !== 'sem') ?? g[0];
      if (primeiro) this.escolherZap(primeiro.chave);
    });
  }

  protected escolherZap(chave: string): void {
    this.zapChave.set(chave);
    this.zapTexto.set('');
    this.api.get<{ texto: string; telefone: string }>('/whatsapp', { responsavel: chave, empreendimento: this.id() }).subscribe({
      next: r => { this.zapTexto.set(r.texto); this.zapTelefone.set(r.telefone); },
      error: e => this.toasts.erro(lerErro(e).mensagem),
    });
  }

  protected linkZap(): string {
    const tel = this.zapTelefone();
    const texto = encodeURIComponent(this.zapTexto());
    return tel ? `https://wa.me/${tel}?text=${texto}` : `https://wa.me/?text=${texto}`;
  }

  protected async copiar(texto: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(texto);
      this.toasts.ok('Texto copiado. Revise antes de enviar.');
    } catch {
      this.toasts.erro('Não foi possível copiar automaticamente. Selecione o texto e copie.');
    }
  }
}
