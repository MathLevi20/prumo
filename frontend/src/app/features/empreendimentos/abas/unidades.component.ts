import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { Api, lerErro } from '../../../core/api.service';
import { Terreno, Tipologia, Unidade } from '../../../core/models';
import { Toasts } from '../../../core/toast.service';
import { Icon } from '../../../shared/icon.component';
import { Mapa, PontoMapa } from '../../../shared/mapa.component';
import { EmptyState, Modal, MoedaPipe } from '../../../shared/ui';
import { EmpreendimentoAtual } from '../empreendimento.store';

type Form = 'terreno' | 'tipologia' | 'lote' | null;

@Component({
  selector: 'p-aba-unidades',
  imports: [FormsModule, Icon, EmptyState, Modal, MoedaPipe, Mapa],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './unidades.component.html',
  styleUrl: './unidades.component.scss',
})
export class AbaUnidades {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  protected readonly atual = inject(EmpreendimentoAtual);

  protected readonly terrenos = signal<Terreno[]>([]);
  protected readonly tipologias = signal<Tipologia[]>([]);
  protected readonly unidades = signal<Unidade[]>([]);
  protected readonly form = signal<Form>(null);
  protected readonly erro = signal('');
  protected readonly unidadeAberta = signal<Unidade | null>(null);
  protected readonly editandoPoligono = signal<number | null>(null);
  protected readonly poligonoRascunho = signal<[number, number][]>([]);
  protected readonly poligonoJson = signal('');
  protected readonly salvandoPoligono = signal(false);
  protected dados: Record<string, unknown> = {};

  protected readonly pode = computed(() => this.atual.emp()?.pode_registrar ?? false);

  protected readonly pontoEmpreendimento = computed<PontoMapa[]>(() => {
    const e = this.atual.emp();
    if (!e || e.latitude === null || e.longitude === null) return [];
    return [{ id: e.id, nome: e.nome, lat: +e.latitude, lng: +e.longitude, tom: 'brand' }];
  });

  protected readonly andares = computed(() => {
    const mapa = new Map<string, Unidade[]>();
    for (const u of this.unidades()) {
      const chave = `${u.bloco || '—'}|${u.andar ?? 0}`;
      mapa.set(chave, [...(mapa.get(chave) ?? []), u]);
    }
    return [...mapa.entries()]
      .map(([k, us]) => ({ bloco: k.split('|')[0], andar: Number(k.split('|')[1]), unidades: us }))
      .sort((a, b) => a.bloco.localeCompare(b.bloco) || b.andar - a.andar);
  });

  protected readonly resumo = computed(() => {
    const l = this.unidades();
    const c = (s: string): number => l.filter(u => u.situacao === s).length;
    return { total: l.length, disponivel: c('disponivel'), reservada: c('reservada'), vendida: c('vendida'), repassada: c('repassada') };
  });

  protected readonly situacoes = [
    { valor: 'disponivel', nome: 'Disponível' },
    { valor: 'reservada', nome: 'Reservada' },
    { valor: 'vendida', nome: 'Vendida' },
    { valor: 'repassada', nome: 'Repassada' },
  ];

  constructor() {
    this.carregar();
  }

  private carregar(): void {
    const p = { empreendimento: this.atual.id() };
    this.api.get<Terreno[]>('/terrenos', p).subscribe(t => this.terrenos.set(t));
    this.api.get<Tipologia[]>('/tipologias', p).subscribe(t => this.tipologias.set(t));
    this.api.get<Unidade[]>('/unidades', p).subscribe(u => this.unidades.set(u));
  }

  protected abrir(form: Form, base: Record<string, unknown> = {}): void {
    const padrao: Record<Exclude<Form, null>, Record<string, unknown>> = {
      terreno: { endereco: this.atual.emp()?.endereco ?? '', matricula: '', cartorio: '', area_m2: '', forma_aquisicao: 'proprio', observacao: '' },
      tipologia: { nome: '', area_privativa_m2: '', quartos: '', valor_estimado: '' },
      lote: { bloco: 'A', andar_inicial: 1, andares: 4, por_andar: 4, tipologia: null },
    };
    this.dados = { ...padrao[form!], ...base };
    this.erro.set('');
    this.form.set(form);
  }

