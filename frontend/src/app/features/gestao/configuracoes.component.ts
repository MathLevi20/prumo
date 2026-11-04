import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { Api, lerErro } from '../../core/api.service';
import { Apoio } from '../../core/apoio.service';
import { Auth } from '../../core/auth.service';
import { ESCOPOS_API, FASES, PAPEIS_USUARIO } from '../../core/labels';
import { Acesso, ChaveIntegracao, ContaGerida, Empreendimento, EtapaModelo, ModeloJornada } from '../../core/models';
import { Toasts } from '../../core/toast.service';
import { Icon } from '../../shared/icon.component';
import { DataBrPipe, Modal, RelativoPipe, StatusBadge } from '../../shared/ui';

type Aba = 'usuarios' | 'integracoes' | 'modelos' | 'tipos' | 'orgaos';

@Component({
  selector: 'p-configuracoes',
  imports: [FormsModule, Icon, Modal, StatusBadge, DataBrPipe, RelativoPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './configuracoes.component.html',
  styleUrl: './configuracoes.component.scss',
})
export class Configuracoes {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  protected readonly auth = inject(Auth);
  protected readonly apoio = inject(Apoio);

  protected readonly aba = signal<Aba>('usuarios');
  protected readonly papeis = PAPEIS_USUARIO;
  protected readonly fases = FASES;

  // usuários
  protected readonly contas = signal<ContaGerida[]>([]);
  protected readonly contaForm = signal<ContaGerida | 'nova' | null>(null);
  protected conta = { nome: '', email: '', papel: 'equipe', telefone: '', is_active: true, orgao: null as number | null };

  // integrações (API)
  protected readonly escopos = ESCOPOS_API;
  protected readonly chaves = signal<ChaveIntegracao[]>([]);
  protected readonly chaveForm = signal(false);
  protected readonly chaveGerada = signal<ChaveIntegracao | null>(null);
  protected chave = { nome: '', escopos: new Set<string>(['carteira:leitura']), orgao: null as number | null, empreendimentos: [] as number[] };
  protected readonly senhaGerada = signal<{ nome: string; senha: string } | null>(null);
  protected readonly erro = signal('');

  // acessos
  protected readonly contaAcessos = signal<ContaGerida | null>(null);
  protected readonly acessos = signal<Acesso[]>([]);
  protected readonly empreendimentos = signal<Empreendimento[]>([]);
  protected novoAcesso = { empreendimento: null as number | null, pode_registrar: false };

  // modelos
  protected readonly modeloAberto = signal<ModeloJornada | null>(null);
  protected readonly etapasModelo = signal<EtapaModelo[]>([]);

  // apoio
  protected readonly orgaoForm = signal(false);
  protected orgao = { nome: '', tipo: 'prefeitura', uf: 'PI', contato: '' };

  protected readonly acessosAtivos = computed(() => this.acessos().filter(a => a.ativo));

  constructor() {
    this.apoio.carregar('modelos', 'tipos', 'orgaos', 'modalidades');
    this.carregarContas();
  }

  protected abrirAba(a: Aba): void {
    this.aba.set(a);
    if (a === 'integracoes') {
      this.carregarChaves();
      if (!this.empreendimentos().length) this.api.get<Empreendimento[]>('/empreendimentos').subscribe(e => this.empreendimentos.set(e));
    }
  }

  protected carregarChaves(): void {
    this.api.get<ChaveIntegracao[]>('/chaves-integracao').subscribe(c => this.chaves.set(c));
  }

  protected abrirChave(): void {
    this.chave = { nome: '', escopos: new Set(['carteira:leitura']), orgao: null, empreendimentos: [] };
    this.erro.set('');
    this.chaveForm.set(true);
  }

  protected alternarEscopo(e: string): void {
    if (this.chave.escopos.has(e)) this.chave.escopos.delete(e); else this.chave.escopos.add(e);
  }

  protected salvarChave(): void {
    const corpo = { ...this.chave, escopos: [...this.chave.escopos] };
    this.api.post<ChaveIntegracao>('/chaves-integracao', corpo).subscribe({
      next: c => { this.chaveForm.set(false); this.chaveGerada.set(c); this.carregarChaves(); },
      error: e => this.erro.set(lerErro(e).mensagem),
    });
  }

  protected revogarChave(c: ChaveIntegracao): void {
    if (!confirm(`Revogar a chave “${c.nome}”? Integrações que a usam param na hora.`)) return;
    this.api.post(`/chaves-integracao/${c.id}/revogar`).subscribe({
      next: () => { this.toasts.ok('Chave revogada.'); this.carregarChaves(); },
      error: e => this.toasts.erro(lerErro(e).mensagem),
    });
  }

  protected nomeEscopo(e: string): string {
    return ESCOPOS_API.find(x => x.valor === e)?.nome ?? e;
  }

  protected redefinirMfa(c: ContaGerida): void {
    if (!confirm(`Desativar o login em duas etapas de ${c.nome}? Use quando a pessoa perdeu o celular.`)) return;
    this.api.post(`/usuarios/${c.id}/redefinir-mfa`).subscribe({
      next: () => { this.toasts.ok('Login em duas etapas redefinido.'); this.carregarContas(); },
      error: e => this.toasts.erro(lerErro(e).mensagem),
    });
  }

  protected carregarContas(): void {
    this.api.get<ContaGerida[]>('/usuarios').subscribe(c => this.contas.set(c));
  }

  // ----- contas -----
  protected abrirConta(c: ContaGerida | null): void {
    this.conta = c
      ? { nome: c.nome, email: c.email, papel: c.papel, telefone: c.telefone, is_active: c.is_active, orgao: c.orgao }
      : { nome: '', email: '', papel: 'equipe', telefone: '', is_active: true, orgao: null };
    this.erro.set('');
    this.contaForm.set(c ?? 'nova');
  }

  protected salvarConta(): void {
    const alvo = this.contaForm();
    const req = alvo === 'nova' ? this.api.post<ContaGerida>('/usuarios', this.conta) : this.api.patch<ContaGerida>(`/usuarios/${(alvo as ContaGerida).id}`, this.conta);
    req.subscribe({
      next: c => {
        this.contaForm.set(null);
        if (c.senha_provisoria) this.senhaGerada.set({ nome: c.nome, senha: c.senha_provisoria });
        else this.toasts.ok('Conta atualizada.');
        this.carregarContas();
        this.apoio.recarregar('equipe');
      },
      error: e => this.erro.set(lerErro(e).mensagem),
    });
  }

  protected gerarSenha(c: ContaGerida): void {
    if (!confirm(`Gerar nova senha provisória para ${c.nome}? A senha atual deixará de funcionar.`)) return;
    this.api.post<{ senha_provisoria: string }>(`/usuarios/${c.id}/senha-provisoria`).subscribe({
      next: r => { this.senhaGerada.set({ nome: c.nome, senha: r.senha_provisoria }); this.carregarContas(); },
      error: e => this.toasts.erro(lerErro(e).mensagem),
    });
  }

  protected async copiar(texto: string): Promise<void> {
    try { await navigator.clipboard.writeText(texto); this.toasts.ok('Copiado.'); } catch { this.toasts.erro('Copie manualmente.'); }
  }

  // ----- acessos -----
  protected abrirAcessos(c: ContaGerida): void {
    this.contaAcessos.set(c);
    this.novoAcesso = { empreendimento: null, pode_registrar: false };
    this.erro.set('');
    this.api.get<Acesso[]>('/acessos', { usuario: c.id }).subscribe(a => this.acessos.set(a));
    if (!this.empreendimentos().length) this.api.get<Empreendimento[]>('/empreendimentos').subscribe(e => this.empreendimentos.set(e));
  }

  protected conceder(): void {
    const c = this.contaAcessos();
    if (!c) return;
    this.api.post('/acessos', { usuario: c.id, ...this.novoAcesso }).subscribe({
      next: () => { this.toasts.ok('Acesso concedido.'); this.abrirAcessos(c); },
      error: e => this.erro.set(lerErro(e).mensagem),
    });
  }

  protected revogar(a: Acesso): void {
    if (!confirm(`Revogar o acesso de ${a.usuario_nome} a ${a.empreendimento_nome}? O efeito é imediato.`)) return;
    this.api.post(`/acessos/${a.id}/revogar`).subscribe({
      next: () => { this.toasts.ok('Acesso revogado.'); this.abrirAcessos(this.contaAcessos()!); },
      error: e => this.toasts.erro(lerErro(e).mensagem),
    });
  }

  // ----- modelos -----
  protected abrirModelo(m: ModeloJornada): void {
    this.modeloAberto.set(m);
    this.etapasModelo.set([]);
    this.api.get<EtapaModelo[]>(`/modelos-jornada/${m.id}/etapas`).subscribe(e => this.etapasModelo.set(e));
  }

  protected novaVersao(m: ModeloJornada): void {
    this.api.post<ModeloJornada>(`/modelos-jornada/${m.id}/nova-versao`).subscribe({
      next: n => { this.toasts.ok(`Rascunho v${n.versao} criado. Empreendimentos existentes mantêm a versão anterior.`); this.apoio.recarregar('modelos'); },
      error: e => this.toasts.erro(lerErro(e).mensagem),
    });
  }

  protected ativar(m: ModeloJornada): void {
    if (!confirm(`Ativar ${m.nome} v${m.versao}? Novos empreendimentos passam a usar esta versão.`)) return;
    this.api.post(`/modelos-jornada/${m.id}/ativar`).subscribe({
      next: () => { this.toasts.ok('Versão ativada.'); this.apoio.recarregar('modelos'); },
      error: e => this.toasts.erro(lerErro(e).mensagem),
    });
  }

  protected nomeFase(f: string): string {
    return FASES.find(x => x.valor === f)?.nome ?? f;
  }

  // ----- órgãos -----
  protected salvarOrgao(): void {
    this.api.post('/orgaos', this.orgao).subscribe({
      next: () => { this.orgaoForm.set(false); this.toasts.ok('Órgão cadastrado.'); this.apoio.recarregar('orgaos'); this.orgao = { nome: '', tipo: 'prefeitura', uf: 'PI', contato: '' }; },
      error: e => this.erro.set(lerErro(e).mensagem),
    });
  }
}
