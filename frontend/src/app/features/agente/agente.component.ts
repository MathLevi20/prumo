import { ChangeDetectionStrategy, Component, ElementRef, computed, inject, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';

import { Api, lerErro } from '../../core/api.service';
import { Auth } from '../../core/auth.service';
import {
  CartaoAgente,
  EditalValidacao,
  MensagemAgente,
  NotificacaoAgente,
  ProcessoAgente,
  VisaoAgente,
} from '../../core/models';
import { Toasts } from '../../core/toast.service';
import { Icon } from '../../shared/icon.component';
import { DataBrPipe, EmptyState, ProgressBar, RelativoPipe } from '../../shared/ui';

@Component({
  selector: 'p-agente',
  imports: [FormsModule, RouterLink, Icon, EmptyState, ProgressBar, DataBrPipe, RelativoPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './agente.component.html',
  styleUrl: './agente.component.scss',
})
export class AgentePage {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly toasts = inject(Toasts);
  protected readonly auth = inject(Auth);

  protected readonly visao = signal<VisaoAgente | null>(null);
  protected readonly conversa = signal<MensagemAgente[]>([]);
  protected readonly carregando = signal(true);
  protected readonly verificando = signal(false);
  protected readonly enviando = signal(false);
  protected readonly texto = signal('');
  protected readonly edital = signal<EditalValidacao | null>(null);
  protected readonly editalProcesso = signal<number | null>(null);
  protected readonly validandoEdital = signal(false);
  protected readonly abaInferior = signal<'quadrante' | 'processos' | 'achados'>('quadrante');

  private readonly corpoChat = viewChild<ElementRef<HTMLElement>>('corpoChat');

  protected readonly primeiroNome = computed(() => this.auth.usuario()?.nome.split(' ')[0] ?? '');
  protected readonly sugestoes = computed(() => this.visao()?.sugestoes ?? []);
  protected readonly processos = computed(() => this.visao()?.processos ?? []);
  protected readonly notificacoes = computed(() => this.visao()?.notificacoes.itens ?? []);
  protected readonly naoLidas = computed(() => this.visao()?.notificacoes.nao_lidas ?? 0);
  protected readonly documentos = computed(() => this.visao()?.documentos ?? []);

  constructor() {
    this.carregar();
  }

  protected carregar(): void {
    forkJoin({
      visao: this.api.get<VisaoAgente>('/agente/visao'),
      conversa: this.api.get<{ mensagens: MensagemAgente[] }>('/agente/conversa'),
    }).subscribe({
      next: ({ visao, conversa }) => {
        this.visao.set(visao);
        this.conversa.set(conversa.mensagens);
        const primeiroId = visao.processos[0]?.id ?? null;
        this.editalProcesso.set(primeiroId);
        if (primeiroId) this.validarEdital();
        this.carregando.set(false);
        this.rolarChat();
      },
      error: () => this.carregando.set(false),
    });
  }

  private carregarVisao(): void {
    this.api.get<VisaoAgente>('/agente/visao').subscribe({ next: v => this.visao.set(v), error: () => undefined });
  }

  protected verificar(): void {
    if (this.verificando()) return;
    this.verificando.set(true);
    this.api.post<VisaoAgente>('/agente/verificar', {}).subscribe({
      next: v => {
        this.visao.set(v);
        this.verificando.set(false);
        this.toasts.ok(
          `Verificação concluída: ${v.resumo.achados} achado(s) e ${v.notificacoes_criadas ?? 0} notificação(ões) nova(s).`,
        );
      },
      error: erro => {
        this.verificando.set(false);
        this.toasts.erro(lerErro(erro).mensagem);
      },
    });
  }

  protected enviar(): void {
    const texto = this.texto().trim();
    if (!texto || this.enviando()) return;
    const provisoria: MensagemAgente = {
      id: Date.now(),
      papel: 'usuario',
      conteudo: texto,
      dados: null,
      criada_em: new Date().toISOString(),
    };
    this.conversa.update(lista => [...lista, provisoria]);
    this.texto.set('');
    this.enviando.set(true);
    this.rolarChat();

    this.api.post<MensagemAgente>('/agente/chat', { mensagem: texto }).subscribe({
      next: mensagem => {
        this.conversa.update(lista => [...lista, mensagem]);
        this.enviando.set(false);
        this.rolarChat();
        this.carregarVisao();
      },
      error: erro => {
        this.enviando.set(false);
        this.toasts.erro(lerErro(erro).mensagem);
      },
    });
  }

  protected usarSugestao(texto: string): void {
    this.texto.set(texto);
    this.enviar();
  }

  protected enviarComEnter(evento: Event): void {
    const ev = evento as KeyboardEvent;
    if (ev.key === 'Enter' && !ev.shiftKey) {
      ev.preventDefault();
      this.enviar();
    }
  }

  protected abrirProcesso(id: number): void {
    this.router.navigate(['/empreendimentos', id]);
  }

  protected abrirNotificacao(n: NotificacaoAgente): void {
    this.api.post(`/agente/notificacoes/${n.id}/ler`, {}).subscribe({
      next: () => {
        this.marcarLocal(n.id);
        this.router.navigateByUrl(n.link || '/agente');
      },
      error: () => this.router.navigateByUrl(n.link || '/agente'),
    });
  }

  protected marcarTodas(): void {
    this.api.post('/agente/notificacoes/ler', {}).subscribe({
      next: () => {
        this.visao.update(v => v ? {
          ...v,
          notificacoes: { ...v.notificacoes, nao_lidas: 0, itens: v.notificacoes.itens.map(i => ({ ...i, lida: true })) },
          resumo: { ...v.resumo, notificacoes_nao_lidas: 0 },
        } : v);
      },
      error: erro => this.toasts.erro(lerErro(erro).mensagem),
    });
  }

  private marcarLocal(id: number): void {
    this.visao.update(v => {
      if (!v) return v;
      const alvo = v.notificacoes.itens.find(i => i.id === id);
      if (!alvo || alvo.lida) return v;
      return {
        ...v,
        notificacoes: {
          ...v.notificacoes,
          nao_lidas: Math.max(0, v.notificacoes.nao_lidas - 1),
          itens: v.notificacoes.itens.map(i => (i.id === id ? { ...i, lida: true } : i)),
        },
        resumo: { ...v.resumo, notificacoes_nao_lidas: Math.max(0, v.resumo.notificacoes_nao_lidas - 1) },
      };
    });
  }

  protected validarEdital(): void {
    const id = this.editalProcesso();
    if (!id || this.validandoEdital()) return;
    this.validandoEdital.set(true);
    this.api.get<EditalValidacao>('/agente/edital', { empreendimento: id }).subscribe({
      next: edital => {
        this.edital.set(edital);
        this.validandoEdital.set(false);
      },
      error: erro => {
        this.validandoEdital.set(false);
        this.toasts.erro(lerErro(erro).mensagem);
      },
    });
  }

  protected urlPacoteEdital(): string {
    const id = this.editalProcesso();
    return id ? this.api.url(`/empreendimentos/${id}/pacote-dossie?escopo=habilitacao`) : '#';
  }

  protected gerarDeclaracaoNoAgente(tipo: string): void {
    const id = this.editalProcesso();
    if (!id) return;
    this.validandoEdital.set(true);
    this.api.post<EditalValidacao>(`/empreendimentos/${id}/declaracao-edital`, { tipo }).subscribe({
      next: edital => {
        this.edital.set(edital);
        this.validandoEdital.set(false);
        this.toasts.ok('Declaração gerada em PDF, assinada com SHA-256 e conferida.');
      },
      error: erro => {
        this.validandoEdital.set(false);
        this.toasts.erro(lerErro(erro).mensagem);
      },
    });
  }

  protected statusClasse(status: string): string {
    return status === 'critico' ? 'badge--risk' : status === 'atencao' ? 'badge--warn' : 'badge--ok';
  }

  protected gravidadeClasse(gravidade: string): string {
    return gravidade === 'critica' || gravidade === 'alta' ? 'badge--risk'
      : gravidade === 'media' ? 'badge--warn' : 'badge--info';
  }

  protected quadranteClasse(chave: string): string {
    return chave === 'agir' ? 'risk' : chave === 'planejar' ? 'warn' : chave === 'resolver' ? 'info' : 'ok';
  }

  protected corStatus(status: string): string {
    return status === 'critico' ? 'risk' : status === 'atencao' ? 'warn' : 'ok';
  }

  protected posX(p: ProcessoAgente): number {
    return Math.min(90, Math.max(10, p.urgencia));
  }

  protected posY(p: ProcessoAgente): number {
    return Math.min(80, Math.max(20, 100 - p.impacto));
  }

  protected cartoes(m: MensagemAgente): CartaoAgente[] {
    return m.dados?.cartoes ?? [];
  }

  /** Remove os marcadores de negrito do texto do agente (o balão é texto puro). */
  protected formatar(texto: string): string {
    return (texto ?? '').replace(/\*\*(.+?)\*\*/g, '$1').replace(/\*\*/g, '');
  }

  protected hora(valor: string): string {
    return new Date(valor).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  }

  protected abrirLink(link: string): void {
    this.router.navigateByUrl(link || '/agente');
  }

  protected rotuloDias(dias: number | null): string {
    if (dias === null) return 'sem prazo';
    if (dias < 0) return `${-dias}d em atraso`;
    if (dias === 0) return 'hoje';
    return `em ${dias}d`;
  }

  private rolarChat(): void {
    setTimeout(() => {
      const el = this.corpoChat()?.nativeElement;
      if (el) el.scrollTop = el.scrollHeight;
    });
  }
}
