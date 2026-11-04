import { Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { Api } from './api.service';
import { RespostaLogin, Usuario } from './models';

@Injectable({ providedIn: 'root' })
export class Auth {
  private readonly api = inject(Api);

  readonly usuario = signal<Usuario | null>(null);
  readonly carregado = signal(false);
  readonly interno = computed(() => this.usuario()?.interno ?? false);
  readonly administrador = computed(() => this.usuario()?.administrador ?? false);

  /** Executado na inicialização: garante o cookie CSRF e recupera a sessão, se houver. */
  async iniciar(): Promise<void> {
    try {
      await firstValueFrom(this.api.get('/auth/csrf'));
      this.usuario.set(await firstValueFrom(this.api.get<Usuario>('/auth/eu')));
    } catch {
      this.usuario.set(null);
    } finally {
      this.carregado.set(true);
    }
  }

  /** Primeira etapa. Se a conta tiver login em duas etapas, devolve { mfa_requerido } sem abrir sessão. */
  async entrar(email: string, senha: string): Promise<Usuario | RespostaLogin> {
    const r = await firstValueFrom(this.api.post<Usuario | RespostaLogin>('/auth/entrar', { email, senha }));
    if (!('mfa_requerido' in r)) this.usuario.set(r);
    return r;
  }

  async entrarCodigo(codigo: string): Promise<Usuario> {
    const u = await firstValueFrom(this.api.post<Usuario>('/auth/entrar/codigo', { codigo }));
    this.usuario.set(u);
    return u;
  }

  async trocarSenha(nova_senha: string, senha_atual?: string): Promise<void> {
    const u = await firstValueFrom(this.api.post<Usuario>('/auth/trocar-senha', { nova_senha, senha_atual }));
    this.usuario.set(u);
  }

  async sair(): Promise<void> {
    try {
      await firstValueFrom(this.api.post('/auth/sair'));
    } finally {
      this.encerrarLocalmente();
    }
  }

  /** Recarrega a aplicação para descartar qualquer dado em memória do usuário anterior. */
  encerrarLocalmente(): void {
    this.usuario.set(null);
    window.location.assign('/entrar');
  }
}
