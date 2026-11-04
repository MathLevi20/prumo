import { Injectable, inject, signal } from '@angular/core';

import { Api } from './api.service';
import { Auth } from './auth.service';
import { Empresa, MembroEquipe, Modalidade, ModeloJornada, Orgao, Pessoa, TipoDocumento } from './models';

/** Cadastros de apoio usados em formulários, carregados uma vez e mantidos em memória. */
@Injectable({ providedIn: 'root' })
export class Apoio {
  private readonly api = inject(Api);
  private readonly auth = inject(Auth);
  /** Listas disponíveis apenas para a equipe interna (a API responde 403 aos demais perfis). */
  private readonly internas = new Set(['equipe', 'pessoas', 'empresas']);

  readonly orgaos = signal<Orgao[]>([]);
  readonly modalidades = signal<Modalidade[]>([]);
  readonly tipos = signal<TipoDocumento[]>([]);
  readonly modelos = signal<ModeloJornada[]>([]);
  readonly equipe = signal<MembroEquipe[]>([]);
  readonly pessoas = signal<Pessoa[]>([]);
  readonly empresas = signal<Empresa[]>([]);

  private carregados = new Set<string>();

  carregar(...quais: ('orgaos' | 'modalidades' | 'tipos' | 'modelos' | 'equipe' | 'pessoas' | 'empresas')[]): void {
    for (const q of quais) {
      if (this.carregados.has(q) || (this.internas.has(q) && !this.auth.interno())) continue;
      this.carregados.add(q);
      this.recarregar(q);
    }
  }

  recarregar(q: 'orgaos' | 'modalidades' | 'tipos' | 'modelos' | 'equipe' | 'pessoas' | 'empresas'): void {
    const fim = (): void => { this.carregados.delete(q); };
    switch (q) {
      case 'orgaos': this.api.get<Orgao[]>('/orgaos').subscribe({ next: v => this.orgaos.set(v), error: fim }); break;
      case 'modalidades': this.api.get<Modalidade[]>('/modalidades').subscribe({ next: v => this.modalidades.set(v), error: fim }); break;
      case 'tipos': this.api.get<TipoDocumento[]>('/tipos-documento').subscribe({ next: v => this.tipos.set(v), error: fim }); break;
      case 'modelos': this.api.get<ModeloJornada[]>('/modelos-jornada').subscribe({ next: v => this.modelos.set(v), error: fim }); break;
      case 'equipe': this.api.get<MembroEquipe[]>('/equipe').subscribe({ next: v => this.equipe.set(v), error: fim }); break;
      case 'pessoas': this.api.get<Pessoa[]>('/pessoas').subscribe({ next: v => this.pessoas.set(v), error: fim }); break;
      case 'empresas': this.api.get<Empresa[]>('/empresas').subscribe({ next: v => this.empresas.set(v), error: fim }); break;
    }
  }
}
