import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, effect, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

import { Api, lerErro } from '../../../core/api.service';
import { Apoio } from '../../../core/apoio.service';
import { Auth } from '../../../core/auth.service';
import { FASES, rotulo } from '../../../core/labels';
import { Etapa } from '../../../core/models';
import { Toasts } from '../../../core/toast.service';
import { Icon } from '../../../shared/icon.component';
import { DataBrPipe, EmptyState, Modal, PrazoPipe, StatusBadge, tomPrazo } from '../../../shared/ui';
import { PendenciaForm } from '../../pendencias/pendencia-form.component';
import { EmpreendimentoAtual } from '../empreendimento.store';

interface GrupoFase { fase: string; nome: string; etapas: Etapa[]; concluidas: number; aplicaveis: number; }
type FiltroJornada = 'todas' | 'ativas' | 'disponiveis' | 'concluidas';

@Component({
  selector: 'p-aba-jornada',
  imports: [FormsModule, RouterLink, Icon, StatusBadge, EmptyState, Modal, DataBrPipe, PrazoPipe, PendenciaForm],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './jornada.component.html',
  styleUrl: './jornada.component.scss',
})
export class AbaJornada {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  private readonly rota = inject(ActivatedRoute);
  private readonly router = inject(Router);
  protected readonly auth = inject(Auth);
  protected readonly apoio = inject(Apoio);
  protected readonly atual = inject(EmpreendimentoAtual);

  protected readonly mostrarNsa = signal(false);
  protected readonly filtro = signal<FiltroJornada>('todas');
  protected readonly busca = signal('');
  protected readonly recolhidas = signal<Set<string>>(new Set());
  private jaInicializouRecolhidas = false;
  protected readonly etapaId = signal<number | null>(null);

  // ações na etapa
  protected readonly novaSituacao = signal('');
  protected texto = '';
  protected readonly enviando = signal(false);
  protected readonly erro = signal<string[]>([]);
  protected readonly editandoDeps = signal(false);
  protected depsSelecionadas = new Set<number>();
  protected readonly novaPendencia = signal(false);
  protected readonly novaEtapa = signal(false);
  protected nova = { codigo: '', nome: '', fase: 'terreno', quem_age: '', depende_de: [] as number[] };
  protected readonly requisitoNsa = signal<number | null>(null);
  protected motivoRequisito = '';

  protected readonly fases = FASES;
  protected readonly podeRegistrar = computed(() => this.atual.emp()?.pode_registrar ?? false);

  protected readonly etapa = computed(() => this.atual.etapas().find(e => e.id === this.etapaId()) ?? null);

  protected readonly contagemFiltro = computed(() => {
    const todas = this.atual.etapas().filter(e => e.situacao !== 'nao_se_aplica');
    return {
      todas: todas.length,
      ativas: todas.filter(e => e.situacao === 'em_andamento' || e.situacao === 'em_exigencia' || e.revisar).length,
      disponiveis: todas.filter(e => e.situacao === 'nao_iniciada' && !e.bloqueada).length,
      concluidas: todas.filter(e => e.situacao === 'concluida').length,
    };
  });

  protected readonly grupos = computed<GrupoFase[]>(() => {
    const termo = this.busca().toLowerCase().trim();
    const f = this.filtro();
    const etapas = this.atual.etapas().filter(e => {
      if (!this.mostrarNsa() && e.situacao === 'nao_se_aplica') return false;
      if (f === 'ativas' && e.situacao !== 'em_andamento' && e.situacao !== 'em_exigencia' && !e.revisar) return false;
      if (f === 'disponiveis' && (e.situacao !== 'nao_iniciada' || e.bloqueada)) return false;
      if (f === 'concluidas' && e.situacao !== 'concluida') return false;
      return !termo || `${e.codigo} ${e.nome} ${e.quem_age}`.toLowerCase().includes(termo);
    });
    return FASES.map(fa => {
      const todas = this.atual.etapas().filter(e => e.fase === fa.valor);
      const aplicaveis = todas.filter(e => e.situacao !== 'nao_se_aplica');
      return {
        fase: fa.valor,
        nome: fa.nome,
        etapas: etapas.filter(e => e.fase === fa.valor),
        concluidas: aplicaveis.filter(e => e.situacao === 'concluida').length,
        aplicaveis: aplicaveis.length,
      };
    }).filter(g => g.etapas.length);
  });

