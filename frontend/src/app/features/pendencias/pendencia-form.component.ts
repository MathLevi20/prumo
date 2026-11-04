import { ChangeDetectionStrategy, Component, effect, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { Api, lerErro } from '../../core/api.service';
import { Apoio } from '../../core/apoio.service';
import { ORIGENS, PRIORIDADES } from '../../core/labels';
import { Etapa, Pendencia } from '../../core/models';
import { Toasts } from '../../core/toast.service';
import { Icon } from '../../shared/icon.component';
import { Modal } from '../../shared/ui';

interface FormPendencia {
  titulo: string; descricao: string; origem: string; fundamento: string; etapa: number | null;
  responsavel: string; prazo: string; prioridade: string; impeditiva: boolean; proxima_providencia: string;
}

const VAZIO = (): FormPendencia => ({
  titulo: '', descricao: '', origem: 'consultoria', fundamento: '', etapa: null, responsavel: '', prazo: '',
  prioridade: 'media', impeditiva: false, proxima_providencia: '',
});

/** Criar ou editar pendência. Responsável unificado: equipe (usuario:ID), participante (pessoa:ID) ou órgão (orgao:ID). */
@Component({
  selector: 'p-pendencia-form',
  imports: [FormsModule, Modal, Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p-modal [aberto]="aberto()" [titulo]="editar() ? 'Editar pendência' : 'Nova pendência'"
             subtitulo="Toda pendência responde: de onde veio, o que fundamenta, quem age, até quando e o que fazer agora."
             tamanho="lg" (fechar)="fechar.emit()">
      <form id="form-pendencia" class="form-grid" (ngSubmit)="salvar()" novalidate>
        @if (erro()) {
          <div class="callout callout--risk span-2" role="alert"><p-icon name="alerta-circulo" [size]="16" /><span>{{ erro() }}</span></div>
        }
        <div class="field span-2">
          <label class="field__label" for="pf-titulo">O que precisa ser feito<span class="req">*</span></label>
          <input id="pf-titulo" name="titulo" class="input" [class.is-invalid]="campos()['titulo']" [(ngModel)]="f.titulo" maxlength="250"
                 placeholder="Ex.: Enviar ECF 2025 com recibo de entrega" />
          @if (campos()['titulo']) { <span class="field__error">{{ campos()['titulo'] }}</span> }
        </div>
        <div class="field">
          <label class="field__label" for="pf-origem">Origem<span class="req">*</span></label>
          <select id="pf-origem" name="origem" class="select" [(ngModel)]="f.origem">
            @for (o of origens; track o.valor) { <option [value]="o.valor">{{ o.nome }}</option> }
          </select>
        </div>
        <div class="field">
          <label class="field__label" for="pf-fund">Fundamento<span class="req">*</span></label>
          <input id="pf-fund" name="fundamento" class="input" [class.is-invalid]="campos()['fundamento']" [(ngModel)]="f.fundamento"
                 placeholder="Ofício, item do checklist, ata, protocolo…" />
          @if (campos()['fundamento']) { <span class="field__error">{{ campos()['fundamento'] }}</span> }
        </div>
        <div class="field">
          <label class="field__label" for="pf-resp">Responsável</label>
          <select id="pf-resp" name="responsavel" class="select" [(ngModel)]="f.responsavel">
            <option value="">— Sem responsável —</option>
            <optgroup label="Equipe e profissionais">
              @for (u of apoio.equipe(); track u.id) { <option [value]="'usuario:' + u.id">{{ u.nome }}</option> }
            </optgroup>
            <optgroup label="Participantes">
              @for (p of apoio.pessoas(); track p.id) { <option [value]="'pessoa:' + p.id">{{ p.nome }} · {{ p.atuacao_label }}</option> }
            </optgroup>
            <optgroup label="Órgãos">
              @for (o of apoio.orgaos(); track o.id) { <option [value]="'orgao:' + o.id">{{ o.nome }}</option> }
            </optgroup>
          </select>
          @if (!f.responsavel) { <span class="field__hint text-warn">Pendências sem dono são um dos indicadores do piloto.</span> }
        </div>
        <div class="field">
          <label class="field__label" for="pf-prazo">Prazo</label>
          <input id="pf-prazo" name="prazo" type="date" class="input" [(ngModel)]="f.prazo" />
        </div>
        <div class="field">
          <label class="field__label" for="pf-prio">Prioridade</label>
          <select id="pf-prio" name="prioridade" class="select" [(ngModel)]="f.prioridade">
            @for (o of prioridades; track o.valor) { <option [value]="o.valor">{{ o.nome }}</option> }
          </select>
        </div>
        <div class="field">
          <label class="field__label" for="pf-etapa">Etapa relacionada</label>
          <select id="pf-etapa" name="etapa" class="select" [(ngModel)]="f.etapa">
            <option [ngValue]="null">— Nenhuma —</option>
            @for (e of etapas(); track e.id) { <option [ngValue]="e.id">{{ e.codigo }} · {{ e.nome }}</option> }
          </select>
        </div>
        <div class="field span-2">
          <label class="field__label" for="pf-prox">Próxima providência<span class="req">*</span></label>
          <input id="pf-prox" name="proxima" class="input" [class.is-invalid]="campos()['proxima_providencia']" [(ngModel)]="f.proxima_providencia" maxlength="300"
                 placeholder="Texto curto usado no painel, relatórios e WhatsApp" />
          @if (campos()['proxima_providencia']) { <span class="field__error">{{ campos()['proxima_providencia'] }}</span> }
        </div>
        <div class="field span-2">
          <label class="field__label" for="pf-desc">Detalhes</label>
          <textarea id="pf-desc" name="descricao" class="textarea" [(ngModel)]="f.descricao" rows="3"></textarea>
        </div>
        <label class="check span-2">
          <input type="checkbox" name="impeditiva" [(ngModel)]="f.impeditiva" />
          <span><strong>Impede o avanço do empreendimento</strong><small>Pendências impeditivas vão para o topo do painel e do relatório.</small></span>
        </label>
      </form>
      <ng-container ngProjectAs="[rodape]">
        <button type="button" class="btn" (click)="fechar.emit()">Cancelar</button>
        <button type="submit" form="form-pendencia" class="btn btn--primary" [disabled]="enviando()">
          @if (enviando()) { <span class="spinner"></span> } {{ editar() ? 'Salvar alterações' : 'Criar pendência' }}
        </button>
      </ng-container>
    </p-modal>
  `,
})
export class PendenciaForm {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  protected readonly apoio = inject(Apoio);

  readonly aberto = input(false);
  readonly empreendimento = input.required<number>();
  readonly etapas = input<Etapa[]>([]);
  readonly editar = input<Pendencia | null>(null);
  readonly reuniao = input<number | null>(null);
  readonly etapaInicial = input<number | null>(null);
  readonly fechar = output<void>();
  readonly salvo = output<Pendencia>();

  protected readonly origens = ORIGENS;
  protected readonly prioridades = PRIORIDADES;
  protected f: FormPendencia = VAZIO();
  protected readonly enviando = signal(false);
  protected readonly erro = signal('');
  protected readonly campos = signal<Record<string, string>>({});

  constructor() {
    this.apoio.carregar('equipe', 'pessoas', 'orgaos');
    effect(() => {
      if (!this.aberto()) return;
      const p = this.editar();
      this.erro.set('');
      this.campos.set({});
      this.f = p
        ? {
            titulo: p.titulo, descricao: p.descricao, origem: p.origem, fundamento: p.fundamento, etapa: p.etapa,
            responsavel: p.responsavel_chave === 'sem' ? '' : p.responsavel_chave, prazo: p.prazo ?? '',
            prioridade: p.prioridade, impeditiva: p.impeditiva, proxima_providencia: p.proxima_providencia,
          }
        : { ...VAZIO(), etapa: this.etapaInicial(), origem: this.reuniao() ? 'reuniao' : 'consultoria' };
    });
  }

  protected salvar(): void {
    const [tipo, id] = this.f.responsavel ? this.f.responsavel.split(':') : ['', ''];
    const corpo = {
      empreendimento: this.empreendimento(),
      titulo: this.f.titulo.trim(),
      descricao: this.f.descricao,
      origem: this.f.origem,
      fundamento: this.f.fundamento.trim(),
      etapa: this.f.etapa,
      prazo: this.f.prazo || null,
      prioridade: this.f.prioridade,
      impeditiva: this.f.impeditiva,
      proxima_providencia: this.f.proxima_providencia.trim(),
      responsavel_usuario: tipo === 'usuario' ? Number(id) : null,
      responsavel_pessoa: tipo === 'pessoa' ? Number(id) : null,
      responsavel_orgao: tipo === 'orgao' ? Number(id) : null,
      ...(this.reuniao() && !this.editar() ? { reuniao: this.reuniao() } : {}),
    };
    this.enviando.set(true);
    const req = this.editar()
      ? this.api.patch<Pendencia>(`/pendencias/${this.editar()!.id}`, corpo)
      : this.api.post<Pendencia>('/pendencias', corpo);
    req.subscribe({
      next: p => {
        this.enviando.set(false);
        this.toasts.ok(this.editar() ? 'Pendência atualizada.' : 'Pendência criada.');
        this.salvo.emit(p);
      },
      error: e => {
        this.enviando.set(false);
        const { mensagem, campos } = lerErro(e);
        this.erro.set(mensagem);
        this.campos.set(campos);
      },
    });
  }
}
