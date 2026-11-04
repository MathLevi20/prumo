import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { Api, lerErro } from '../../core/api.service';
import { Apoio } from '../../core/apoio.service';
import { ATUACOES } from '../../core/labels';
import { Pessoa } from '../../core/models';
import { Toasts } from '../../core/toast.service';
import { Icon } from '../../shared/icon.component';
import { DocumentoPipe, EmptyState, Modal } from '../../shared/ui';

@Component({
  selector: 'p-pessoas',
  imports: [FormsModule, Icon, EmptyState, Modal, DocumentoPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="page">
      <header class="page-header">
        <div>
          <p class="page-header__eyebrow">Cadastros</p>
          <h1>Pessoas</h1>
          <p class="page-header__desc">Sócios, profissionais e contatos. Depois de cadastrar, inclua a pessoa como participante de cada empreendimento em que atua.</p>
        </div>
        <div class="page-header__actions">
          <button type="button" class="btn btn--primary" (click)="abrir(null)"><p-icon name="mais" [size]="16" /> Nova pessoa</button>
        </div>
      </header>

      <div class="filters mb-4">
        <div class="input-search grow" style="max-width: 380px">
          <p-icon name="busca" [size]="16" />
          <input type="search" class="input" placeholder="Nome, CPF, e-mail ou registro" aria-label="Buscar pessoas" [ngModel]="busca()" (ngModelChange)="busca.set($event)" />
        </div>
        <select class="select" aria-label="Filtrar por atuação" [ngModel]="atuacao()" (ngModelChange)="atuacao.set($event)">
          <option value="">Todas as atuações</option>
          @for (a of atuacoes; track a.valor) { <option [value]="a.valor">{{ a.nome }}</option> }
        </select>
      </div>

      <section class="card card--flush">
        @if (filtradas().length) {
          <div class="table-wrap">
            <table class="table">
              <thead><tr><th>Nome</th><th>Atuação</th><th class="hide-mobile">Registro</th><th class="hide-mobile">Contato</th><th></th></tr></thead>
              <tbody>
                @for (p of filtradas(); track p.id) {
                  <tr>
                    <td><div class="cell-title">{{ p.nome }}</div><div class="cell-sub mono">{{ p.cpf | doc }}</div></td>
                    <td><span class="badge badge--plain">{{ p.atuacao_label }}</span></td>
                    <td class="hide-mobile small">{{ p.registro_profissional || '—' }}</td>
                    <td class="hide-mobile small">{{ p.email || '—' }}<div class="cell-sub">{{ p.telefone }}</div></td>
                    <td class="num"><button type="button" class="btn btn--ghost btn--sm btn--icon" [attr.aria-label]="'Editar ' + p.nome" (click)="abrir(p)"><p-icon name="lapis" [size]="15" /></button></td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        } @else {
          <p-empty icone="pessoa" titulo="Nenhuma pessoa encontrada" />
        }
      </section>
    </div>

    <p-modal [aberto]="aberto()" [titulo]="editando() ? 'Editar pessoa' : 'Nova pessoa'" subtitulo="CPF validado e único. Dados pessoais tratados conforme o inventário LGPD (Anexo H)." tamanho="lg" (fechar)="aberto.set(false)">
      <form id="form-pessoa" class="form-grid" (ngSubmit)="salvar()">
        @if (erro()) { <div class="callout callout--risk span-2" role="alert"><p-icon name="alerta-circulo" [size]="16" /><span>{{ erro() }}</span></div> }
        <div class="field span-2"><label class="field__label" for="pe-nome">Nome completo<span class="req">*</span></label><input id="pe-nome" name="nome" class="input" [(ngModel)]="f.nome" /></div>
        <div class="field">
          <label class="field__label" for="pe-cpf">CPF</label>
          <input id="pe-cpf" name="cpf" class="input" inputmode="numeric" [class.is-invalid]="campos()['cpf']" [(ngModel)]="f.cpf" placeholder="000.000.000-00" />
          @if (campos()['cpf']) { <span class="field__error">{{ campos()['cpf'] }}</span> }
        </div>
        <div class="field">
          <label class="field__label" for="pe-at">Atuação<span class="req">*</span></label>
          <select id="pe-at" name="at" class="select" [(ngModel)]="f.atuacao">@for (a of atuacoes; track a.valor) { <option [value]="a.valor">{{ a.nome }}</option> }</select>
        </div>
        <div class="field"><label class="field__label" for="pe-reg">Registro profissional</label><input id="pe-reg" name="reg" class="input" [(ngModel)]="f.registro_profissional" placeholder="CREA, CAU, OAB, CRC…" /></div>
        <div class="field"><label class="field__label" for="pe-mun">Município</label><input id="pe-mun" name="mun" class="input" [(ngModel)]="f.municipio" /></div>
        <div class="field"><label class="field__label" for="pe-email">E-mail</label><input id="pe-email" name="email" type="email" class="input" [(ngModel)]="f.email" /></div>
        <div class="field"><label class="field__label" for="pe-tel">Telefone (WhatsApp)</label><input id="pe-tel" name="tel" class="input" [(ngModel)]="f.telefone" placeholder="(86) 9 9999-9999" /></div>
      </form>
      <ng-container ngProjectAs="[rodape]">
        <button type="button" class="btn" (click)="aberto.set(false)">Cancelar</button>
        <button type="submit" form="form-pessoa" class="btn btn--primary" [disabled]="!f.nome">Salvar</button>
      </ng-container>
    </p-modal>
  `,
})
export class Pessoas {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  private readonly apoio = inject(Apoio);

  protected readonly atuacoes = ATUACOES;
  protected readonly pessoas = signal<Pessoa[]>([]);
  protected readonly busca = signal('');
  protected readonly atuacao = signal('');
  protected readonly aberto = signal(false);
  protected readonly editando = signal<Pessoa | null>(null);
  protected readonly erro = signal('');
  protected readonly campos = signal<Record<string, string>>({});
  protected f = this.vazio();

  protected readonly filtradas = computed(() => {
    const t = this.busca().toLowerCase().replace(/[.-]/g, '');
    return this.pessoas().filter(
      p => (!this.atuacao() || p.atuacao === this.atuacao()) &&
        (!t || `${p.nome} ${p.cpf ?? ''} ${p.email} ${p.registro_profissional}`.toLowerCase().includes(t)),
    );
  });

  constructor() {
    this.carregar();
  }

  private vazio() {
    return { nome: '', cpf: '', atuacao: 'socio', registro_profissional: '', municipio: 'Teresina', email: '', telefone: '' };
  }

  private carregar(): void {
    this.api.get<Pessoa[]>('/pessoas').subscribe(p => this.pessoas.set(p));
  }

  protected abrir(p: Pessoa | null): void {
    this.editando.set(p);
    this.f = p ? { nome: p.nome, cpf: p.cpf ?? '', atuacao: p.atuacao, registro_profissional: p.registro_profissional, municipio: p.municipio, email: p.email, telefone: p.telefone } : this.vazio();
    this.erro.set('');
    this.campos.set({});
    this.aberto.set(true);
  }

  protected salvar(): void {
    const p = this.editando();
    const req = p ? this.api.patch(`/pessoas/${p.id}`, this.f) : this.api.post('/pessoas', this.f);
    req.subscribe({
      next: () => {
        this.aberto.set(false);
        this.toasts.ok(p ? 'Cadastro atualizado.' : 'Pessoa cadastrada.');
        this.carregar();
        this.apoio.recarregar('pessoas');
      },
      error: err => { const { mensagem, campos } = lerErro(err); this.erro.set(mensagem); this.campos.set(campos); },
    });
  }
}