  protected readonly totalNsa = computed(() => this.atual.etapas().filter(e => e.situacao === 'nao_se_aplica').length);

  /** Situações permitidas a partir da atual */
  protected readonly opcoesSituacao = computed(() => {
    const e = this.etapa();
    if (!e) return [];
    const todas = ['nao_iniciada', 'em_andamento', 'em_exigencia', 'concluida'];
    if (this.auth.interno()) todas.push('nao_se_aplica');
    return todas.filter(s => s !== e.situacao).map(s => ({ valor: s, nome: rotulo('etapa', s).label }));
  });
  protected readonly reabrindo = computed(() => {
    const e = this.etapa();
    const n = this.novaSituacao();
    return !!e && ['concluida', 'nao_se_aplica'].includes(e.situacao) && !!n && !['concluida', 'nao_se_aplica'].includes(n);
  });
  protected readonly bloqueiosConclusao = computed(() => {
    const e = this.etapa();
    if (!e) return [];
    return [
      ...e.depende_de.filter(d => !['concluida', 'nao_se_aplica'].includes(d.situacao)).map(d => `Depende de ${d.codigo} · ${d.nome}`),
      ...e.requisitos.filter(r => !r.atendido).map(r => `Documento sem conferência: ${r.tipo_documento_nome}`),
    ];
  });

