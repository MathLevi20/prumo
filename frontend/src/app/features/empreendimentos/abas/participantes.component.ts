import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { Api, lerErro } from '../../../core/api.service';
import { Apoio } from '../../../core/apoio.service';
import { Auth } from '../../../core/auth.service';
import { PAPEIS_PARTICIPACAO } from '../../../core/labels';
import { Participacao } from '../../../core/models';
import { Toasts } from '../../../core/toast.service';
import { Icon } from '../../../shared/icon.component';
import { EmptyState, Modal } from '../../../shared/ui';
import { EmpreendimentoAtual } from '../empreendimento.store';

@Component({
  selector: 'p-aba-participantes',
  imports: [FormsModule, RouterLink, Icon, EmptyState, Modal],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="between mb-4">
      <div class="row-wrap">
        <span class="small font-semibold text-ink-900">Quadro de participantes</span>
        <span class="badge badge--plain">{{ itens().length }} vinculado(s)</span>
      </div>
      @if (auth.interno()) {
        <button type="button" class="btn btn--primary btn--sm" (click)="abrir()"><p-icon name="mais" [size]="15" /> Incluir participante</button>
      }
    </div>
    <section class="card card--flush">
      @if (itens().length) {
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Participante</th><th>Papel</th><th class="hide-mobile">Contato</th>@if (auth.interno()) {<th></th>}</tr></thead>
            <tbody>
              @for (p of itens(); track p.id) {
                <tr>
                  <td>
                    <div class="row">
                      <span class="ic"><p-icon [name]="p.empresa ? 'maleta' : 'pessoa'" [size]="15" /></span>
                      @if (auth.interno() && p.empresa) { <a [routerLink]="['/empresas', p.empresa]" class="cell-title">{{ p.nome }}</a> }
                      @else { <span class="cell-title">{{ p.nome }}</span> }
                    </div>
                  </td>
                  <td><span class="badge badge--brand badge--plain">{{ p.papel_label }}</span></td>
                  <td class="hide-mobile small">{{ p.contato.email || '—' }}<div class="cell-sub">{{ p.contato.telefone }}</div></td>
                  @if (auth.interno()) {
                    <td class="num"><button type="button" class="btn btn--ghost btn--sm btn--icon" [attr.aria-label]="'Remover ' + p.nome" (click)="remover(p)"><p-icon name="lixeira" [size]="15" /></button></td>
                  }
                </tr>
              }
            </tbody>
          </table>
        </div>
      } @else {
        <p-empty icone="pessoas" titulo="Nenhum participante" />
      }
    </section>

    <p-modal [aberto]="aberto()" titulo="Incluir participante" (fechar)="aberto.set(false)">
      <div class="stack">
        @if (erro()) { <div class="callout callout--risk" role="alert"><p-icon name="alerta-circulo" [size]="16" /><span>{{ erro() }}</span></div> }
        <div class="segmented" role="group" aria-label="Tipo">
          <button type="button" [class.active]="tipo() === 'pessoa'" (click)="tipo.set('pessoa')">Pessoa</button>
          <button type="button" [class.active]="tipo() === 'empresa'" (click)="tipo.set('empresa')">Empresa</button>
        </div>
        <div class="field">
          <label class="field__label" for="pa-alvo">{{ tipo() === 'pessoa' ? 'Pessoa' : 'Empresa' }}<span class="req">*</span></label>
          <select id="pa-alvo" class="select" [(ngModel)]="alvo">
            <option [ngValue]="null">Selecione…</option>
            @if (tipo() === 'pessoa') { @for (p of apoio.pessoas(); track p.id) { <option [ngValue]="p.id">{{ p.nome }} · {{ p.atuacao_label }}</option> } }
            @else { @for (e of apoio.empresas(); track e.id) { <option [ngValue]="e.id">{{ e.nome_fantasia || e.razao_social }}</option> } }
          </select>
          <span class="field__hint">Não está na lista? Cadastre em <a [routerLink]="tipo() === 'pessoa' ? '/pessoas' : '/empresas'">{{ tipo() === 'pessoa' ? 'Pessoas' : 'Empresas' }}</a>.</span>
        </div>
        <div class="field">
          <label class="field__label" for="pa-papel">Papel<span class="req">*</span></label>
          <select id="pa-papel" class="select" [(ngModel)]="papel">
            @for (p of papeis; track p.valor) { <option [value]="p.valor">{{ p.nome }}</option> }
          </select>
        </div>
      </div>
      <ng-container ngProjectAs="[rodape]">
        <button type="button" class="btn" (click)="aberto.set(false)">Cancelar</button>
        <button type="button" class="btn btn--primary" [disabled]="!alvo" (click)="salvar()">Incluir</button>
      </ng-container>
    </p-modal>
  `,
  styles: `.ic { width: 30px; height: 30px; border-radius: 8px; display: grid; place-items: center; background: var(--canvas-strong); color: var(--ink-500); flex: none; }`,
})
export class AbaParticipantes {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  protected readonly auth = inject(Auth);
  protected readonly apoio = inject(Apoio);
  protected readonly atual = inject(EmpreendimentoAtual);

  protected readonly itens = signal<Participacao[]>([]);
  protected readonly aberto = signal(false);
  protected readonly tipo = signal<'pessoa' | 'empresa'>('pessoa');
  protected readonly erro = signal('');
  protected readonly papeis = PAPEIS_PARTICIPACAO;
  protected alvo: number | null = null;
  protected papel = 'resp_tecnico';

  constructor() {
    this.carregar();
  }

  private carregar(): void {
    this.api.get<Participacao[]>(`/empreendimentos/${this.atual.id()}/participantes`).subscribe(l => this.itens.set(l));
  }

  protected abrir(): void {
    this.apoio.carregar('pessoas', 'empresas');
    this.alvo = null;
    this.erro.set('');
    this.aberto.set(true);
  }

  protected salvar(): void {
    const corpo = { papel: this.papel, [this.tipo()]: this.alvo };
    this.api.post<Participacao[]>(`/empreendimentos/${this.atual.id()}/participantes`, corpo).subscribe({
      next: l => { this.itens.set(l); this.aberto.set(false); this.toasts.ok('Participante incluído.'); },
      error: e => this.erro.set(lerErro(e).mensagem),
    });
  }

  protected remover(p: Participacao): void {
    if (!confirm(`Remover ${p.nome} (${p.papel_label}) deste empreendimento?`)) return;
    this.api.delete(`/participacoes/${p.id}`).subscribe({
      next: () => { this.toasts.ok('Participante removido.'); this.carregar(); },
      error: e => this.toasts.erro(lerErro(e).mensagem),
    });
  }
}
