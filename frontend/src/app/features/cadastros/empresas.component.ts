import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';

import { Api, lerErro } from '../../core/api.service';
import { Apoio } from '../../core/apoio.service';
import { TIPOS_EMPRESA } from '../../core/labels';
import { Empresa } from '../../core/models';
import { Toasts } from '../../core/toast.service';
import { Icon } from '../../shared/icon.component';
import { DocumentoPipe, EmptyState, Modal } from '../../shared/ui';

@Component({
  selector: 'p-empresas',
  imports: [FormsModule, Icon, EmptyState, Modal, DocumentoPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="page">
      <header class="page-header">
        <div>
          <p class="page-header__eyebrow">Cadastros</p>
          <h1>Empresas</h1>
          <p class="page-header__desc">Incorporadoras, construtoras, SPEs e prestadoras. Cada empresa é cadastrada uma vez; seus documentos servem a todos os empreendimentos.</p>
        </div>
        <div class="page-header__actions">
          <button type="button" class="btn btn--primary" (click)="abrir()"><p-icon name="mais" [size]="16" /> Nova empresa</button>
        </div>
      </header>

      <div class="input-search mb-4" style="max-width: 420px">
        <p-icon name="busca" [size]="16" />
        <input type="search" class="input" placeholder="Razão social, nome fantasia ou CNPJ" aria-label="Buscar empresas" [ngModel]="busca()" (ngModelChange)="busca.set($event)" />
      </div>

      <section class="card card--flush">
        @if (filtradas().length) {
          <div class="table-wrap">
            <table class="table">
              <thead><tr><th>Empresa</th><th>Tipo</th><th class="hide-mobile">CNPJ</th><th class="hide-mobile">Município</th><th class="num">Empreend.</th></tr></thead>
              <tbody>
                @for (e of filtradas(); track e.id) {
                  <tr class="is-link" tabindex="0" (click)="ir(e.id)" (keydown.enter)="ir(e.id)">
                    <td><div class="cell-title">{{ e.nome_fantasia || e.razao_social }}</div>@if (e.nome_fantasia) { <div class="cell-sub">{{ e.razao_social }}</div> }</td>
                    <td><span class="badge badge--plain">{{ e.tipo_label }}</span></td>
                    <td class="hide-mobile mono small">{{ e.cnpj | doc }}</td>
                    <td class="hide-mobile">{{ e.municipio }}{{ e.uf ? '/' + e.uf : '' }}</td>
                    <td class="num">{{ e.total_empreendimentos }}</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        } @else {
          <p-empty icone="maleta" titulo="Nenhuma empresa encontrada" />
        }
      </section>
    </div>

    <p-modal [aberto]="aberto()" titulo="Nova empresa" subtitulo="CNPJ validado e único. Pode ficar em branco para SPE em constituição." tamanho="lg" (fechar)="aberto.set(false)">
      <form id="form-empresa" class="form-grid" (ngSubmit)="salvar()">
        @if (erro()) { <div class="callout callout--risk span-2" role="alert"><p-icon name="alerta-circulo" [size]="16" /><span>{{ erro() }}</span></div> }
        <div class="field span-2">
          <label class="field__label" for="em-rs">Razão social<span class="req">*</span></label>
          <input id="em-rs" name="rs" class="input" [class.is-invalid]="campos()['razao_social']" [(ngModel)]="f.razao_social" />
        </div>
        <div class="field">
          <label class="field__label" for="em-nf">Nome fantasia</label>
          <input id="em-nf" name="nf" class="input" [(ngModel)]="f.nome_fantasia" />
        </div>
        <div class="field">
          <label class="field__label" for="em-cnpj">CNPJ</label>
          <input id="em-cnpj" name="cnpj" class="input" inputmode="numeric" [class.is-invalid]="campos()['cnpj']" [(ngModel)]="f.cnpj" placeholder="00.000.000/0000-00" />
          @if (campos()['cnpj']) { <span class="field__error">{{ campos()['cnpj'] }}</span> }
        </div>
        <div class="field">
          <label class="field__label" for="em-tipo">Tipo<span class="req">*</span></label>
          <select id="em-tipo" name="tipo" class="select" [(ngModel)]="f.tipo">
            @for (t of tipos; track t.valor) { <option [value]="t.valor">{{ t.nome }}</option> }
          </select>
        </div>
        <div class="field">
          <label class="field__label" for="em-mun">Município / UF</label>
          <div class="row"><input id="em-mun" name="mun" class="input" [(ngModel)]="f.municipio" /><input name="uf" class="input" style="width: 70px" maxlength="2" [(ngModel)]="f.uf" aria-label="UF" /></div>
        </div>
        <div class="field">
          <label class="field__label" for="em-email">E-mail</label>
          <input id="em-email" name="email" type="email" class="input" [(ngModel)]="f.email" />
        </div>
        <div class="field">
          <label class="field__label" for="em-tel">Telefone</label>
          <input id="em-tel" name="tel" class="input" [(ngModel)]="f.telefone" />
        </div>
      </form>
      <ng-container ngProjectAs="[rodape]">
        <button type="button" class="btn" (click)="aberto.set(false)">Cancelar</button>
        <button type="submit" form="form-empresa" class="btn btn--primary" [disabled]="!f.razao_social">Cadastrar</button>
      </ng-container>
    </p-modal>
  `,
})
export class Empresas {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  private readonly router = inject(Router);
  private readonly apoio = inject(Apoio);

  protected readonly tipos = TIPOS_EMPRESA;
  protected readonly empresas = signal<Empresa[]>([]);
  protected readonly busca = signal('');
  protected readonly aberto = signal(false);
  protected readonly erro = signal('');
  protected readonly campos = signal<Record<string, string>>({});
  protected f = this.vazio();

  protected readonly filtradas = computed(() => {
    const t = this.busca().toLowerCase().replace(/[./-]/g, '');
    return this.empresas().filter(e => !t || `${e.razao_social} ${e.nome_fantasia} ${e.cnpj ?? ''}`.toLowerCase().includes(t));
  });

  constructor() {
    this.carregar();
    if (inject(ActivatedRoute).snapshot.queryParamMap.get('nova')) this.abrir();
  }

  private vazio() {
    return { razao_social: '', nome_fantasia: '', cnpj: '', tipo: 'incorporadora', municipio: 'Teresina', uf: 'PI', email: '', telefone: '' };
  }

  private carregar(): void {
    this.api.get<Empresa[]>('/empresas').subscribe(e => this.empresas.set(e));
  }

  protected ir(id: number): void {
    this.router.navigate(['/empresas', id]);
  }

  protected abrir(): void {
    this.f = this.vazio();
    this.erro.set('');
    this.campos.set({});
    this.aberto.set(true);
  }

  protected salvar(): void {
    this.api.post<Empresa>('/empresas', this.f).subscribe({
      next: e => {
        this.aberto.set(false);
        this.toasts.ok('Empresa cadastrada.');
        this.apoio.recarregar('empresas');
        this.router.navigate(['/empresas', e.id]);
      },
      error: err => { const { mensagem, campos } = lerErro(err); this.erro.set(mensagem); this.campos.set(campos); },
    });
  }
}
