import { ChangeDetectionStrategy, Component, effect, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { Api, lerErro } from '../../core/api.service';
import { Apoio } from '../../core/apoio.service';
import { Documento, Empreendimento, Empresa, VinculoSocietario } from '../../core/models';
import { Toasts } from '../../core/toast.service';
import { Icon } from '../../shared/icon.component';
import { DataBrPipe, DocumentoPipe, EmptyState, Modal, StatusBadge } from '../../shared/ui';

@Component({
  selector: 'p-empresa-detalhe',
  imports: [FormsModule, RouterLink, Icon, Modal, EmptyState, StatusBadge, DataBrPipe, DocumentoPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="page">
      <a routerLink="/empresas" class="voltar"><p-icon name="chevron-esquerda" [size]="16" /> Empresas</a>
      @if (empresa(); as e) {
        <header class="page-header">
          <div>
            <p class="page-header__eyebrow">{{ e.tipo_label }}</p>
            <h1>{{ e.nome_fantasia || e.razao_social }}</h1>
            <p class="page-header__desc">{{ e.razao_social }} · CNPJ {{ e.cnpj | doc }} · {{ e.municipio }}{{ e.uf ? '/' + e.uf : '' }}</p>
          </div>
        </header>

        <div class="grid-2">
          <section class="card">
            <header class="card__header">
              <h2><p-icon name="pessoas" [size]="16" /> Sócios e administradores</h2>
              <button type="button" class="btn btn--sm" (click)="socioAberto.set(true)"><p-icon name="mais" [size]="14" /> Incluir</button>
            </header>
            @if (socios().length) {
              <ul class="list">
                @for (s of socios(); track s.id) {
                  <li class="linha">
                    <div class="linha__main">
                      <div class="linha__title">{{ s.socio_nome }}</div>
                      <div class="linha__meta">{{ s.qualificacao }}@if (s.percentual) { · {{ s.percentual }}% }</div>
                    </div>
                    <button type="button" class="btn btn--ghost btn--sm btn--icon" [attr.aria-label]="'Remover ' + s.socio_nome" (click)="removerSocio(s)"><p-icon name="lixeira" [size]="15" /></button>
                  </li>
                }
              </ul>
            } @else { <p-empty titulo="Nenhum sócio cadastrado" [compacto]="true" icone="pessoas" /> }
          </section>

          <section class="card">
            <header class="card__header"><h2><p-icon name="predio" [size]="16" /> Empreendimentos</h2></header>
            @if (empreendimentos().length) {
              <ul class="list">
                @for (x of empreendimentos(); track x.id) {
                  <li><a class="linha" [routerLink]="['/empreendimentos', x.id]"><span class="linha__main"><span class="linha__title">{{ x.nome }}</span><span class="linha__meta">{{ x.modalidade_nome }}</span></span><p-icon name="chevron-direita" [size]="16" class="muted" /></a></li>
                }
              </ul>
            } @else { <p-empty titulo="Sem empreendimentos como titular" [compacto]="true" icone="predio" /> }
          </section>
        </div>

        <section class="card mt-4">
          <header class="card__header">
            <div>
              <h2><p-icon name="arquivo" [size]="16" /> Documentos da empresa (cadastro único)</h2>
              <p class="card__subtitle">Enviados uma vez, vinculados a quantos empreendimentos precisar. Para enviar, use a aba Documentos de um empreendimento com titular “Empresa”.</p>
            </div>
          </header>
          @if (documentos().length) {
            <div class="table-wrap">
              <table class="table">
                <thead><tr><th>Documento</th><th>Situação</th><th class="hide-mobile">Versão</th><th class="hide-mobile">Usado em</th></tr></thead>
                <tbody>
                  @for (d of documentos(); track d.id) {
                    <tr>
                      <td class="cell-title">{{ d.tipo_nome }}</td>
                      <td><p-status tipo="documento" [valor]="d.versao_atual?.situacao_atual" /></td>
                      <td class="hide-mobile small">v{{ d.versao_atual?.numero }} · {{ d.versao_atual?.enviado_em | dataBr }}</td>
                      <td class="hide-mobile small">{{ d.vinculos.length }} empreendimento(s)</td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
          } @else { <p-empty titulo="Nenhum documento da empresa" [compacto]="true" icone="arquivo" /> }
        </section>
      } @else {
        <div class="skeleton" style="height: 300px; margin-top: 16px"></div>
      }
    </div>

    <p-modal [aberto]="socioAberto()" titulo="Incluir sócio ou administrador" (fechar)="socioAberto.set(false)">
      <div class="stack">
        @if (erro()) { <div class="callout callout--risk" role="alert"><p-icon name="alerta-circulo" [size]="16" /><span>{{ erro() }}</span></div> }
        <div class="segmented" role="group" aria-label="Tipo de sócio">
          <button type="button" [class.active]="tipoSocio() === 'pessoa'" (click)="tipoSocio.set('pessoa')">Pessoa</button>
          <button type="button" [class.active]="tipoSocio() === 'empresa'" (click)="tipoSocio.set('empresa')">Empresa sócia</button>
        </div>
        <div class="field">
          <label class="field__label" for="so-alvo">{{ tipoSocio() === 'pessoa' ? 'Pessoa' : 'Empresa' }}<span class="req">*</span></label>
          <select id="so-alvo" class="select" [(ngModel)]="socio.alvo">
            <option [ngValue]="null">Selecione…</option>
            @if (tipoSocio() === 'pessoa') { @for (p of apoio.pessoas(); track p.id) { <option [ngValue]="p.id">{{ p.nome }}</option> } }
            @else { @for (x of apoio.empresas(); track x.id) { @if (x.id !== empresa()?.id) { <option [ngValue]="x.id">{{ x.nome_fantasia || x.razao_social }}</option> } } }
          </select>
          <span class="field__hint">Cadastre antes a pessoa em <a routerLink="/pessoas">Pessoas</a>, se ainda não existir.</span>
        </div>
        <div class="form-grid">
          <div class="field"><label class="field__label" for="so-q">Qualificação</label><input id="so-q" class="input" [(ngModel)]="socio.qualificacao" /></div>
          <div class="field"><label class="field__label" for="so-p">Participação (%)</label><input id="so-p" type="number" step="0.01" class="input" [(ngModel)]="socio.percentual" /></div>
        </div>
      </div>
      <ng-container ngProjectAs="[rodape]">
        <button type="button" class="btn" (click)="socioAberto.set(false)">Cancelar</button>
        <button type="button" class="btn btn--primary" [disabled]="!socio.alvo" (click)="salvarSocio()">Incluir</button>
      </ng-container>
    </p-modal>
  `,
  styles: `.voltar { display: inline-flex; align-items: center; gap: 4px; font-size: var(--text-sm); color: var(--ink-500); margin-bottom: 8px; }`,
})
export class EmpresaDetalhe {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  protected readonly apoio = inject(Apoio);
  readonly id = input.required<string>();

  protected readonly empresa = signal<Empresa | null>(null);
  protected readonly socios = signal<VinculoSocietario[]>([]);
  protected readonly empreendimentos = signal<Empreendimento[]>([]);
  protected readonly documentos = signal<Documento[]>([]);
  protected readonly socioAberto = signal(false);
  protected readonly tipoSocio = signal<'pessoa' | 'empresa'>('pessoa');
  protected readonly erro = signal('');
  protected socio = { alvo: null as number | null, qualificacao: 'Sócio', percentual: '' };

  constructor() {
    this.apoio.carregar('pessoas', 'empresas');
    effect(() => this.carregar(this.id()));
  }

  private carregar(id: string): void {
    this.api.get<Empresa>(`/empresas/${id}`).subscribe(e => this.empresa.set(e));
    this.api.get<VinculoSocietario[]>(`/empresas/${id}/socios`).subscribe(s => this.socios.set(s));
    this.api.get<Empreendimento[]>('/empreendimentos', { empresa: id }).subscribe(e => this.empreendimentos.set(e));
    this.api.get<Documento[]>('/documentos', { empresa: id }).subscribe(d => this.documentos.set(d));
  }

  protected salvarSocio(): void {
    const corpo = {
      empresa: Number(this.id()),
      socio_pessoa: this.tipoSocio() === 'pessoa' ? this.socio.alvo : null,
      socio_empresa: this.tipoSocio() === 'empresa' ? this.socio.alvo : null,
      qualificacao: this.socio.qualificacao,
      percentual: this.socio.percentual || null,
    };
    this.api.post('/vinculos-societarios', corpo).subscribe({
      next: () => {
        this.socioAberto.set(false);
        this.socio = { alvo: null, qualificacao: 'Sócio', percentual: '' };
        this.toasts.ok('Sócio incluído.');
        this.carregar(this.id());
      },
      error: e => this.erro.set(lerErro(e).mensagem),
    });
  }

  protected removerSocio(s: VinculoSocietario): void {
    if (!confirm(`Remover ${s.socio_nome} do quadro societário?`)) return;
    this.api.delete(`/vinculos-societarios/${s.id}`).subscribe({
      next: () => { this.toasts.ok('Vínculo removido.'); this.carregar(this.id()); },
      error: e => this.toasts.erro(lerErro(e).mensagem),
    });
  }
}
