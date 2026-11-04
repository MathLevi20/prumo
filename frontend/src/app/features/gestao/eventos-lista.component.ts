import { ChangeDetectionStrategy, Component, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

import { ACOES_HISTORICO } from '../../core/labels';
import { Evento } from '../../core/models';
import { Icon } from '../../shared/icon.component';
import { DataBrPipe, EmptyState } from '../../shared/ui';

const ICONE_ACAO: Record<string, string> = {
  criacao: 'mais', alteracao: 'lapis', situacao: 'seta-direita', conclusao: 'check-circulo', cancelamento: 'bloqueio',
  reabertura: 'desfazer', evidencia: 'clipe', exigencia: 'alerta', resposta: 'enviar', manifestacao: 'reuniao', decisao: 'carimbo',
  nova_versao: 'arquivo', vinculo: 'link', download: 'baixar', exportacao: 'exportar', texto_gerado: 'mensagem', login: 'chave',
  senha: 'cadeado', acesso: 'escudo', revisao: 'atualizar', exclusao: 'lixeira',
};

/** Lista de eventos do histórico com antes/depois expansível. */
@Component({
  selector: 'p-eventos',
  imports: [Icon, DataBrPipe, EmptyState, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section class="card">
      @if (carregando()) {
        <div class="card__body"><div class="skeleton" style="height: 240px"></div></div>
      } @else if (eventos().length) {
        <ul class="list">
          @for (e of eventos(); track e.id) {
            <li class="linha ev">
              <span class="ev__icone" [class]="'ev__icone ev__icone--' + e.acao"><p-icon [name]="icone(e.acao)" [size]="15" /></span>
              <div class="linha__main">
                <div class="linha__title ev__desc">{{ e.descricao }}</div>
                <div class="linha__meta">
                  <span class="badge badge--plain">{{ rotulo(e.acao) }}</span>
                  <span>{{ e.usuario_nome }}</span>
                  <span>{{ e.criado_em | dataBr: true }}</span>
                  @if (e.ip) { <span class="hash">{{ e.ip }}</span> }
                  @if (mostrarEmpreendimento() && e.empreendimento) {
                    <a [routerLink]="['/empreendimentos', e.empreendimento]" class="meta-item"><p-icon name="predio" [size]="13" />{{ e.empreendimento_nome }}</a>
                  }
                </div>
                @if (e.antes || e.depois) {
                  <button type="button" class="btn btn--ghost btn--sm mt-2" (click)="alternar(e.id)" [attr.aria-expanded]="aberto() === e.id">
                    {{ aberto() === e.id ? 'Ocultar' : 'Ver' }} antes e depois
                  </button>
                  @if (aberto() === e.id) {
                    <div class="diff">
                      <table class="table">
                        <thead><tr><th>Campo</th><th>Antes</th><th>Depois</th></tr></thead>
                        <tbody>
                          @for (c of campos(e); track c.campo) {
                            <tr [class.mudou]="c.mudou"><td class="mono xsmall">{{ c.campo }}</td><td class="small">{{ c.antes }}</td><td class="small">{{ c.depois }}</td></tr>
                          }
                        </tbody>
                      </table>
                    </div>
                  }
                }
              </div>
            </li>
          }
        </ul>
      } @else {
        <p-empty icone="historico" titulo="Nenhum evento" texto="Nada registrado para os filtros atuais." />
      }
    </section>
  `,
  styles: `
    .ev__icone { width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center; background: var(--canvas-strong); color: var(--ink-500); flex: none; }
    .ev__icone--conclusao, .ev__icone--decisao { background: var(--ok-50); color: var(--ok-700); }
    .ev__icone--exigencia, .ev__icone--cancelamento { background: var(--risk-50); color: var(--risk-700); }
    .ev__icone--criacao, .ev__icone--nova_versao { background: var(--brand-50); color: var(--brand-600); }
    .ev__desc { font-weight: 520; }
    .diff { margin-top: 8px; border: 1px solid var(--line-200); border-radius: var(--radius-sm); overflow: auto; max-height: 320px; }
    .diff td { padding: 6px 10px; word-break: break-word; }
    .diff th { padding: 6px 10px; }
    tr.mudou td { background: var(--warn-50); }
  `,
})
export class EventosLista {
  readonly eventos = input.required<Evento[]>();
  readonly carregando = input(false);
  readonly mostrarEmpreendimento = input(true);
  protected readonly aberto = signal<number | null>(null);

  protected icone(acao: string): string {
    return ICONE_ACAO[acao] ?? 'info';
  }

  protected rotulo(acao: string): string {
    return (ACOES_HISTORICO as Record<string, string | undefined>)[acao] ?? acao;
  }

  protected alternar(id: number): void {
    this.aberto.set(this.aberto() === id ? null : id);
  }

  protected campos(e: Evento): { campo: string; antes: string; depois: string; mudou: boolean }[] {
    const a = e.antes ?? {};
    const d = e.depois ?? {};
    const chaves = [...new Set([...Object.keys(a), ...Object.keys(d)])];
    const fmt = (v: unknown): string => (v === null || v === undefined || v === '' ? '—' : typeof v === 'object' ? JSON.stringify(v) : String(v));
    return chaves
      .map(c => ({ campo: c, antes: fmt(a[c]), depois: fmt(d[c]), mudou: JSON.stringify(a[c]) !== JSON.stringify(d[c]) }))
      .sort((x, y) => Number(y.mudou) - Number(x.mudou));
  }
}