  constructor() {
    this.atual.carregarEtapas();
    this.apoio.carregar('equipe', 'tipos');
    this.rota.queryParamMap.subscribe(q => {
      const id = Number(q.get('etapa'));
      if (id) this.abrir(id);
    });
    // Recolhe por padrão fases já 100% concluídas para focar no que está em andamento
    effect(() => {
      const lista = this.atual.etapas();
      if (!lista.length) return;
      if (!this.jaInicializouRecolhidas) {
        this.jaInicializouRecolhidas = true;
        const concluidas = new Set<string>();
        for (const f of FASES) {
          const aplicaveis = lista.filter(e => e.fase === f.valor && e.situacao !== 'nao_se_aplica');
          if (aplicaveis.length > 0 && aplicaveis.every(e => e.situacao === 'concluida' && !e.revisar)) {
            concluidas.add(f.valor);
          }
        }
        const frag = this.rota.snapshot.fragment;
        if (frag) concluidas.delete(frag);
        this.recolhidas.set(concluidas);
      }
      const frag = this.rota.snapshot.fragment;
      if (frag) setTimeout(() => document.getElementById('fase-' + frag)?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
    });
  }

  protected alternarFase(fase: string): void {
    this.recolhidas.update(s => {
      const n = new Set(s);
      if (n.has(fase)) n.delete(fase); else n.add(fase);
      return n;
    });
  }

  protected alternarTodasFases(): void {
    const visiveis = this.grupos().map(g => g.fase);
    if (this.recolhidas().size >= visiveis.length) {
      this.recolhidas.set(new Set());
    } else {
      this.recolhidas.set(new Set(visiveis));
    }
  }

  protected escolherFiltro(f: FiltroJornada): void {
    this.filtro.set(f);
    if (f !== 'todas') {
      this.recolhidas.set(new Set());
    }
  }

  protected abrir(id: number): void {
    this.etapaId.set(id);
    this.novaSituacao.set('');
    this.texto = '';
    this.erro.set([]);
    this.editandoDeps.set(false);
  }

  protected fechar(): void {
    this.etapaId.set(null);
    if (this.rota.snapshot.queryParamMap.has('etapa')) {
      this.router.navigate([], { relativeTo: this.rota, queryParams: {}, replaceUrl: true });
    }
  }

  protected tom(prazo: string | null, situacao: string): string {
    return tomPrazo(prazo, !['concluida', 'nao_se_aplica'].includes(situacao));
  }

  protected docsAtendidos(e: Etapa): number {
    return e.requisitos.filter(r => r.atendido).length;
  }

  // ----- mudanças -----
  protected aplicarSituacao(): void {
    const e = this.etapa();
    if (!e || !this.novaSituacao()) return;
    const n = this.novaSituacao();
    const corpo: Record<string, string> = { situacao: n };
    if (n === 'concluida') corpo['evidencia'] = this.texto;
    else corpo['motivo'] = this.texto;
    this.enviar(this.api.post<Etapa>(`/etapas/${e.id}/situacao`, corpo), 'Situação da etapa atualizada.');
  }

  protected salvarCampo(campo: 'responsavel' | 'prazo', valor: unknown): void {
    const e = this.etapa();
    if (!e) return;
    this.enviar(this.api.patch<Etapa>(`/etapas/${e.id}`, { [campo]: valor || null }), campo === 'prazo' ? 'Prazo atualizado.' : 'Responsável atualizado.', false);
  }

  protected confirmarRevisao(): void {
    const e = this.etapa();
    if (!e) return;
    this.enviar(this.api.post<Etapa>(`/etapas/${e.id}/confirmar-revisao`, { observacao: this.texto }), 'Revisão confirmada.');
  }

  protected iniciarDeps(): void {
    this.depsSelecionadas = new Set(this.etapa()?.depende_de.map(d => d.id));
    this.editandoDeps.set(true);
  }

  protected alternarDep(id: number): void {
    if (this.depsSelecionadas.has(id)) this.depsSelecionadas.delete(id); else this.depsSelecionadas.add(id);
  }

  protected salvarDeps(): void {
    const e = this.etapa();
    if (!e) return;
    this.enviar(this.api.post<Etapa>(`/etapas/${e.id}/dependencias`, { depende_de: [...this.depsSelecionadas] }), 'Dependências ajustadas.');
  }

  protected marcarRequisito(id: number, naoAplica: boolean): void {
    this.api.patch(`/requisitos/${id}`, { nao_se_aplica: naoAplica, motivo: this.motivoRequisito }).subscribe({
      next: () => {
        this.toasts.ok(naoAplica ? 'Documento marcado como “não se aplica”.' : 'Documento volta a ser exigido.');
        this.requisitoNsa.set(null);
        this.motivoRequisito = '';
        this.atual.carregarEtapas();
      },
      error: err => this.toasts.erro(lerErro(err).mensagem),
    });
  }

  protected criarEtapa(): void {
    this.api.post<Etapa[]>(`/empreendimentos/${this.atual.id()}/etapas`, this.nova).subscribe({
      next: etapas => {
        this.atual.etapas.set(etapas);
        this.toasts.ok('Etapa incluída na jornada.');
        this.novaEtapa.set(false);
        this.nova = { codigo: '', nome: '', fase: 'terreno', quem_age: '', depende_de: [] };
        this.atual.alterado();
      },
      error: err => this.toasts.erro(lerErro(err).mensagem),
    });
  }

  private enviar(req: ReturnType<Api['post']>, ok: string, limpar = true): void {
    this.enviando.set(true);
    this.erro.set([]);
    req.subscribe({
      next: etapa => {
        const e = etapa as Etapa;
        this.atual.etapas.update(lista => lista.map(x => (x.id === e.id ? e : x)));
        this.enviando.set(false);
        if (limpar) { this.novaSituacao.set(''); this.texto = ''; this.editandoDeps.set(false); }
        this.toasts.ok(ok);
        this.atual.alterado();
      },
      error: err => {
        this.enviando.set(false);
        const corpo = err instanceof HttpErrorResponse ? err.error : null;
        const lista: string[] = corpo && typeof corpo === 'object' && !Array.isArray(corpo)
          ? Object.values(corpo).flatMap(v => (Array.isArray(v) ? v.map(String) : [String(v)]))
          : [lerErro(err).mensagem];
        this.erro.set(lista);
      },
    });
  }
}
