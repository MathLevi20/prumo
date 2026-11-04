import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';

import { Api, lerErro } from '../../../core/api.service';
import { Apoio } from '../../../core/apoio.service';
import { Auth } from '../../../core/auth.service';
import { Documento, EditalValidacao, ResumoBim } from '../../../core/models';
import { Toasts } from '../../../core/toast.service';
import { Icon } from '../../../shared/icon.component';
import { DataBrPipe, EmptyState, Modal, PrazoPipe, ProgressBar, StatusBadge, TamanhoPipe, diasAte } from '../../../shared/ui';
import { EmpreendimentoAtual } from '../empreendimento.store';

type Visao = 'documentos' | 'checklist' | 'habilitacao';
type FiltroSituacao = 'todos' | 'validos' | 'recebidos' | 'atencao' | 'vencimento';
type FiltroTitular = 'todos' | 'empreendimento' | 'empresa' | 'pessoa';

const SITUACOES_VALIDAS = new Set(['conferido', 'protocolado', 'aprovado']);

const SITUACOES_REGISTRO = [
  { valor: 'conferido', nome: 'Conferido pela consultoria' },
  { valor: 'devolvido', nome: 'Devolvido para correção' },
  { valor: 'protocolado', nome: 'Protocolado em órgão' },
  { valor: 'em_exigencia', nome: 'Em exigência' },
  { valor: 'aprovado', nome: 'Aprovado pelo órgão', interno: true },
  { valor: 'superado', nome: 'Superado (manual)', interno: true },
];

