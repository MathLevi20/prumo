import { ChangeDetectionStrategy, Component, DestroyRef, ElementRef, computed, inject, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { filter } from 'rxjs';

import { Api } from '../core/api.service';
import { Auth } from '../core/auth.service';
import { Aviso, Avisos, Empreendimento, NotificacoesAgente } from '../core/models';
import { Theme } from '../core/theme.service';
import { Icon } from '../shared/icon.component';

interface ItemMenu { rota: string; rotulo: string; icone: string; }
interface GrupoMenu { titulo: string; itens: ItemMenu[]; }

const CHAVE_RECOLHIDO = 'prumo.menu.recolhido';

@Component({
  selector: 'p-shell',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, Icon, FormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '(document:keydown)': 'atalho($event)', '(document:click)': 'cliqueFora($event)' },
  templateUrl: './shell.component.html',
})
export class Shell {
  protected readonly auth = inject(Auth);
  protected readonly tema = inject(Theme);
  private readonly api = inject(Api);
  private readonly router = inject(Router);

  protected readonly menuAberto = signal(false);
  protected readonly recolhido = signal(this.lerPreferencia());
  protected readonly rotaAtual = signal(this.router.url);
  protected readonly usuarioAberto = signal(false);
  protected readonly avisosAbertos = signal(false);
  protected readonly buscaAberta = signal(false);
  protected readonly termo = signal('');
  protected readonly empreendimentos = signal<Empreendimento[]>([]);
  protected readonly indice = signal(0);
  protected readonly avisos = signal<Avisos | null>(null);
  protected readonly agenteNaoLidas = signal(0);

  private readonly campoBusca = viewChild<ElementRef<HTMLInputElement>>('campoBusca');
  private readonly areaUsuario = viewChild<ElementRef<HTMLElement>>('areaUsuario');
  private readonly areaAvisos = viewChild<ElementRef<HTMLElement>>('areaAvisos');
  private readonly areaBusca = viewChild<ElementRef<HTMLElement>>('areaBusca');

  protected readonly iniciais = computed(() =>
    (this.auth.usuario()?.nome ?? '?').split(' ').filter(Boolean).slice(0, 2).map(p => p[0]).join('').toUpperCase(),
  );

  protected readonly hoje = new Date()
    .toLocaleDateString('pt-BR', { weekday: 'long', day: 'numeric', month: 'long' })
    .replace(/^./, c => c.toUpperCase());

  protected readonly grupos = computed<GrupoMenu[]>(() => {
    const g: GrupoMenu[] = [
      {
        titulo: 'Acompanhamento',
        itens: [
          { rota: '/painel', rotulo: 'Visão geral', icone: 'painel' },
          { rota: '/agente', rotulo: 'Agente Prumo', icone: 'raio' },
          { rota: '/empreendimentos', rotulo: 'Empreendimentos', icone: 'predio' },
          { rota: '/prazos', rotulo: 'Prazos', icone: 'calendario' },
          { rota: '/responsaveis', rotulo: 'Por responsável', icone: 'pessoas' },
        ],
      },
    ];
    if (this.auth.interno()) {
      g.push(
        {
          titulo: 'Inteligência',
          itens: [
            { rota: '/analise', rotulo: 'Análise da carteira', icone: 'barras' },
            { rota: '/indicadores', rotulo: 'Indicadores do piloto', icone: 'grafico' },
          ],
        },
        {
          titulo: 'Cadastros',
          itens: [
            { rota: '/empresas', rotulo: 'Empresas', icone: 'maleta' },
            { rota: '/pessoas', rotulo: 'Pessoas', icone: 'pessoa' },
          ],
        },
        {
          titulo: 'Governança',
          itens: [
            { rota: '/historico', rotulo: 'Trilha de auditoria', icone: 'historico' },
            ...(this.auth.administrador() ? [{ rota: '/configuracoes', rotulo: 'Configurações', icone: 'config' }] : []),
          ],
        },
      );
    }
    return g;
  });

  protected readonly secao = computed(() => {
    const url = this.rotaAtual();
    if (url.startsWith('/conta')) return 'Segurança da conta';
    let melhor = 'Visão geral';
    let tamanho = -1;
    for (const g of this.grupos()) {
      for (const item of g.itens) {
        if (url.startsWith(item.rota) && item.rota.length > tamanho) {
          melhor = item.rotulo;
          tamanho = item.rota.length;
        }
      }
    }
    return melhor;
  });

  protected readonly resultados = computed(() => {
    const t = this.normalizar(this.termo());
    const lista = this.empreendimentos();
    return (t ? lista.filter(e => this.normalizar(`${e.nome} ${e.empresa_nome} ${e.municipio}`).includes(t)) : lista).slice(0, 8);
  });

