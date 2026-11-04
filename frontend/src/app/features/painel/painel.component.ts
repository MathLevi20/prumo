import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';

import { Api } from '../../core/api.service';
import { Apoio } from '../../core/apoio.service';
import { Auth } from '../../core/auth.service';
import { FASES } from '../../core/labels';
import { ItemCarteira, MesaOrgao, Painel } from '../../core/models';
import { NotaConformidade } from '../../shared/conformidade.component';
import { Icon } from '../../shared/icon.component';
import { Mapa, PontoMapa } from '../../shared/mapa.component';
import { DataBrPipe, EmptyState, PrazoPipe, ProgressBar, tomPrazo } from '../../shared/ui';
import { PendenciaDetalhe } from '../pendencias/pendencia-detalhe.component';
import { PendenciaItem } from '../pendencias/pendencia-item.component';

@Component({
  selector: 'p-painel',
  imports: [FormsModule, RouterLink, Icon, EmptyState, ProgressBar, PrazoPipe, DataBrPipe, PendenciaItem, PendenciaDetalhe, Mapa, NotaConformidade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './painel.component.html',
})
export class PainelPage {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  protected readonly auth = inject(Auth);
  protected readonly apoio = inject(Apoio);

  protected readonly dados = signal<Painel | null>(null);
  protected readonly mesaOrgao = signal<MesaOrgao | null>(null);
  protected readonly mostrarMesaB2g = signal(false);
  protected readonly carregando = signal(true);
  protected readonly pendenciaAberta = signal<number | null>(null);
  protected readonly fases = FASES;

  // filtros da carteira
  protected readonly buscaCarteira = signal('');
  protected readonly fFase = signal('');
  protected readonly fResp = signal('');
  protected readonly fMunicipio = signal('');
  protected readonly fAtraso = signal(false);

  protected readonly saudacao = computed(() => {
    const h = new Date().getHours();
    const nome = this.auth.usuario()?.nome.split(' ')[0] ?? '';
    return `${h < 12 ? 'Bom dia' : h < 18 ? 'Boa tarde' : 'Boa noite'}, ${nome}`;
  });
  protected readonly hoje = new Date().toLocaleDateString('pt-BR', { weekday: 'long', day: 'numeric', month: 'long' });

  protected readonly municipios = computed(() => [...new Set((this.dados()?.carteira ?? []).map(c => c.municipio))].sort());
  protected readonly responsaveis = computed(() => {
    const m = new Map<number, string>();
    for (const c of this.dados()?.carteira ?? []) if (c.responsavel_interno_id) m.set(c.responsavel_interno_id, c.responsavel_interno!);
    return [...m.entries()].map(([id, nome]) => ({ id, nome }));
  });

  protected readonly carteira = computed(() => {
    const t = this.buscaCarteira().toLowerCase().trim();
    return (this.dados()?.carteira ?? []).filter(
      c =>
        (!t || `${c.nome} ${c.empresa} ${c.municipio}`.toLowerCase().includes(t)) &&
        (!this.fFase() || c.fase_atual === this.fFase()) &&
        (!this.fResp() || String(c.responsavel_interno_id) === this.fResp()) &&
        (!this.fMunicipio() || c.municipio === this.fMunicipio()) &&
        (!this.fAtraso() || c.atrasadas > 0),
    );
  });
  protected readonly pontos = computed<PontoMapa[]>(() =>
    (this.dados()?.carteira ?? [])
      .filter(c => c.latitude !== null && c.longitude !== null)
      .map(c => ({
        id: c.id, nome: c.nome, lat: c.latitude!, lng: c.longitude!,
        tom: c.impeditivas ? 'risk' : c.atrasadas ? 'warn' : 'ok',
        sub: `${c.fase_atual_nome} · ${c.progresso.percentual}% · conformidade ${c.conformidade.nota}`,
      })),
  );
  protected readonly ranking = computed(() => [...(this.dados()?.carteira ?? [])].sort((a, b) => a.conformidade.nota - b.conformidade.nota));
  protected readonly mediaConformidade = computed(() => {
    const l = this.dados()?.carteira ?? [];
    return l.length ? Math.round(l.reduce((s, c) => s + c.conformidade.nota, 0) / l.length) : 0;
  });
  protected readonly emConformidade = computed(() => (this.dados()?.carteira ?? []).filter(c => c.conformidade.faixa === 'boa').length);
  protected readonly semLocal = computed(() => (this.dados()?.carteira ?? []).filter(c => c.latitude === null).length);

  protected irPara(id: number): void {
    this.router.navigate(['/empreendimentos', id]);
  }

  protected readonly filtrando = computed(
    () => !!(this.buscaCarteira().trim() || this.fFase() || this.fResp() || this.fMunicipio() || this.fAtraso()),
  );

  constructor() {
    if (this.auth.usuario()?.papel === 'orgao') {
      this.mostrarMesaB2g.set(true);
    }
    this.carregar();
  }

  protected carregar(): void {
    this.api.get<Painel>('/painel').subscribe({
      next: d => { this.dados.set(d); this.carregando.set(false); },
      error: () => this.carregando.set(false),
    });
    this.api.get<MesaOrgao>('/mesa-orgao').subscribe({
      next: m => this.mesaOrgao.set(m),
    });
  }

  protected urlPacoteProtocolo(empId: number, protoId: number): string {
    return this.api.url(`/empreendimentos/${empId}/pacote-dossie?protocolo=${protoId}`);
  }

  protected limparFiltros(): void {
    this.buscaCarteira.set(''); this.fFase.set(''); this.fResp.set(''); this.fMunicipio.set(''); this.fAtraso.set(false);
  }

  protected abrir(c: ItemCarteira): void {
    this.router.navigate(['/empreendimentos', c.id]);
  }

  protected tom(prazo: string | null): string {
    return tomPrazo(prazo);
  }

  protected exportar(): string {
    return this.api.url('/exportar/carteira.csv');
  }
}
