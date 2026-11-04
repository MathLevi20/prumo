import { DOCUMENT } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  Pipe,
  PipeTransform,
  computed,
  effect,
  inject,
  input,
  output,
  viewChild,
} from '@angular/core';

import { rotulo } from '../core/labels';
import { Toasts } from '../core/toast.service';
import { Icon } from './icon.component';

// ---------------------------------------------------------------------------
// Selo de situação
// ---------------------------------------------------------------------------
@Component({
  selector: 'p-status',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<span class="badge" [class]="'badge badge--' + r().tom">{{ r().label }}</span>`,
})
export class StatusBadge {
  readonly tipo = input.required<string>();
  readonly valor = input<string | null | undefined>();
  protected readonly r = computed(() => rotulo(this.tipo(), this.valor()));
}

// ---------------------------------------------------------------------------
// Estado vazio
// ---------------------------------------------------------------------------
@Component({
  selector: 'p-empty',
  imports: [Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="vazio" [class.vazio--compacto]="compacto()">
      <div class="vazio__icone"><p-icon [name]="icone()" [size]="compacto() ? 20 : 24" /></div>
      <p class="vazio__titulo">{{ titulo() }}</p>
      @if (texto()) { <p class="vazio__texto">{{ texto() }}</p> }
      <ng-content />
    </div>
  `,
  styles: `
    .vazio { display: flex; flex-direction: column; align-items: center; text-align: center; gap: 6px; padding: 40px 20px; }
    .vazio--compacto { padding: 24px 16px; }
    .vazio__icone { width: 48px; height: 48px; border-radius: 12px; display: grid; place-items: center; background: var(--brand-50); color: var(--brand-600); margin-bottom: 6px; }
    .vazio--compacto .vazio__icone { width: 40px; height: 40px; }
    .vazio__titulo { font-weight: 600; color: var(--ink-900); }
    .vazio__texto { color: var(--ink-500); font-size: var(--text-sm); max-width: 44ch; }
    :host ::ng-deep .btn { margin-top: 10px; }
  `,
})
export class EmptyState {
  readonly titulo = input.required<string>();
  readonly texto = input<string>('');
  readonly icone = input('check-circulo');
  readonly compacto = input(false);
}

// ---------------------------------------------------------------------------
// Modal / painel lateral acessível (role=dialog, foco preso, Esc fecha)
// ---------------------------------------------------------------------------
@Component({
  selector: 'p-modal',
  imports: [Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '(document:keydown.escape)': 'aberto() && fechar.emit()' },
  template: `
    @if (aberto()) {
      <div class="fundo" (click)="fechar.emit()" aria-hidden="true"></div>
      <div #caixa class="caixa" [class]="'caixa caixa--' + variante() + ' caixa--' + tamanho()" role="dialog" aria-modal="true"
           [attr.aria-labelledby]="idTitulo" tabindex="-1" (keydown)="prenderFoco($event)">
        <header class="caixa__topo">
          <div class="grow">
            <h2 [id]="idTitulo">{{ titulo() }}</h2>
            @if (subtitulo()) { <p class="caixa__sub">{{ subtitulo() }}</p> }
          </div>
          <button type="button" class="btn btn--ghost btn--icon btn--sm" (click)="fechar.emit()" aria-label="Fechar">
            <p-icon name="fechar" />
          </button>
        </header>
        <div class="caixa__corpo"><ng-content /></div>
        <footer class="caixa__rodape"><ng-content select="[rodape]" /></footer>
      </div>
    }
  `,
  styles: `
    .fundo { position: fixed; inset: 0; background: rgba(15, 27, 45, .45); z-index: 60; animation: aparecer .15s ease; backdrop-filter: blur(2px); }
    .caixa { position: fixed; z-index: 61; background: var(--surface); box-shadow: var(--shadow-lg); display: flex; flex-direction: column; outline: none; }
    .caixa--dialogo { top: 50%; left: 50%; transform: translate(-50%, -50%); width: min(560px, calc(100vw - 32px)); max-height: calc(100vh - 48px); border-radius: var(--radius-lg); animation: subir .18s var(--ease); }
    .caixa--dialogo.caixa--lg { width: min(820px, calc(100vw - 32px)); }
    .caixa--dialogo.caixa--sm { width: min(440px, calc(100vw - 32px)); }
    .caixa--lateral { top: 0; right: 0; bottom: 0; width: min(560px, 100vw); animation: deslizar .22s var(--ease); }
    .caixa--lateral.caixa--lg { width: min(760px, 100vw); }
    .caixa__topo { display: flex; align-items: flex-start; gap: 12px; padding: 18px 20px 14px; border-bottom: 1px solid var(--line-100); }
    .caixa__topo h2 { font-size: var(--text-lg); }
    .caixa__sub { color: var(--ink-500); font-size: var(--text-sm); margin-top: 3px; }
    .caixa__corpo { padding: 20px; overflow-y: auto; flex: 1; }
    .caixa__rodape { display: flex; justify-content: flex-end; gap: 8px; padding: 12px 20px; border-top: 1px solid var(--line-100); background: var(--canvas); border-radius: 0 0 var(--radius-lg) var(--radius-lg); }
    .caixa__rodape:empty { display: none; }
    .caixa--lateral .caixa__rodape { border-radius: 0; }
    @media (max-width: 640px) { .caixa--dialogo { top: auto; bottom: 0; left: 0; transform: none; width: 100vw; border-radius: var(--radius-lg) var(--radius-lg) 0 0; max-height: 92vh; animation: subirMobile .2s var(--ease); } }
    @keyframes aparecer { from { opacity: 0; } }
    @keyframes subir { from { opacity: 0; transform: translate(-50%, -46%); } }
    @keyframes subirMobile { from { transform: translateY(30px); opacity: 0; } }
    @keyframes deslizar { from { transform: translateX(40px); opacity: 0; } }
  `,
})
export class Modal {
  private static seq = 0;
  private readonly doc = inject(DOCUMENT);
  readonly aberto = input(false);
  readonly titulo = input.required<string>();
  readonly subtitulo = input('');
  readonly variante = input<'dialogo' | 'lateral'>('dialogo');
  readonly tamanho = input<'sm' | 'md' | 'lg'>('md');
  readonly fechar = output<void>();
  protected readonly idTitulo = `modal-titulo-${++Modal.seq}`;
  private readonly caixa = viewChild<ElementRef<HTMLElement>>('caixa');
  private anterior: HTMLElement | null = null;