  protected salvar(): void {
    const emp = this.atual.id();
    const limpo = Object.fromEntries(Object.entries(this.dados).map(([k, v]) => [k, v === '' ? null : v]));
    let req;
    switch (this.form()) {
      case 'terreno': req = limpo['id'] ? this.api.patch(`/terrenos/${limpo['id']}`, limpo) : this.api.post('/terrenos', { ...limpo, empreendimento: emp }); break;
      case 'tipologia': req = this.api.post('/tipologias', { ...limpo, empreendimento: emp }); break;
      case 'lote': req = this.api.post('/unidades/lote', { ...limpo, empreendimento: emp }); break;
      default: return;
    }
    req.subscribe({
      next: () => { this.form.set(null); this.toasts.ok('Registro salvo.'); this.carregar(); },
      error: e => this.erro.set(lerErro(e).mensagem),
    });
  }

  protected mudarSituacao(u: Unidade, situacao: string): void {
    this.api.patch<Unidade>(`/unidades/${u.id}`, { situacao }).subscribe({
      next: nova => {
        this.unidades.update(l => l.map(x => (x.id === nova.id ? nova : x)));
        this.unidadeAberta.set(null);
        this.toasts.ok(`Unidade ${nova.identificacao}: ${nova.situacao_label}.`);
      },
      error: e => this.toasts.erro(lerErro(e).mensagem),
    });
  }

  protected iniciarDesenhoPoligono(t: Terreno): void {
    const base = t.poligono ? [...t.poligono] : [];
    this.poligonoRascunho.set(base);
    this.poligonoJson.set(JSON.stringify(base));
    this.editandoPoligono.set(t.id);
  }

  protected aoMudarPoligonoMapa(pts: [number, number][]): void {
    this.poligonoRascunho.set(pts);
    this.poligonoJson.set(JSON.stringify(pts));
  }

  protected aoMudarPoligonoJson(texto: string): void {
    this.poligonoJson.set(texto);
    try {
      const parsed = JSON.parse(texto);
      if (Array.isArray(parsed)) {
        const limpo: [number, number][] = parsed
          .filter(p => Array.isArray(p) && p.length >= 2 && !Number.isNaN(+p[0]) && !Number.isNaN(+p[1]))
          .map(p => [+Number(p[0]).toFixed(6), +Number(p[1]).toFixed(6)]);
        this.poligonoRascunho.set(limpo);
      }
    } catch {
      // ignora enquanto digita JSON incompleto
    }
  }

  protected demarcarAutomatico(t: Terreno): void {
    this.salvandoPoligono.set(true);
    this.api.post<Terreno>(`/terrenos/${t.id}/demarcar`, {}).subscribe({
      next: atualizado => {
        this.salvandoPoligono.set(false);
        this.terrenos.update(l => l.map(x => (x.id === atualizado.id ? atualizado : x)));
        this.editandoPoligono.set(null);
        this.toasts.ok(`Polígono georreferenciado demarcado (${atualizado.area_calculada_m2} m²).`);
        this.atual.alterado();
      },
      error: e => {
        this.salvandoPoligono.set(false);
        this.toasts.erro(lerErro(e).mensagem);
      },
    });
  }

  protected salvarPoligono(t: Terreno): void {
    const poli = this.poligonoRascunho();
    if (poli.length > 0 && poli.length < 3) {
      this.toasts.erro('Clique em pelo menos 3 vértices no mapa para fechar o polígono.');
      return;
    }
    this.salvandoPoligono.set(true);
    this.api.patch<Terreno>(`/terrenos/${t.id}`, { poligono: poli }).subscribe({
      next: atualizado => {
        this.salvandoPoligono.set(false);
        this.terrenos.update(l => l.map(x => (x.id === atualizado.id ? atualizado : x)));
        this.editandoPoligono.set(null);
        this.toasts.ok('Polígono georreferenciado salvo e área recalculada.');
        this.atual.alterado();
      },
      error: e => {
        this.salvandoPoligono.set(false);
        this.toasts.erro(lerErro(e).mensagem);
      },
    });
  }
}
