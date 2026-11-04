import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { Api, lerErro } from '../../core/api.service';
import { Indicadores, Medicao } from '../../core/models';
import { Toasts } from '../../core/toast.service';
import { Icon } from '../../shared/icon.component';
import { DataBrPipe, Modal } from '../../shared/ui';

interface Card { chave: string; nome: string; definicao: string; metodo: string; unidade: string; atual: number | null; amostra?: string; meta: string; }

@Component({
  selector: 'p-indicadores',
  imports: [FormsModule, Icon, Modal, DataBrPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="page">
      <header class="page-header">
        <div>
          <p class="page-header__eyebrow">Piloto · 90 dias</p>
          <h1>Indicadores do piloto</h1>
          <p class="page-header__desc">Comparativo entre a medição inicial e o acompanhamento apurado automaticamente pela plataforma.</p>
        </div>
        <div class="page-header__actions">
          <button type="button" class="btn btn--primary" (click)="abrir()"><p-icon name="mais" [size]="16" /> Registrar medição</button>
        </div>
      </header>

      <div class="grid-2">
        @for (c of cards(); track c.chave) {
          <section class="card ind">
            <div class="card__body stack">
              <div class="between"><h2>{{ c.nome }}</h2><span class="badge badge--plain">Meta: {{ c.meta }}</span></div>
              <p class="small muted">{{ c.definicao }}</p>
              <div class="valores">
                <div>
                  <span class="rot">Situação inicial</span>
                  @if (inicial(c.chave); as m) { <strong>{{ +m.valor }}<small>{{ c.unidade }}</small></strong><span class="xsmall muted">{{ m.data | dataBr }}</span> }
                  @else { <strong class="nao">não medida</strong><span class="xsmall muted">{{ c.metodo }}</span> }
                </div>
                <div>
                  <span class="rot">Acompanhamento (apurado)</span>
                  @if (c.atual !== null) { <strong class="atual">{{ c.atual }}<small>{{ c.unidade }}</small></strong>@if (c.amostra) { <span class="xsmall muted">{{ c.amostra }}</span> } }
                  @else { <strong class="nao">sem dados</strong><span class="xsmall muted">Registre medições manuais</span> }
                </div>
              </div>
            </div>
          </section>
        }
      </div>

      <section class="card mt-6">
        <header class="card__header"><h2><p-icon name="historico" [size]="16" /> Medições registradas</h2></header>
        @if (dados()?.medicoes?.length) {
          <div class="table-wrap">
            <table class="table">
              <thead><tr><th>Indicador</th><th>Tipo</th><th class="num">Valor</th><th>Data</th><th class="hide-mobile">Método</th><th class="hide-mobile">Registrado por</th></tr></thead>
              <tbody>
                @for (m of dados()!.medicoes; track m.id) {
                  <tr><td>{{ m.indicador_label }}</td><td>{{ m.tipo_label }}</td><td class="num strong">{{ +m.valor }}</td><td>{{ m.data | dataBr }}</td><td class="hide-mobile small">{{ m.metodo }}</td><td class="hide-mobile small">{{ m.registrada_por_nome }}</td></tr>
                }
              </tbody>
            </table>
          </div>
        } @else {
          <div class="card__body"><p class="muted small">Nenhuma medição registrada. Medições são imutáveis: correções entram como novo registro.</p></div>
        }
      </section>
    </div>

    <p-modal [aberto]="aberto()" titulo="Registrar medição" subtitulo="Medições são registros imutáveis." (fechar)="aberto.set(false)">
      <form id="form-med" class="form-grid" (ngSubmit)="salvar()">
        @if (erro()) { <div class="callout callout--risk span-2" role="alert"><p-icon name="alerta-circulo" [size]="16" /><span>{{ erro() }}</span></div> }
        <div class="field span-2">
          <label class="field__label" for="me-ind">Indicador<span class="req">*</span></label>
          <select id="me-ind" name="ind" class="select" [(ngModel)]="f.indicador">
            @for (c of cards(); track c.chave) { <option [value]="c.chave">{{ c.nome }}</option> }
          </select>
        </div>
        <div class="field">
          <label class="field__label" for="me-tipo">Tipo</label>
          <select id="me-tipo" name="tipo" class="select" [(ngModel)]="f.tipo"><option value="inicial">Situação inicial</option><option value="acompanhamento">Acompanhamento</option></select>
        </div>
        <div class="field"><label class="field__label" for="me-val">Valor<span class="req">*</span></label><input id="me-val" name="val" type="number" step="0.01" class="input" [(ngModel)]="f.valor" /></div>
        <div class="field"><label class="field__label" for="me-data">Data<span class="req">*</span></label><input id="me-data" name="data" type="date" class="input" [(ngModel)]="f.data" /></div>
        <div class="field span-2">
          <label class="field__label" for="me-met">Como foi medido<span class="req">*</span></label>
          <textarea id="me-met" name="met" class="textarea" [(ngModel)]="f.metodo" placeholder="Ex.: três dossiês recentes, pelas datas de e-mails e mensagens"></textarea>
        </div>
      </form>
      <ng-container ngProjectAs="[rodape]">
        <button type="button" class="btn" (click)="aberto.set(false)">Cancelar</button>
        <button type="submit" form="form-med" class="btn btn--primary" [disabled]="!f.valor || !f.metodo">Registrar</button>
      </ng-container>
    </p-modal>
  `,
  styles: `
    .ind h2 { font-size: var(--text-md); }
    .valores { display: grid; grid-template-columns: 1fr 1fr; gap: 1px; background: var(--line-200); border-radius: var(--radius-sm); overflow: hidden; border: 1px solid var(--line-200); }
    .valores > div { background: var(--canvas); padding: 12px 14px; display: flex; flex-direction: column; gap: 2px; }
    .rot { font-size: var(--text-xs); color: var(--ink-500); text-transform: uppercase; letter-spacing: .04em; font-weight: 600; }
    strong { font-size: 1.75rem; letter-spacing: -.02em; }
    strong small { font-size: var(--text-sm); font-weight: 500; color: var(--ink-500); margin-left: 4px; }
    strong.atual { color: var(--brand-700); }
    strong.nao { font-size: var(--text-md); color: var(--ink-400); font-weight: 560; }
  `,
})
export class IndicadoresPage {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  protected readonly dados = signal<Indicadores | null>(null);
  protected readonly aberto = signal(false);
  protected readonly erro = signal('');
  protected f = { indicador: 'tempo_dossie', tipo: 'inicial', valor: '', data: new Date().toISOString().slice(0, 10), metodo: '' };

  protected readonly cards = computed<Card[]>(() => {
    const a = this.dados()?.apurados;
    return [
      { chave: 'tempo_dossie', nome: 'Tempo para organizar o dossiê', definicao: 'Dias entre o pedido dos documentos de uma etapa e todos conferidos.', metodo: 'Três dossiês recentes, pelas datas de e-mails e mensagens', unidade: ' dias', atual: a?.tempo_dossie ?? null, meta: 'reduzir' },
      { chave: 'devolucoes', nome: 'Devoluções documentais', definicao: 'Documentos devolvidos para correção ou em exigência (últimos 90 dias).', metodo: 'Contagem nos mesmos dossiês', unidade: '', atual: a?.devolucoes ?? null, meta: 'reduzir' },
      { chave: 'sem_responsavel', nome: 'Pendências sem responsável', definicao: 'Pendências abertas sem quem precisa agir.', metodo: 'Contagem no controle atual', unidade: '', atual: a?.sem_responsavel ?? null, meta: 'zero' },
      { chave: 'tempo_exigencia', nome: 'Tempo de resposta às exigências', definicao: 'Dias entre receber e responder a exigência.', metodo: 'Últimas exigências e datas de resposta', unidade: ' dias', atual: a?.tempo_exigencia ?? null, amostra: a ? `${a.tempo_exigencia_amostras} exigência(s) respondida(s)` : '', meta: 'reduzir' },
    ];
  });

  constructor() {
    this.carregar();
  }

  private carregar(): void {
    this.api.get<Indicadores>('/indicadores').subscribe(d => this.dados.set(d));
  }

  protected inicial(chave: string): Medicao | undefined {
    return this.dados()?.medicoes.find(m => m.indicador === chave && m.tipo === 'inicial');
  }

  protected abrir(): void {
    this.erro.set('');
    this.aberto.set(true);
  }

  protected salvar(): void {
    this.api.post('/indicadores', this.f).subscribe({
      next: () => { this.aberto.set(false); this.toasts.ok('Medição registrada.'); this.carregar(); },
      error: e => this.erro.set(lerErro(e).mensagem),
    });
  }
}
