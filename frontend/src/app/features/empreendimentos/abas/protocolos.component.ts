import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { Api, lerErro } from '../../../core/api.service';
import { Apoio } from '../../../core/apoio.service';
import { Auth } from '../../../core/auth.service';
import { TIPOS_DECISAO } from '../../../core/labels';
import { Exigencia, Protocolo } from '../../../core/models';
import { Toasts } from '../../../core/toast.service';
import { Icon } from '../../../shared/icon.component';
import { DataBrPipe, EmptyState, Modal, PrazoPipe, StatusBadge } from '../../../shared/ui';
import { PendenciaDetalhe } from '../../pendencias/pendencia-detalhe.component';
import { EmpreendimentoAtual } from '../empreendimento.store';

type Form = 'protocolo' | 'exigencia' | 'resposta' | 'manifestacao' | 'decisao' | null;
type FiltroProtocolo = 'todos' | 'ativos' | 'exigencia' | 'decididos';

const hoje = (): string => new Date().toISOString().slice(0, 10);

@Component({
  selector: 'p-aba-protocolos',
  imports: [FormsModule, Icon, StatusBadge, EmptyState, Modal, DataBrPipe, PrazoPipe, PendenciaDetalhe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './protocolos.component.html',
  styleUrl: './protocolos.component.scss',
})
export class AbaProtocolos {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  protected readonly auth = inject(Auth);
  protected readonly apoio = inject(Apoio);
  protected readonly atual = inject(EmpreendimentoAtual);

  protected readonly protocolos = signal<Protocolo[]>([]);
  protected readonly filtro = signal<FiltroProtocolo>('todos');
  protected readonly busca = signal('');
  protected readonly carregando = signal(true);
  protected readonly form = signal<Form>(null);
  protected readonly enviando = signal(false);
  protected readonly erro = signal('');
  protected readonly pendenciaAberta = signal<number | null>(null);
  protected readonly tiposDecisao = TIPOS_DECISAO;

  protected alvoProtocolo: Protocolo | null = null;
  protected alvoExigencia: Exigencia | null = null;
  protected dados: Record<string, unknown> = {};
  protected arquivo: File | null = null;

  protected readonly contagem = computed(() => {
    const l = this.protocolos();
    return {
      todos: l.length,
      ativos: l.filter(p => p.situacao !== 'deferido' && p.situacao !== 'indeferido').length,
      exigencia: l.filter(p => p.situacao === 'em_exigencia' || p.exigencias.some(x => this.exigenciaAberta(x))).length,
      decididos: l.filter(p => p.situacao === 'deferido' || p.situacao === 'indeferido').length,
    };
  });

  protected readonly filtrados = computed(() => {
    const f = this.filtro();
    const t = this.busca().toLowerCase().trim();
    return this.protocolos().filter(p => {
      if (f === 'ativos' && (p.situacao === 'deferido' || p.situacao === 'indeferido')) return false;
      if (f === 'exigencia' && p.situacao !== 'em_exigencia' && !p.exigencias.some(x => this.exigenciaAberta(x))) return false;
      if (f === 'decididos' && p.situacao !== 'deferido' && p.situacao !== 'indeferido') return false;
      return !t || `${p.orgao_nome} ${p.numero} ${p.assunto}`.toLowerCase().includes(t);
    });
  });

  constructor() {
    this.apoio.carregar('orgaos', 'equipe', 'pessoas');
    if (!this.atual.etapas().length) this.atual.carregarEtapas();
    this.carregar();
  }

  protected carregar(): void {
    this.api.get<Protocolo[]>('/protocolos', { empreendimento: this.atual.id() }).subscribe({
      next: l => { this.protocolos.set(l); this.carregando.set(false); },
      error: () => this.carregando.set(false),
    });
  }

  protected abrir(form: Form, protocolo: Protocolo | null = null, exigencia: Exigencia | null = null): void {
    this.alvoProtocolo = protocolo;
    this.alvoExigencia = exigencia;
    this.arquivo = null;
    this.erro.set('');
    const base: Record<Exclude<Form, null>, Record<string, unknown>> = {
      protocolo: { orgao: null, numero: '', assunto: '', etapa: null, data_protocolo: hoje(), previsao_resposta: '', observacao: '' },
      exigencia: { descricao: '', recebida_em: hoje(), prazo_resposta: '', responsavel: '', proxima_providencia: '' },
      resposta: { descricao: '', enviada_em: hoje() },
      manifestacao: { atendida: true, manifestacao: '', data: hoje(), proxima_providencia: '' },
      decisao: { tipo: 'aprovacao', orgao: protocolo?.orgao ?? null, data: hoje(), descricao: '', etapa: protocolo?.etapa ?? null },
    };
    this.dados = { ...base[form!] };
    this.form.set(form);
  }

  protected escolherArquivo(ev: Event): void {
    this.arquivo = (ev.target as HTMLInputElement).files?.[0] ?? null;
  }

  protected salvar(): void {
    const emp = this.atual.id();
    const d = this.dados;
    let req;
    let ok = '';
    switch (this.form()) {
      case 'protocolo':
        req = this.api.post('/protocolos', { ...d, empreendimento: emp, previsao_resposta: d['previsao_resposta'] || null });
        ok = 'Protocolo registrado.';
        break;
      case 'exigencia': {
        const [tipo, id] = String(d['responsavel'] || ':').split(':');
        req = this.api.post(`/protocolos/${this.alvoProtocolo!.id}/exigencias`, {
          ...d, responsavel_usuario: tipo === 'usuario' ? id : null, responsavel_pessoa: tipo === 'pessoa' ? id : null,
        });
        ok = 'Exigência registrada — pendência impeditiva criada.';
        break;
      }
      case 'resposta':
        req = this.api.upload(`/exigencias/${this.alvoExigencia!.id}/resposta`, { ...d, comprovante: this.arquivo });
        ok = 'Resposta registrada. A pendência agora aguarda o órgão.';
        break;
      case 'manifestacao':
        req = this.api.post(`/exigencias/${this.alvoExigencia!.id}/manifestacao`, d);
        ok = d['atendida'] ? 'Exigência atendida — pendência concluída com evidência.' : 'Exigência não atendida — pendência reaberta.';
        break;
      case 'decisao':
        req = this.api.upload('/decisoes', { ...d, empreendimento: emp, protocolo: this.alvoProtocolo?.id, arquivo: this.arquivo });
        ok = 'Decisão registrada com evidência.';
        break;
      default:
        return;
    }
    this.enviando.set(true);
    req.subscribe({
      next: () => {
        this.enviando.set(false);
        this.form.set(null);
        this.toasts.ok(ok);
        this.carregar();
        this.atual.alterado();
      },
      error: e => { this.enviando.set(false); this.erro.set(lerErro(e).mensagem); },
    });
  }

  protected exigenciaAberta(x: Exigencia): boolean {
    return x.situacao === 'aberta' || x.situacao === 'nao_atendida';
  }

  protected download(caminho: string): string {
    return this.api.url(caminho);
  }

  protected urlPacoteProtocolo(protocoloId: number): string {
    return this.api.url(`/empreendimentos/${this.atual.id()}/pacote-dossie?protocolo=${protocoloId}`);
  }

  protected titulo(): string {
    switch (this.form()) {
      case 'protocolo': return 'Registrar protocolo';
      case 'exigencia': return 'Registrar exigência do órgão';
      case 'resposta': return 'Registrar resposta enviada';
      case 'manifestacao': return 'Registrar manifestação do órgão';
      case 'decisao': return 'Registrar decisão oficial';
      default: return '';
    }
  }

  protected subtitulo(): string {
    switch (this.form()) {
      case 'protocolo': return 'Registre o número, órgão e data de submissão.';
      case 'exigencia': return 'Cria automaticamente uma pendência impeditiva vinculada a este protocolo.';
      case 'resposta': return 'Com comprovante, a pendência passa a “aguardando terceiros”.';
      case 'manifestacao': return 'Atendida: conclui a pendência. Não atendida: reabre para nova providência.';
      case 'decisao': return 'Aprovação, licença, registro, contrato ou indeferimento com evidência.';
      default: return '';
    }
  }
}