@Component({
  selector: 'p-aba-documentos',
  imports: [FormsModule, Icon, StatusBadge, EmptyState, Modal, ProgressBar, DataBrPipe, PrazoPipe, TamanhoPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './documentos.component.html',
  styleUrl: './documentos.component.scss',
})
export class AbaDocumentos {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  private readonly rota = inject(ActivatedRoute);
  private readonly router = inject(Router);
  protected readonly auth = inject(Auth);
  protected readonly apoio = inject(Apoio);
  protected readonly atual = inject(EmpreendimentoAtual);

  protected readonly visao = signal<Visao>('documentos');
  protected readonly docs = signal<Documento[]>([]);
  protected readonly edital = signal<EditalValidacao | null>(null);
  protected readonly bim = signal<ResumoBim | null>(null);
  protected readonly gerandoBim = signal(false);
  protected readonly gerandoDeclaracao = signal<string | null>(null);
  protected readonly carregando = signal(true);
  protected readonly busca = signal('');
  protected readonly filtroSituacao = signal<FiltroSituacao>('todos');
  protected readonly filtroTitular = signal<FiltroTitular>('todos');
  protected readonly podeRegistrar = computed(() => this.atual.emp()?.pode_registrar ?? false);

  // checklist
  protected readonly mostrarConcluidasChecklist = signal(false);
  protected readonly recolhidasChecklist = signal<Set<number>>(new Set());
  protected readonly requisitoNsa = signal<number | null>(null);
  protected motivoRequisito = '';

  // detalhe
  protected readonly docAberto = signal<Documento | null>(null);
  protected readonly situacoesRegistro = computed(() => SITUACOES_REGISTRO.filter(s => !s.interno || this.auth.interno()));
  protected sit = { situacao: '', motivo: '', orgao: null as number | null, data_ato: '', evidencia: '' };
  protected readonly registrandoSituacao = signal(false);
  protected readonly enviandoVersao = signal(false);
  protected novaVersao: { arquivo: File | null; validade: string } = { arquivo: null, validade: '' };

  // novo documento
  protected readonly novoAberto = signal(false);
  protected novo = { tipo: null as number | null, titulo: '', titular: 'empreendimento', empresa: null as number | null, pessoa: null as number | null,
    etapa: null as number | null, validade: '', observacao: '', arquivo: null as File | null };

  // vincular
  protected readonly vincularAberto = signal(false);
  protected readonly candidatos = signal<Documento[]>([]);
  protected vinculo = { documento: null as number | null, etapa: null as number | null };

  protected readonly enviando = signal(false);
  protected readonly erro = signal('');

  protected readonly contagem = computed(() => {
    const lista = this.docs();
    let validos = 0;
    let recebidos = 0;
    let atencao = 0;
    let vencimento = 0;
    for (const d of lista) {
      const sit = d.versao_atual?.situacao_atual ?? '';
      if (SITUACOES_VALIDAS.has(sit)) validos++;
      else if (sit === 'recebido') recebidos++;
      else if (sit === 'devolvido' || sit === 'em_exigencia') atencao++;
      const tom = this.validadeTom(d.versao_atual?.validade);
      if (tom === 'risk' || tom === 'warn') vencimento++;
    }
    return { total: lista.length, validos, recebidos, atencao, vencimento };
  });

  protected readonly filtrados = computed(() => {
    const t = this.busca().toLowerCase().trim();
    const sitFiltro = this.filtroSituacao();
    const titFiltro = this.filtroTitular();
    return this.docs().filter(d => {
      if (titFiltro !== 'todos' && d.titular !== titFiltro) return false;
      const sit = d.versao_atual?.situacao_atual ?? '';
      const tomVal = this.validadeTom(d.versao_atual?.validade);
      if (sitFiltro === 'validos' && !SITUACOES_VALIDAS.has(sit)) return false;
      if (sitFiltro === 'recebidos' && sit !== 'recebido') return false;
      if (sitFiltro === 'atencao' && sit !== 'devolvido' && sit !== 'em_exigencia') return false;
      if (sitFiltro === 'vencimento' && tomVal !== 'risk' && tomVal !== 'warn') return false;
      return !t || `${d.tipo_nome} ${d.titulo} ${d.titular_nome}`.toLowerCase().includes(t);
    });
  });

  protected readonly filtrando = computed(
    () => !!this.busca().trim() || this.filtroSituacao() !== 'todos' || this.filtroTitular() !== 'todos',
  );

  /** Mapa rápido tipo_documento -> Documento já vinculado ao empreendimento */
  protected readonly docPorTipo = computed(() => {
    const mapa = new Map<number, Documento>();
    for (const d of this.docs()) {
      if (!mapa.has(d.tipo)) mapa.set(d.tipo, d);
    }
    return mapa;
  });

  protected readonly todasEtapasChecklist = computed(() =>
    this.atual.etapas()
      .filter(e => e.situacao !== 'nao_se_aplica' && e.requisitos.length)
      .map(e => ({
        etapa: e,
        pendentes: e.requisitos.filter(r => !r.atendido),
        atendidos: e.requisitos.filter(r => r.atendido).length,
        total: e.requisitos.length,
        percentual: Math.round((100 * e.requisitos.filter(r => r.atendido).length) / e.requisitos.length),
      })),
  );

  protected readonly checklist = computed(() => {
    const todas = this.todasEtapasChecklist();
    if (this.mostrarConcluidasChecklist()) return todas;
    return todas.filter(x => x.pendentes.length > 0);
  });

  protected readonly totalPendentesChecklist = computed(() =>
    this.todasEtapasChecklist().reduce((n, c) => n + c.pendentes.length, 0),
  );
  protected readonly totalAtendidosChecklist = computed(() =>
    this.todasEtapasChecklist().reduce((n, c) => n + c.atendidos, 0),
  );
  protected readonly totalRequisitosChecklist = computed(() =>
    this.todasEtapasChecklist().reduce((n, c) => n + c.total, 0),
  );

  protected tiposDoTitular() {
    return this.apoio.tipos().filter(t => t.titular === this.novo.titular);
  }

  constructor() {
    this.apoio.carregar('tipos', 'orgaos', 'empresas', 'pessoas');
    if (!this.atual.etapas().length) this.atual.carregarEtapas();
    this.carregar();
    const q = this.rota.snapshot.queryParamMap;
    if (q.get('novo')) {
      this.abrirNovo(Number(q.get('novo')), q.get('etapa') ? Number(q.get('etapa')) : null);
      this.router.navigate([], { relativeTo: this.rota, queryParams: {}, replaceUrl: true });
    }
  }

  protected carregar(): void {
    const id = this.atual.id();
    this.api.get<Documento[]>('/documentos', { empreendimento: id }).subscribe({
      next: d => { this.docs.set(d); this.carregando.set(false); },
      error: () => this.carregando.set(false),
    });
    this.api.get<EditalValidacao>('/agente/edital', { empreendimento: id }).subscribe({
      next: e => this.edital.set(e),
    });
    this.api.get<ResumoBim>(`/empreendimentos/${id}/bim`).subscribe({
      next: b => this.bim.set(b),
    });
  }

  protected urlPacoteDossie(opcoes: { etapa?: number; protocolo?: number; escopo?: string } = {}): string {
    const params = new URLSearchParams();
    if (opcoes.etapa) params.set('etapa', String(opcoes.etapa));
    if (opcoes.protocolo) params.set('protocolo', String(opcoes.protocolo));
    if (opcoes.escopo) params.set('escopo', opcoes.escopo);
    const qs = params.toString();
    return this.api.url(`/empreendimentos/${this.atual.id()}/pacote-dossie${qs ? '?' + qs : ''}`);
  }

  protected urlDeclaracaoEdital(tipo: string): string {
    return this.api.url(`/empreendimentos/${this.atual.id()}/declaracao-edital?tipo=${tipo}`);
  }

  protected gerarDeclaracaoEdital(tipo: string): void {
    this.gerandoDeclaracao.set(tipo);
    this.api.post<EditalValidacao>(`/empreendimentos/${this.atual.id()}/declaracao-edital`, { tipo }).subscribe({
      next: res => {
        this.gerandoDeclaracao.set(null);
        this.edital.set(res);
        this.toasts.ok('Declaração gerada em PDF, assinada com SHA-256 e marcada como conferida.');
        this.carregar();
        this.atual.alterado();
      },
      error: e => {
        this.gerandoDeclaracao.set(null);
        this.toasts.erro(lerErro(e).mensagem);
      },
    });
  }

  protected gerarModeloBim(): void {
    this.gerandoBim.set(true);
    this.api.post<ResumoBim>(`/empreendimentos/${this.atual.id()}/bim`, {}).subscribe({
      next: res => {
        this.gerandoBim.set(false);
        this.bim.set(res);
        this.toasts.ok('Modelo BIM/IFC4 paramétrico gerado e inspecionado (CDE ISO 19650).');
        this.carregar();
        this.atual.alterado();
      },
      error: e => {
        this.gerandoBim.set(false);
        this.toasts.erro(lerErro(e).mensagem);
      },
    });
  }

  protected limparFiltros(): void {
    this.busca.set('');
    this.filtroSituacao.set('todos');
    this.filtroTitular.set('todos');
  }

  protected escolherKpi(filtro: FiltroSituacao): void {
    this.visao.set('documentos');
    this.filtroSituacao.set(this.filtroSituacao() === filtro && filtro !== 'todos' ? 'todos' : filtro);
  }

  protected alternarEtapaChecklist(etapaId: number): void {
    this.recolhidasChecklist.update(s => {
      const n = new Set(s);
      if (n.has(etapaId)) n.delete(etapaId); else n.add(etapaId);
      return n;
    });
  }

  protected recolherTodasChecklist(): void {
    const lista = this.checklist();
    if (this.recolhidasChecklist().size >= lista.length) {
      this.recolhidasChecklist.set(new Set());
    } else {
      this.recolhidasChecklist.set(new Set(lista.map(c => c.etapa.id)));
    }
  }

  protected marcarRequisito(id: number, naoAplica: boolean): void {
    this.api.patch(`/requisitos/${id}`, { nao_se_aplica: naoAplica, motivo: this.motivoRequisito }).subscribe({
      next: () => {
        this.toasts.ok(naoAplica ? 'Requisito marcado como “não se aplica”.' : 'Requisito volta a ser exigido.');
        this.requisitoNsa.set(null);
        this.motivoRequisito = '';
        this.atual.carregarEtapas();
        this.atual.alterado();
      },
      error: err => this.toasts.erro(lerErro(err).mensagem),
    });
  }

  protected conferirRapido(d: Documento, ev?: Event): void {
    ev?.stopPropagation();
    const versao = d.versao_atual;
    if (!versao) return;
    this.enviando.set(true);
    this.api.post(`/versoes/${versao.id}/situacao`, { situacao: 'conferido', motivo: '', orgao: null, data_ato: '', evidencia: '' }).subscribe({
      next: () => {
        this.enviando.set(false);
        this.toasts.ok(`“${d.tipo_nome}” marcado como conferido.`);
        if (this.docAberto()?.id === d.id) this.abrirDoc(d);
        this.carregar();
        this.atual.carregarEtapas();
        this.atual.alterado();
      },
      error: e => {
        this.enviando.set(false);
        this.toasts.erro(lerErro(e).mensagem);
      },
    });
  }

  protected validadeTom(validade: string | null | undefined): string {
    const d = diasAte(validade);
    if (d === null) return '';
    if (d < 0) return 'risk';
    if (d <= 30) return 'warn';
    return '';
  }

  protected download(versaoId: number): string {
    return this.api.url(`/versoes/${versaoId}/arquivo`);
  }

  // ----- detalhe -----
  protected abrirDoc(d: Documento, enviarNovaVersao = false): void {
    this.api.get<Documento>(`/documentos/${d.id}`).subscribe(full => {
      this.docAberto.set(full);
      if (enviarNovaVersao) this.enviandoVersao.set(true);
    });
    this.registrandoSituacao.set(false);
    this.enviandoVersao.set(enviarNovaVersao);
    this.erro.set('');
  }

  protected iniciarSituacao(): void {
    this.sit = { situacao: '', motivo: '', orgao: null, data_ato: '', evidencia: '' };
    this.registrandoSituacao.set(true);
    this.enviandoVersao.set(false);
    this.erro.set('');
  }

  protected registrarSituacao(): void {
    const doc = this.docAberto();
    const versao = doc?.versao_atual;
    if (!doc || !versao) return;
    this.enviando.set(true);
    this.api.post(`/versoes/${versao.id}/situacao`, this.sit).subscribe({
      next: () => {
        this.enviando.set(false);
        this.registrandoSituacao.set(false);
        this.toasts.ok('Situação registrada.');
        this.abrirDoc(doc);
        this.carregar();
        this.atual.carregarEtapas();
        this.atual.alterado();
      },
      error: e => { this.enviando.set(false); this.erro.set(lerErro(e).mensagem); },
    });
  }

  protected escolherArquivoVersao(ev: Event): void {
    this.novaVersao.arquivo = (ev.target as HTMLInputElement).files?.[0] ?? null;
  }

  protected enviarVersao(): void {
    const doc = this.docAberto();
    if (!doc || !this.novaVersao.arquivo) return;
    this.enviando.set(true);
    this.api.upload<Documento>(`/documentos/${doc.id}/versoes`, { arquivo: this.novaVersao.arquivo, validade: this.novaVersao.validade }).subscribe({
      next: d => {
        this.enviando.set(false);
        this.enviandoVersao.set(false);
        this.novaVersao = { arquivo: null, validade: '' };
        this.docAberto.set(d);
        this.toasts.ok(`Versão ${d.versao_atual?.numero} enviada. A anterior foi preservada como superada.`);
        this.carregar();
        this.atual.carregarEtapas();
      },
      error: e => { this.enviando.set(false); this.erro.set(lerErro(e).mensagem); },
    });
  }

  // ----- novo -----
  protected abrirNovo(tipo: number | null = null, etapa: number | null = null): void {
    const t = this.apoio.tipos().find(x => x.id === tipo);
    this.novo = { tipo, titulo: '', titular: t?.titular ?? 'empreendimento', empresa: this.atual.emp()?.empresa ?? null, pessoa: null,
      etapa, validade: '', observacao: '', arquivo: null };
    this.erro.set('');
    this.novoAberto.set(true);
  }

  protected abrirNovoEmpresa(requisitoTitulo: string): void {
    const norm = requisitoTitulo.toLowerCase();
    const tipoMatch = this.apoio.tipos().find(t => t.titular === 'empresa' && (
      norm.includes(t.nome.toLowerCase()) ||
      (norm.includes('contrato social') && t.nome.toLowerCase().includes('contrato')) ||
      (norm.includes('cnpj') && t.nome.toLowerCase().includes('cnpj')) ||
      (norm.includes('fgts') && t.nome.toLowerCase().includes('fgts')) ||
      (norm.includes('tributos') && t.nome.toLowerCase().includes('certid')) ||
      (norm.includes('falência') && t.nome.toLowerCase().includes('certid')) ||
      (norm.includes('balanço') && t.nome.toLowerCase().includes('balan'))
    ));
    this.novo = {
      tipo: tipoMatch?.id ?? null,
      titulo: requisitoTitulo,
      titular: 'empresa',
      empresa: this.atual.emp()?.empresa ?? null,
      pessoa: null,
      etapa: null,
      validade: '',
      observacao: 'Habilitação Item 9 — Edital CAIXA LC 0243/7081-2026',
      arquivo: null,
    };
    this.erro.set('');
    this.novoAberto.set(true);
  }

  protected escolherArquivo(ev: Event): void {
    this.novo.arquivo = (ev.target as HTMLInputElement).files?.[0] ?? null;
  }

  protected salvarNovo(): void {
    this.enviando.set(true);
    this.erro.set('');
    this.api.upload<Documento>('/documentos', { ...this.novo, empreendimento: this.atual.id() }).subscribe({
      next: () => {
        this.enviando.set(false);
        this.novoAberto.set(false);
        this.toasts.ok('Documento enviado (versão 1, situação “recebido”).');
        this.carregar();
        this.atual.carregarEtapas();
        this.atual.alterado();
      },
      error: e => { this.enviando.set(false); this.erro.set(lerErro(e).mensagem); },
    });
  }

  // ----- vincular existente -----
  protected abrirVincular(): void {
    this.vinculo = { documento: null, etapa: null };
    this.erro.set('');
    this.vincularAberto.set(true);
    const empresa = this.atual.emp()?.empresa;
    this.api.get<Documento[]>('/documentos').subscribe(lista => {
      const ja = new Set(this.docs().map(d => d.id));
      this.candidatos.set(lista.filter(d => !ja.has(d.id) && d.titular !== 'empreendimento').sort((a, b) => Number(b.empresa === empresa) - Number(a.empresa === empresa)));
    });
  }

  protected salvarVinculo(): void {
    if (!this.vinculo.documento) return;
    this.enviando.set(true);
    this.api.post(`/documentos/${this.vinculo.documento}/vincular`, { empreendimento: this.atual.id(), etapa: this.vinculo.etapa }).subscribe({
      next: () => {
        this.enviando.set(false);
        this.vincularAberto.set(false);
        this.toasts.ok('Documento vinculado sem duplicar o arquivo.');
        this.carregar();
        this.atual.carregarEtapas();
      },
      error: e => { this.enviando.set(false); this.erro.set(lerErro(e).mensagem); },
    });
  }
}
