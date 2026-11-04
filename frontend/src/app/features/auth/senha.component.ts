import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { Api, lerErro } from '../../core/api.service';
import { Auth } from '../../core/auth.service';
import { Usuario } from '../../core/models';
import { Toasts } from '../../core/toast.service';
import { Icon } from '../../shared/icon.component';

/** Formulário de senha: primeiro acesso (senha provisória) e troca comum. */
@Component({
  selector: 'p-form-senha',
  imports: [FormsModule, Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <form (ngSubmit)="salvar()" class="flex flex-col gap-4" novalidate>
      @if (erro()) {
        <div class="callout callout--risk" role="alert"><p-icon name="alerta-circulo" [size]="16" /><span>{{ erro() }}</span></div>
      }
      @if (exigirAtual()) {
        <div class="field">
          <label class="field__label" for="atual">Senha atual</label>
          <input id="atual" name="atual" type="password" class="input" autocomplete="current-password" [(ngModel)]="atual" />
        </div>
      }
      <div class="field">
        <label class="field__label" for="nova">Nova senha</label>
        <input id="nova" name="nova" type="password" class="input" autocomplete="new-password" [ngModel]="nova()" (ngModelChange)="nova.set($event)" aria-describedby="regras-senha" />
        <div class="mt-1 grid grid-cols-4 gap-1" aria-hidden="true">
          @for (i of [1, 2, 3, 4]; track i) {
            <span class="h-1 rounded-full transition-colors" [class]="i <= nivel() ? corNivel() : 'bg-ink-200'"></span>
          }
        </div>
      </div>
      <div class="field">
        <label class="field__label" for="confirma">Confirme a nova senha</label>
        <input id="confirma" name="confirma" type="password" class="input" autocomplete="new-password" [ngModel]="confirma()" (ngModelChange)="confirma.set($event)" />
      </div>
      <ul class="grid gap-1.5 sm:grid-cols-2" id="regras-senha">
        @for (r of regras(); track r.texto) {
          <li class="flex items-center gap-2 text-[0.8125rem]" [class]="r.ok ? 'text-emerald-700' : 'text-ink-500'">
            <p-icon [name]="r.ok ? 'check-circulo' : 'alerta-circulo'" [size]="15" />{{ r.texto }}
          </li>
        }
      </ul>
      <p class="text-xs text-ink-500">Dica: uma frase de 3 ou 4 palavras funciona bem e é fácil de lembrar.</p>
      <button type="submit" class="btn btn--primary btn--lg" [disabled]="!valida() || enviando()">
        @if (enviando()) { <span class="spinner"></span> } Salvar senha
      </button>
    </form>
  `,
})
export class FormSenha {
  private readonly auth = inject(Auth);
  private readonly router = inject(Router);
  private readonly toasts = inject(Toasts);
  readonly exigirAtual = input(false);
  readonly destino = input<string | null>(null);

  protected atual = '';
  protected readonly nova = signal('');
  protected readonly confirma = signal('');
  protected readonly enviando = signal(false);
  protected readonly erro = signal('');

  protected readonly regras = computed(() => {
    const s = this.nova();
    const u = this.auth.usuario();
    const partes = [u?.nome ?? '', u?.email.split('@')[0] ?? ''].flatMap(p => p.toLowerCase().split(/\s+/)).filter(p => p.length > 3);
    return [
      { texto: 'Pelo menos 12 caracteres', ok: s.length >= 12 },
      { texto: 'Não é só de números', ok: s.length > 0 && !/^\d+$/.test(s) },
      { texto: 'Não usa seu nome ou e-mail', ok: s.length > 0 && !partes.some(p => s.toLowerCase().includes(p)) },
      { texto: 'As duas senhas conferem', ok: s.length > 0 && s === this.confirma() },
    ];
  });

  protected readonly nivel = computed(() => {
    const s = this.nova();
    if (!s) return 0;
    let n = 0;
    if (s.length >= 12) n++;
    if (s.length >= 16) n++;
    if (/[A-Z]/.test(s) && /[a-z]/.test(s)) n++;
    if (/[\d\W_]/.test(s) || s.includes(' ')) n++;
    return Math.max(1, Math.min(4, n));
  });
  protected readonly corNivel = computed(() => ['bg-red-600', 'bg-brass-500', 'bg-brand-500', 'bg-emerald-600'][this.nivel() - 1] ?? 'bg-ink-200');
  protected readonly valida = computed(() => this.regras().every(r => r.ok));

  protected async salvar(): Promise<void> {
    if (!this.valida()) return;
    this.enviando.set(true);
    this.erro.set('');
    try {
      await this.auth.trocarSenha(this.nova(), this.exigirAtual() ? this.atual : undefined);
      this.toasts.ok('Senha salva com sucesso.');
      this.atual = '';
      this.nova.set('');
      this.confirma.set('');
      if (this.destino()) this.router.navigateByUrl(this.destino()!);
    } catch (e) {
      this.erro.set(lerErro(e).mensagem);
    } finally {
      this.enviando.set(false);
    }
  }
}

@Component({
  selector: 'p-definir-senha',
  imports: [FormSenha, Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="grid min-h-screen place-items-center bg-canvas px-5 py-10">
      <div class="w-full max-w-[460px] rounded-2xl border border-ink-200/80 bg-white p-8 shadow-pop max-sm:p-6">
        <span class="mb-4 grid size-12 place-items-center rounded-xl bg-brand-50 text-brand-600"><p-icon name="chave" [size]="22" /></span>
        <h2 class="text-2xl font-bold tracking-tight">Crie sua senha</h2>
        <p class="mt-1 mb-6 text-ink-500">Olá, {{ auth.usuario()?.nome?.split(' ')?.[0] }}! Sua senha atual é provisória. Defina uma senha pessoal para continuar.</p>
        <p-form-senha destino="/painel" />
        <button type="button" class="btn btn--ghost btn--block mt-3" (click)="auth.sair()">Sair</button>
      </div>
    </div>
  `,
})
export class DefinirSenha {
  protected readonly auth = inject(Auth);
}

/** Segurança da conta: senha e login em duas etapas (Anexo VI do edital). */
@Component({
  selector: 'p-alterar-senha',
  imports: [FormSenha, FormsModule, Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="page">
      <header class="page-header">
        <div>
          <p class="page-header__eyebrow">Minha conta</p>
          <h1>Segurança da conta</h1>
          <p class="page-header__desc">{{ auth.usuario()?.nome }} · {{ auth.usuario()?.email }} · {{ auth.usuario()?.orgao_nome || auth.usuario()?.papel_label }}</p>
        </div>
      </header>

      <div class="grid gap-5 xl:grid-cols-2">
        <section class="card">
          <header class="card__header"><div><h2><p-icon name="chave" [size]="18" /> Senha</h2><p class="card__subtitle">Mínimo de 12 caracteres; nada de senhas comuns.</p></div></header>
          <div class="card__body"><p-form-senha [exigirAtual]="true" /></div>
        </section>

        <section class="card">
          <header class="card__header">
            <div>
              <h2><p-icon name="celular" [size]="18" /> Login em duas etapas</h2>
              <p class="card__subtitle">Senha + código do aplicativo autenticador (Google Authenticator, Microsoft Authenticator, 1Password…).</p>
            </div>
            @if (auth.usuario()?.mfa_ativo) { <span class="badge badge--ok">Ativo</span> } @else { <span class="badge badge--warn">Desativado</span> }
          </header>
          <div class="card__body flex flex-col gap-5">
            @if (erro()) { <div class="callout callout--risk" role="alert"><p-icon name="alerta-circulo" [size]="16" /><span>{{ erro() }}</span></div> }

            @if (auth.usuario()?.mfa_ativo) {
              <div class="callout callout--ok"><p-icon name="escudo-check" [size]="16" />
                <span>Sua conta pede o código do aplicativo a cada entrada. Se trocar de celular, desative aqui e configure de novo — ou peça ao administrador para redefinir.</span>
              </div>
              <div class="field">
                <label class="field__label" for="mfa-senha">Para desativar, confirme sua senha</label>
                <div class="flex gap-2"><input id="mfa-senha" type="password" class="input" [(ngModel)]="senhaDesativar" /><button type="button" class="btn" [disabled]="!senhaDesativar" (click)="desativar()">Desativar</button></div>
              </div>
            } @else if (config(); as c) {
              <ol class="flex flex-col gap-5">
                <li class="flex gap-3">
                  <span class="grid size-6 flex-none place-items-center rounded-full bg-brand-600 text-xs font-bold text-white">1</span>
                  <div class="min-w-0">
                    <p class="font-medium">Escaneie o QR code no aplicativo</p>
                    <div class="mt-3 flex flex-wrap items-center gap-4">
                      <img [src]="c.qr" alt="QR code para o aplicativo autenticador" class="size-44 rounded-xl border border-ink-200 bg-white p-2" />
                      <div class="min-w-0 text-xs text-ink-500">Não consegue escanear? Digite a chave:<code class="mt-1 block rounded-lg bg-ink-50 p-2 font-mono text-[13px] tracking-wider break-all text-ink-900">{{ c.segredo }}</code></div>
                    </div>
                  </div>
                </li>
                <li class="flex gap-3">
                  <span class="grid size-6 flex-none place-items-center rounded-full bg-brand-600 text-xs font-bold text-white">2</span>
                  <div class="field grow">
                    <label class="field__label" for="mfa-cod">Digite o código de 6 dígitos exibido</label>
                    <div class="flex gap-2">
                      <input id="mfa-cod" class="input max-w-44 text-center font-mono text-lg tracking-[0.35em]" inputmode="numeric" maxlength="6" autocomplete="one-time-code" [(ngModel)]="codigo" />
                      <button type="button" class="btn btn--primary" [disabled]="codigo.length !== 6 || enviando()" (click)="ativar()">Ativar</button>
                    </div>
                  </div>
                </li>
              </ol>
            } @else {
              <p class="text-ink-600">Mesmo que alguém descubra sua senha, não consegue entrar sem o código do seu celular. Exigido pelo Anexo VI do edital antes do acesso externo.</p>
              <div><button type="button" class="btn btn--primary" (click)="configurar()" [disabled]="enviando()"><p-icon name="escudo-check" [size]="16" /> Configurar agora</button></div>
            }
          </div>
        </section>
      </div>
    </div>
  `,
})
export class AlterarSenha {
  private readonly api = inject(Api);
  private readonly toasts = inject(Toasts);
  protected readonly auth = inject(Auth);
  protected readonly config = signal<{ qr: string; segredo: string } | null>(null);
  protected readonly enviando = signal(false);
  protected readonly erro = signal('');
  protected codigo = '';
  protected senhaDesativar = '';

  protected async configurar(): Promise<void> {
    await this.executar(async () => this.config.set(await firstValueFrom(this.api.post<{ qr: string; segredo: string }>('/auth/mfa/configurar'))));
  }

  protected async ativar(): Promise<void> {
    await this.executar(async () => {
      this.auth.usuario.set(await firstValueFrom(this.api.post<Usuario>('/auth/mfa/ativar', { codigo: this.codigo })));
      this.config.set(null);
      this.codigo = '';
      this.toasts.ok('Login em duas etapas ativado.');
    });
  }

  protected async desativar(): Promise<void> {
    await this.executar(async () => {
      this.auth.usuario.set(await firstValueFrom(this.api.post<Usuario>('/auth/mfa/desativar', { senha: this.senhaDesativar })));
      this.senhaDesativar = '';
      this.toasts.info('Login em duas etapas desativado.');
    });
  }

  private async executar(fn: () => Promise<void>): Promise<void> {
    this.enviando.set(true);
    this.erro.set('');
    try { await fn(); } catch (e) { this.erro.set(lerErro(e).mensagem); } finally { this.enviando.set(false); }
  }
}
