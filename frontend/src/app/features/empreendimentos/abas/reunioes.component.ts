import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { Api, lerErro } from '../../../core/api.service';
import { Reuniao } from '../../../core/models';
import { Toasts } from '../../../core/toast.service';
import { Icon } from '../../../shared/icon.component';
import { DataBrPipe, EmptyState, Modal, StatusBadge } from '../../../shared/ui';
import { PendenciaDetalhe } from '../../pendencias/pendencia-detalhe.component';
import { PendenciaForm } from '../../pendencias/pendencia-form.component';
import { EmpreendimentoAtual } from '../empreendimento.store';

@Component({
  selector: 'p-aba-reunioes',
  imports: [FormsModule, Icon, EmptyState, Modal, DataBrPipe, StatusBadge, PendenciaForm, PendenciaDetalhe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="between mb-4">
      <div class="row-wrap">
        <span class="small font-semibold text-ink-900">Atas e encaminhamentos</span>
        <span class="badge badge--plain">{{ reunioes().length }} registrada(s)</span>
      </div>
      @if (atual.emp()?.pode_registrar) {
        <button type="button" class="btn btn--primary btn--sm" (click)="abrirForm(null)"><p-icon name="mais" [size]="15" /> Registrar reunião</button>
      }
    </div>

    <div class="stack">
      @for (r of reunioes(); track r.id) {
        <article class="card">
          <header class="card__header">
            <div>
              <h3>{{ r.titulo }}</h3>
              <p class="card__subtitle">{{ r.data | dataBr: true }} · registrada por {{ r.criado_por_nome }}</p>
            </div>
            @if (atual.emp()?.pode_registrar) {
              <div class="row">
                <button type="button" class="btn btn--sm" (click)="encaminhar.set(r.id)"><p-icon name="mais" [size]="14" /> Encaminhamento</button>
                <button type="button" class="btn btn--ghost btn--sm btn--icon" aria-label="Editar ata" (click)="abrirForm(r)"><p-icon name="lapis" [size]="15" /></button>
              </div>
            }
          </header>
          <div class="card__body stack">
            @if (r.participantes) { <p class="small"><span class="muted">Participantes:</span> {{ r.participantes }}</p> }
            @if (r.ata) { <p class="ata">{{ r.ata }}</p> }
            @if (r.encaminhamentos.length) {
              <div>
                <p class="field__label mb-4">Encaminhamentos</p>
                <ul class="mini">
                  @for (p of r.encaminhamentos; track p.id) {
                    <li>
                      <button type="button" class="link" (click)="pendencia.set(p.id)">{{ p.titulo }}</button>
                      <span class="xsmall muted">{{ p.responsavel || 'Sem responsável' }} · {{ p.prazo | dataBr }}</span>
                      <p-status tipo="pendencia" [valor]="p.situacao" />
                    </li>
                  }
                </ul>
              </div>
            }
          </div>
        </article>
      } @empty {
        <div class="card"><p-empty icone="reuniao" titulo="Nenhuma reunião registrada" texto="Reuniões quinzenais com resumo e relatório são parte do plano do piloto." /></div>
      }
    </div>

    <p-modal [aberto]="formAberto()" [titulo]="editando() ? 'Editar reunião' : 'Registrar reunião'" tamanho="lg" (fechar)="formAberto.set(false)">
      <form id="form-reuniao" class="form-grid" (ngSubmit)="salvar()">
        @if (erro()) { <div class="callout callout--risk span-2" role="alert"><p-icon name="alerta-circulo" [size]="16" /><span>{{ erro() }}</span></div> }
        <div class="field">
          <label class="field__label" for="re-tit">Título<span class="req">*</span></label>
          <input id="re-tit" name="titulo" class="input" [(ngModel)]="f.titulo" />
        </div>
        <div class="field">
          <label class="field__label" for="re-data">Data e hora<span class="req">*</span></label>
          <input id="re-data" name="data" type="datetime-local" class="input" [(ngModel)]="f.data" />
        </div>
        <div class="field span-2">
          <label class="field__label" for="re-part">Participantes</label>
          <input id="re-part" name="part" class="input" [(ngModel)]="f.participantes" />
        </div>
        <div class="field span-2">
          <label class="field__label" for="re-ata">Ata</label>
          <textarea id="re-ata" name="ata" class="textarea" rows="8" [(ngModel)]="f.ata"></textarea>
        </div>
      </form>
      <ng-container ngProjectAs="[rodape]">
        <button type="button" class="btn" (click)="formAberto.set(false)">Cancelar</button>
        <button type="submit" form="form-reuniao" class="btn btn--primary" [disabled]="!f.titulo || !f.data">Salvar</button>
      </ng-container>
    </p-modal>

    @if (atual.id(); as id) {
      <p-pendencia-form [aberto]="!!encaminhar()" [empreendimento]="id" [etapas]="atual.etapas()" [reuniao]="encaminhar()"
                        (fechar)="encaminhar.set(null)" (salvo)="encaminhar.set(null); carregar(); atual.alterado()" />
    }
    <p-pendencia-detalhe [id]="pendencia()" [podeRegistrar]="atual.emp()?.pode_registrar ?? false" (fechar)="pendencia.set(null)" (alterada)="carregar(); atual.alterado()" />
  `,
  styles: `
    .ata { white-space: pre-wrap; line-height: 1.6; }
    .mini { list-style: none; margin: 0; padding: 0; border: 1px solid var(--line-200); border-radius: var(--radius-sm); }
    .mini li { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 8px 12px; border-bottom: 1px solid var(--line-100); }
    .mini li:last-child { border-bottom: 0; }
    .link { flex: 1; background: none; border: 0; padding: 0; text-align: left; cursor: pointer; color: var(--ink-900); font-weight: 560; }
    .link:hover { color: var(--brand-600); }
  `,
})
export class AbaReunioes {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  protected readonly atual = inject(EmpreendimentoAtual);

  protected readonly reunioes = signal<Reuniao[]>([]);
  protected readonly formAberto = signal(false);
  protected readonly editando = signal<Reuniao | null>(null);
  protected readonly encaminhar = signal<number | null>(null);
  protected readonly pendencia = signal<number | null>(null);
  protected readonly erro = signal('');
  protected f = { titulo: '', data: '', participantes: '', ata: '' };

  constructor() {
    if (!this.atual.etapas().length) this.atual.carregarEtapas();
    this.carregar();
  }

  protected carregar(): void {
    this.api.get<Reuniao[]>('/reunioes', { empreendimento: this.atual.id() }).subscribe(r => this.reunioes.set(r));
  }

  protected abrirForm(r: Reuniao | null): void {
    this.editando.set(r);
    const agora = new Date();
    agora.setMinutes(agora.getMinutes() - agora.getTimezoneOffset());
    this.f = r
      ? { titulo: r.titulo, data: this.local(r.data), participantes: r.participantes, ata: r.ata }
      : { titulo: 'Reunião de acompanhamento', data: agora.toISOString().slice(0, 16), participantes: '', ata: '' };
    this.erro.set('');
    this.formAberto.set(true);
  }

  private local(iso: string): string {
    const d = new Date(iso);
    d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
    return d.toISOString().slice(0, 16);
  }

  protected salvar(): void {
    const corpo = { ...this.f, data: new Date(this.f.data).toISOString(), empreendimento: this.atual.id() };
    const r = this.editando();
    const req = r ? this.api.patch(`/reunioes/${r.id}`, corpo) : this.api.post('/reunioes', corpo);
    req.subscribe({
      next: () => {
        this.formAberto.set(false);
        this.toasts.ok(r ? 'Ata atualizada.' : 'Reunião registrada.');
        this.carregar();
        this.atual.alterado();
      },
      error: e => this.erro.set(lerErro(e).mensagem),
    });
  }
}