  constructor() {
    this.router.events.pipe(filter(e => e instanceof NavigationEnd)).subscribe(e => {
      this.rotaAtual.set((e as NavigationEnd).urlAfterRedirects);
      this.menuAberto.set(false);
      this.usuarioAberto.set(false);
      this.avisosAbertos.set(false);
      this.fecharBusca();
      this.carregarNotificacoesAgente();
    });
    this.carregarAvisos();
    this.carregarNotificacoesAgente();
    const intervalo = setInterval(() => {
      this.carregarAvisos();
      this.carregarNotificacoesAgente();
    }, 120_000);
    inject(DestroyRef).onDestroy(() => clearInterval(intervalo));
  }

  private lerPreferencia(): boolean {
    try { return localStorage.getItem(CHAVE_RECOLHIDO) === '1'; } catch { return false; }
  }

  protected alternarRecolhido(): void {
    this.recolhido.update(v => !v);
    try { localStorage.setItem(CHAVE_RECOLHIDO, this.recolhido() ? '1' : '0'); } catch { /* sem armazenamento */ }
  }

  protected carregarAvisos(): void {
    this.api.get<Avisos>('/avisos').subscribe({ next: a => this.avisos.set(a), error: () => undefined });
  }

  private carregarNotificacoesAgente(): void {
    this.api.get<NotificacoesAgente>('/agente/notificacoes').subscribe({
      next: n => this.agenteNaoLidas.set(n.nao_lidas),
      error: () => undefined,
    });
  }

  protected abrirAviso(a: Aviso): void {
    const aba = a.tipo === 'etapa' || a.tipo === 'revisao' ? 'jornada' : a.tipo === 'validade' ? 'documentos'
      : a.tipo === 'pendencia' ? 'pendencias' : 'protocolos';
    this.router.navigate(['/empreendimentos', a.empreendimento.id, aba],
      { queryParams: aba === 'jornada' ? { etapa: a.ref } : {} });
  }

  protected rotuloAviso(a: Aviso): string {
    if (a.dias === null) return 'Revisão';
    if (a.dias < 0) return `${-a.dias}d em atraso`;
    if (a.dias === 0) return 'Hoje';
    if (a.dias === 1) return 'Amanhã';
    return `Em ${a.dias}d`;
  }

  protected abrirBusca(): void {
    this.buscaAberta.set(true);
    this.indice.set(0);
    if (!this.empreendimentos().length) {
      this.api.get<Empreendimento[]>('/empreendimentos').subscribe(l => this.empreendimentos.set(l));
    }
    setTimeout(() => this.campoBusca()?.nativeElement.focus());
  }

  protected fecharBusca(): void {
    this.buscaAberta.set(false);
    this.termo.set('');
  }

  protected teclaBusca(ev: KeyboardEvent): void {
    const total = this.resultados().length;
    if (ev.key === 'ArrowDown') { this.indice.update(i => Math.min(i + 1, total - 1)); ev.preventDefault(); }
    else if (ev.key === 'ArrowUp') { this.indice.update(i => Math.max(i - 1, 0)); ev.preventDefault(); }
    else if (ev.key === 'Enter') { const alvo = this.resultados()[this.indice()]; if (alvo) this.irPara(alvo.id); }
    else if (ev.key === 'Escape') this.fecharBusca();
  }

  protected irPara(id: number): void {
    this.router.navigate(['/empreendimentos', id]);
    this.fecharBusca();
  }

  protected atalho(ev: KeyboardEvent): void {
    const alvo = ev.target as HTMLElement;
    const digitando = ['INPUT', 'TEXTAREA', 'SELECT'].includes(alvo.tagName);
    if ((ev.key === 'k' && (ev.ctrlKey || ev.metaKey)) || (ev.key === '/' && !digitando)) {
      ev.preventDefault();
      this.abrirBusca();
    }
  }

  protected cliqueFora(ev: MouseEvent): void {
    const alvo = ev.target as Node;
    if (this.usuarioAberto() && !this.areaUsuario()?.nativeElement.contains(alvo)) this.usuarioAberto.set(false);
    if (this.avisosAbertos() && !this.areaAvisos()?.nativeElement.contains(alvo)) this.avisosAbertos.set(false);
    if (this.buscaAberta() && !this.areaBusca()?.nativeElement.contains(alvo)) this.fecharBusca();
  }

  protected sair(): void {
    this.auth.sair();
  }

  private normalizar(s: string): string {
    return s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();
  }
}
