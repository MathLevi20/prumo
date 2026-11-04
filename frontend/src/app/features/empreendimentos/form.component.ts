import { ChangeDetectionStrategy, Component, computed, effect, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';

import { Api, lerErro } from '../../core/api.service';
import { Apoio } from '../../core/apoio.service';
import { CARACTERISTICAS } from '../../core/labels';
import { Empreendimento, EtapaModelo } from '../../core/models';
import { Toasts } from '../../core/toast.service';
import { Icon } from '../../shared/icon.component';
import { Mapa } from '../../shared/mapa.component';

type Carac = 'financiamento_caixa' | 'possui_spe' | 'terreno_proprio' | 'terreno_a_regularizar' | 'patrimonio_afetacao' | 'usa_bim';

interface FormEmp {
  nome: string; empresa: number | null; modalidade: number | null; modelo_jornada: number | null; municipio: string; uf: string;
  endereco: string; responsavel_interno: number | null; situacao: string; vgv_estimado: string; unidades_previstas: string;
  descricao: string; financiamento_caixa: boolean; possui_spe: boolean; terreno_proprio: boolean;
  terreno_a_regularizar: boolean; patrimonio_afetacao: boolean; usa_bim: boolean;
  latitude: number | null; longitude: number | null;
}

const APLICA: Record<string, (f: FormEmp) => boolean> = {
  sempre: () => true,
  se_spe: f => f.possui_spe,
  se_terreno_terceiro: f => !f.terreno_proprio,
  se_financiamento: f => f.financiamento_caixa,
  se_regularizar: f => f.terreno_a_regularizar,
  se_afetacao: f => f.patrimonio_afetacao,
};

@Component({
  selector: 'p-form-empreendimento',
  imports: [FormsModule, RouterLink, Icon, Mapa],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './form.component.html',
  styleUrl: './form.component.scss',
})
export class FormEmpreendimento {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly toasts = inject(Toasts);
  protected readonly apoio = inject(Apoio);

  readonly id = input<string>();
  protected readonly editando = computed(() => !!this.id());
  protected readonly caracteristicas = CARACTERISTICAS;

  protected f = signal<FormEmp>({
    nome: '', empresa: null, modalidade: null, modelo_jornada: null, municipio: 'Teresina', uf: 'PI', endereco: '',
    responsavel_interno: null, situacao: 'ativo', vgv_estimado: '', unidades_previstas: '', descricao: '',
    financiamento_caixa: true, possui_spe: false, terreno_proprio: false, terreno_a_regularizar: false, patrimonio_afetacao: false,
    usa_bim: false, latitude: null, longitude: null,
  });
  protected readonly posicao = computed(() => {
    const f = this.f();
    return f.latitude !== null && f.longitude !== null ? { lat: f.latitude, lng: f.longitude } : null;
  });
  private original: FormEmp | null = null;
  protected readonly etapasModelo = signal<EtapaModelo[]>([]);
  protected readonly enviando = signal(false);
  protected readonly erro = signal('');
  protected readonly campos = signal<Record<string, string>>({});

  protected readonly modelosAtivos = computed(() => this.apoio.modelos().filter(m => m.situacao === 'ativo'));

  protected readonly previa = computed(() => {
    const f = this.f();
    const etapas = this.etapasModelo();
    const nsa = etapas.filter(e => !APLICA[e.condicao]?.(f));
    return { total: etapas.length, aplicaveis: etapas.length - nsa.length, nsa };
  });

  protected readonly mudouCaracteristica = computed(() => {
    if (!this.original) return false;
    const f = this.f();
    return CARACTERISTICAS.some(c => f[c.campo as Carac] !== this.original![c.campo as Carac]);
  });

  constructor() {
    this.apoio.carregar('empresas', 'modalidades', 'modelos', 'equipe');
    effect(() => {
      const id = this.id();
      if (id) {
        this.api.get<Empreendimento>(`/empreendimentos/${id}`).subscribe(e => {
          const f: FormEmp = {
            nome: e.nome, empresa: e.empresa, modalidade: e.modalidade, modelo_jornada: e.modelo_jornada, municipio: e.municipio,
            uf: e.uf, endereco: e.endereco, responsavel_interno: e.responsavel_interno, situacao: e.situacao,
            vgv_estimado: e.vgv_estimado ?? '', unidades_previstas: e.unidades_previstas?.toString() ?? '', descricao: e.descricao,
            financiamento_caixa: e.financiamento_caixa, possui_spe: e.possui_spe, terreno_proprio: e.terreno_proprio,
            terreno_a_regularizar: e.terreno_a_regularizar, patrimonio_afetacao: e.patrimonio_afetacao, usa_bim: e.usa_bim,
            latitude: e.latitude !== null ? Number(e.latitude) : null, longitude: e.longitude !== null ? Number(e.longitude) : null,
          };
          this.original = { ...f };
          this.f.set(f);
          this.carregarEtapas(e.modelo_jornada);
        });
      }
    });
    effect(() => {
      const ativos = this.modelosAtivos();
      if (!this.id() && !this.f().modelo_jornada && ativos.length) {
        this.atualizar('modelo_jornada', ativos[0].id);
      }
    });
  }

  protected atualizar<K extends keyof FormEmp>(campo: K, valor: FormEmp[K]): void {
    this.f.update(f => ({ ...f, [campo]: valor }));
    if (campo === 'modelo_jornada' && valor) this.carregarEtapas(valor as number);
    if (campo === 'modalidade' && !this.editando()) {
      const m = this.apoio.modalidades().find(x => x.id === Number(valor));
      if (m) this.f.update(f => ({ ...f, financiamento_caixa: m.financiamento_caixa }));
    }
    if (campo === 'empresa' && !this.editando()) {
      const emp = this.apoio.empresas().find(x => x.id === Number(valor));
      if (emp?.tipo === 'spe') this.f.update(f => ({ ...f, possui_spe: true }));
    }
  }

  protected moverMapa(p: { lat: number; lng: number }): void {
    this.f.update(f => ({ ...f, latitude: p.lat, longitude: p.lng }));
  }

  protected coordenada(campo: 'latitude' | 'longitude', valor: string): void {
    const n = valor === '' ? null : Number(String(valor).replace(',', '.'));
    this.f.update(f => ({ ...f, [campo]: n !== null && Number.isFinite(n) ? n : null }));
  }

  protected alternar(campo: string): void {
    const c = campo as Carac;
    this.f.update(f => ({ ...f, [c]: !f[c] }));
  }

  protected valor(campo: string): boolean {
    return this.f()[campo as Carac];
  }

  /** Aceita "38.400.000,00" (formato brasileiro) e "38400000.00" (formato da API). */
  private numero(valor: string): string | null {
    const v = String(valor ?? '').trim();
    if (!v) return null;
    return v.includes(',') ? v.replace(/\./g, '').replace(',', '.') : v;
  }

  private carregarEtapas(modeloId: number): void {
    this.api.get<EtapaModelo[]>(`/modelos-jornada/${modeloId}/etapas`).subscribe(e => this.etapasModelo.set(e));
  }

  protected salvar(): void {
    const f = this.f();
    const corpo: Record<string, unknown> = {
      ...f,
      vgv_estimado: this.numero(f.vgv_estimado),
      unidades_previstas: f.unidades_previstas === '' ? null : Number(f.unidades_previstas),
    };
    if (this.editando()) delete corpo['modelo_jornada'];
    this.enviando.set(true);
    this.erro.set('');
    const req = this.editando()
      ? this.api.patch<Empreendimento>(`/empreendimentos/${this.id()}`, corpo)
      : this.api.post<Empreendimento>('/empreendimentos', corpo);
    req.subscribe({
      next: e => {
        this.toasts.ok(this.editando() ? 'Empreendimento atualizado.' : `Empreendimento criado com ${this.previa().total} etapas.`);
        this.router.navigate(['/empreendimentos', e.id, this.editando() ? 'resumo' : 'jornada']);
      },
      error: err => {
        this.enviando.set(false);
        const { mensagem, campos } = lerErro(err);
        this.erro.set(mensagem);
        this.campos.set(campos);
        window.scrollTo({ top: 0, behavior: 'smooth' });
      },
    });
  }
}