  constructor() {
    effect(() => {
      const el = this.caixa()?.nativeElement;
      if (this.aberto() && el) {
        this.anterior = this.doc.activeElement as HTMLElement;
        this.doc.body.style.overflow = 'hidden';
        setTimeout(() => {
          const alvo = el.querySelector<HTMLElement>('[autofocus], input:not([type=hidden]), select, textarea') ?? el;
          alvo.focus();
        });
      } else if (!this.aberto()) {
        this.doc.body.style.overflow = '';
        this.anterior?.focus?.();
        this.anterior = null;
      }
    });
  }

  protected prenderFoco(ev: KeyboardEvent): void {
    if (ev.key !== 'Tab') return;
    const el = this.caixa()?.nativeElement;
    if (!el) return;
    const focaveis = Array.from(el.querySelectorAll<HTMLElement>('a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])'));
    if (!focaveis.length) return;
    const primeiro = focaveis[0];
    const ultimo = focaveis[focaveis.length - 1];
    if (ev.shiftKey && this.doc.activeElement === primeiro) { ultimo.focus(); ev.preventDefault(); }
    else if (!ev.shiftKey && this.doc.activeElement === ultimo) { primeiro.focus(); ev.preventDefault(); }
  }
}

// ---------------------------------------------------------------------------
// Notificações
// ---------------------------------------------------------------------------
@Component({
  selector: 'p-toasts',
  imports: [Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="toasts" role="status" aria-live="polite">
      @for (t of toasts.itens(); track t.id) {
        <div class="toast" [class]="'toast toast--' + t.tipo">
          <p-icon [name]="t.tipo === 'ok' ? 'check-circulo' : t.tipo === 'erro' ? 'alerta-circulo' : 'info'" />
          <span class="grow">{{ t.texto }}</span>
          <button type="button" (click)="toasts.fechar(t.id)" aria-label="Fechar aviso"><p-icon name="fechar" [size]="14" /></button>
        </div>
      }
    </div>
  `,
  styles: `
    .toasts { position: fixed; bottom: 20px; right: 20px; z-index: 80; display: flex; flex-direction: column; gap: 8px; width: min(400px, calc(100vw - 32px)); }
    .toast { display: flex; align-items: flex-start; gap: 10px; padding: 12px 14px; border-radius: var(--radius); background: var(--ink-900); color: #fff; box-shadow: var(--shadow-lg); font-size: var(--text-base); animation: entrar .2s var(--ease); }
    .toast--ok p-icon:first-child { color: #6ee7a8; }
    .toast--erro { background: #7f1d1d; }
    .toast--info p-icon:first-child { color: #93c5fd; }
    .toast button { background: none; border: 0; color: rgba(255,255,255,.7); cursor: pointer; padding: 2px; }
    @keyframes entrar { from { opacity: 0; transform: translateY(10px); } }
    @media (max-width: 640px) { .toasts { left: 16px; right: 16px; bottom: 16px; width: auto; } }
  `,
})
export class ToastHost {
  protected readonly toasts = inject(Toasts);
}

// ---------------------------------------------------------------------------
// Barra de progresso
// ---------------------------------------------------------------------------
@Component({
  selector: 'p-progress',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="progress" [class.progress--ok]="valor() >= 100" role="progressbar" [attr.aria-valuenow]="valor()" aria-valuemin="0" aria-valuemax="100" [attr.aria-label]="rotulo()">
      <div class="progress__bar" [style.width.%]="valor()"></div>
    </div>
  `,
})
export class ProgressBar {
  readonly valor = input(0);
  readonly rotulo = input('Progresso');
}

// ---------------------------------------------------------------------------
// Pipes
// ---------------------------------------------------------------------------
const UM_DIA = 86_400_000;

function paraData(valor: string): Date {
  // datas "AAAA-MM-DD" são locais (sem fuso)
  return /^\d{4}-\d{2}-\d{2}$/.test(valor) ? new Date(valor + 'T00:00:00') : new Date(valor);
}

export function diasAte(valor: string | null | undefined): number | null {
  if (!valor) return null;
  const hoje = new Date();
  hoje.setHours(0, 0, 0, 0);
  const d = paraData(valor);
  d.setHours(0, 0, 0, 0);
  return Math.round((d.getTime() - hoje.getTime()) / UM_DIA);
}

/** "vence hoje", "em 3 dias", "atrasada há 4 dias" */
@Pipe({ name: 'prazo' })
export class PrazoPipe implements PipeTransform {
  transform(valor: string | null | undefined, vazio = 'Sem prazo'): string {
    const dias = diasAte(valor);
    if (dias === null) return vazio;
    if (dias === 0) return 'Hoje';
    if (dias === 1) return 'Amanhã';
    if (dias === -1) return 'Ontem';
    if (dias < 0) return `${-dias} dias em atraso`;
    if (dias <= 30) return `Em ${dias} dias`;
    return paraData(valor!).toLocaleDateString('pt-BR');
  }
}

@Pipe({ name: 'dataBr' })
export class DataBrPipe implements PipeTransform {
  transform(valor: string | null | undefined, comHora = false): string {
    if (!valor) return '—';
    const d = paraData(valor);
    return comHora
      ? d.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
      : d.toLocaleDateString('pt-BR');
  }
}

@Pipe({ name: 'relativo' })
export class RelativoPipe implements PipeTransform {
  transform(valor: string | null | undefined): string {
    if (!valor) return '—';
    const seg = (Date.now() - new Date(valor).getTime()) / 1000;
    if (seg < 60) return 'agora';
    if (seg < 3600) return `há ${Math.floor(seg / 60)} min`;
    if (seg < 86400) return `há ${Math.floor(seg / 3600)} h`;
    const dias = Math.floor(seg / 86400);
    if (dias < 30) return dias === 1 ? 'ontem' : `há ${dias} dias`;
    return new Date(valor).toLocaleDateString('pt-BR');
  }
}

@Pipe({ name: 'moeda' })
export class MoedaPipe implements PipeTransform {
  transform(valor: string | number | null | undefined): string {
    if (valor === null || valor === undefined || valor === '') return '—';
    return Number(valor).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 });
  }
}

@Pipe({ name: 'tamanho' })
export class TamanhoPipe implements PipeTransform {
  transform(bytes: number | null | undefined): string {
    if (!bytes) return '—';
    const un = ['B', 'KB', 'MB', 'GB'];
    let i = 0;
    let v = bytes;
    while (v >= 1024 && i < un.length - 1) { v /= 1024; i++; }
    return `${v.toLocaleString('pt-BR', { maximumFractionDigits: 1 })} ${un[i]}`;
  }
}

@Pipe({ name: 'doc' })
export class DocumentoPipe implements PipeTransform {
  /** Formata CPF/CNPJ */
  transform(v: string | null | undefined): string {
    if (!v) return '—';
    if (v.length === 14) return v.replace(/(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})/, '$1.$2.$3/$4-$5');
    if (v.length === 11) return v.replace(/(\d{3})(\d{3})(\d{3})(\d{2})/, '$1.$2.$3-$4');
    return v;
  }
}

/** Tom visual para um prazo */
export function tomPrazo(valor: string | null | undefined, aberta = true): 'risk' | 'warn' | 'neutral' {
  const d = diasAte(valor);
  if (!aberta || d === null) return 'neutral';
  if (d < 0) return 'risk';
  if (d <= 3) return 'warn';
  return 'neutral';
}

export const UI = [StatusBadge, EmptyState, Modal, ProgressBar, Icon, PrazoPipe, DataBrPipe, RelativoPipe, MoedaPipe, TamanhoPipe, DocumentoPipe];
