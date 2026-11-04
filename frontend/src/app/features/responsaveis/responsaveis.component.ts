import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';

import { Api, lerErro } from '../../core/api.service';
import { Auth } from '../../core/auth.service';
import { GrupoResponsavel } from '../../core/models';
import { Toasts } from '../../core/toast.service';
import { Icon } from '../../shared/icon.component';
import { DataBrPipe, EmptyState, Modal, PrazoPipe, tomPrazo } from '../../shared/ui';
import { PendenciaDetalhe } from '../pendencias/pendencia-detalhe.component';
import { PendenciaItem } from '../pendencias/pendencia-item.component';

@Component({
  selector: 'p-responsaveis',
  imports: [Icon, EmptyState, Modal, PrazoPipe, DataBrPipe, PendenciaItem, PendenciaDetalhe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="page">
      <header class="page-header">
        <div>
          <p class="page-header__eyebrow">Cobrança de terceiros</p>
          <h1>Por responsável</h1>
          <p class="page-header__desc">Pendências agrupadas por responsável na carteira (itens sem dono aparecem no topo).</p>
        </div>
      </header>

      @if (carregando()) {
        <div class="layout"><div class="skeleton" style="height: 400px"></div><div class="skeleton" style="height: 400px"></div></div>
      } @else if (grupos().length) {
        <div class="layout">
          <nav class="card lista" aria-label="Responsáveis">
            <ul class="list">
              @for (g of grupos(); track g.chave) {
                <li>
                  <button type="button" class="linha resp" [class.resp--ativo]="g.chave === selecionado()" (click)="selecionado.set(g.chave)" [attr.aria-current]="g.chave === selecionado()">
                    <span class="avatar" [class.avatar--sem]="g.chave === 'sem'"><p-icon [name]="g.tipo === 'orgao' ? 'orgao' : g.chave === 'sem' ? 'alerta' : 'pessoa'" [size]="15" /></span>
                    <span class="linha__main">
                      <span class="linha__title truncate" [class.text-warn]="g.chave === 'sem'">{{ g.nome }}</span>
                      <span class="linha__meta">{{ g.pendencias.length }} pendência(s) · {{ g.proximo_prazo | prazo: 'sem prazo' }}</span>
                    </span>
                    @if (g.atrasadas) { <span class="badge badge--risk badge--plain">{{ g.atrasadas }}</span> }
                  </button>
                </li>
              }
            </ul>
          </nav>

          @if (grupo(); as g) {
            <section class="card">
              <header class="card__header">
                <div>
                  <h2>{{ g.nome }}</h2>
                  <p class="card__subtitle">
                    {{ g.pendencias.length }} pendência(s) em aberto
                    @if (g.atrasadas) { · <span class="text-risk">{{ g.atrasadas }} em atraso</span> }
                    @if (g.proximo_prazo) { · próximo prazo {{ g.proximo_prazo | dataBr }} }
                  </p>
                </div>
                @if (g.chave !== 'sem') {
                  <button type="button" class="btn btn--primary" (click)="gerarZap(g)"><p-icon name="mensagem" [size]="16" /> Texto para WhatsApp</button>
                }
              </header>
              @if (g.chave === 'sem') {
                <div class="card__body" style="padding-bottom: 0">
                  <div class="callout callout--warn"><p-icon name="alerta" [size]="16" /><span>Abra cada pendência e defina quem precisa agir. Pendências sem responsável são um dos quatro indicadores do piloto.</span></div>
                </div>
              }
              <ul class="list">
                @for (p of g.pendencias; track p.id) {
                  <li><p-pendencia-item [p]="p" (abrir)="pendencia.set($event)" /></li>
                }
              </ul>
            </section>
          }
        </div>
      } @else {
        <div class="card"><p-empty titulo="Ninguém com pendências" texto="Não há pendências em aberto na carteira." /></div>
      }
    </div>

    <p-pendencia-detalhe [id]="pendencia()" [podeRegistrar]="auth.interno()" (fechar)="pendencia.set(null)" (alterada)="carregar()" />

    <p-modal [aberto]="!!zap()" titulo="Texto para WhatsApp" [subtitulo]="'Para ' + (zapNome() ?? '') + '. Revise e envie você mesmo — nada é enviado automaticamente.'" tamanho="lg" (fechar)="zap.set(null)">
      <pre class="text-pre">{{ zap() }}</pre>
      <ng-container ngProjectAs="[rodape]">
        <button type="button" class="btn" (click)="zap.set(null)">Fechar</button>
        <button type="button" class="btn" (click)="copiar()"><p-icon name="copiar" [size]="16" /> Copiar</button>
        <a class="btn btn--primary" [href]="linkZap()" target="_blank" rel="noopener"><p-icon name="mensagem" [size]="16" /> Abrir no WhatsApp</a>
      </ng-container>
    </p-modal>
  `,
  styles: `
    .layout { display: grid; grid-template-columns: 320px minmax(0, 1fr); gap: var(--space-4); align-items: start; }
    @media (max-width: 960px) { .layout { grid-template-columns: 1fr; } }
    .lista { position: sticky; top: calc(var(--topbar-h) + 16px); max-height: calc(100vh - var(--topbar-h) - 40px); overflow-y: auto; }
    .resp { align-items: center; }
    .resp--ativo { background: var(--brand-50); box-shadow: inset 3px 0 0 var(--brand-600); }
    .avatar { width: 32px; height: 32px; border-radius: 50%; display: grid; place-items: center; background: var(--brand-50); color: var(--brand-600); flex: none; }
    .avatar--sem { background: var(--warn-50); color: var(--warn-700); }
  `,
})
export class Responsaveis {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  protected readonly auth = inject(Auth);

  protected readonly grupos = signal<GrupoResponsavel[]>([]);
  protected readonly carregando = signal(true);
  protected readonly selecionado = signal<string | null>(null);
  protected readonly pendencia = signal<number | null>(null);
  protected readonly zap = signal<string | null>(null);
  protected readonly zapNome = signal<string | null>(null);
  private zapTel = '';

  protected readonly grupo = computed(() => this.grupos().find(g => g.chave === this.selecionado()) ?? this.grupos()[0] ?? null);

  constructor() {
    this.carregar();
  }

  protected carregar(): void {
    this.api.get<GrupoResponsavel[]>('/responsaveis').subscribe({
      next: g => { this.grupos.set(g); this.carregando.set(false); },
      error: () => this.carregando.set(false),
    });
  }

  protected tom(p: string | null): string { return tomPrazo(p); }

  protected gerarZap(g: GrupoResponsavel): void {
    this.api.get<{ texto: string; telefone: string; responsavel: string }>('/whatsapp', { responsavel: g.chave }).subscribe({
      next: r => { this.zap.set(r.texto); this.zapNome.set(r.responsavel); this.zapTel = r.telefone; },
      error: e => this.toasts.erro(lerErro(e).mensagem),
    });
  }

  protected linkZap(): string {
    const t = encodeURIComponent(this.zap() ?? '');
    return this.zapTel ? `https://wa.me/${this.zapTel}?text=${t}` : `https://wa.me/?text=${t}`;
  }

  protected async copiar(): Promise<void> {
    try {
      await navigator.clipboard.writeText(this.zap() ?? '');
      this.toasts.ok('Texto copiado.');
    } catch {
      this.toasts.erro('Não foi possível copiar automaticamente.');
    }
  }
}
