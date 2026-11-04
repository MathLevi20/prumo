import { ChangeDetectionStrategy, Component, ElementRef, inject, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';

import { lerErro } from '../../core/api.service';
import { Auth } from '../../core/auth.service';
import { Usuario } from '../../core/models';
import { Icon } from '../../shared/icon.component';

@Component({
  selector: 'p-entrar',
  imports: [FormsModule, Icon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './entrar.component.html',
})
export class Entrar {
  private readonly auth = inject(Auth);
  private readonly router = inject(Router);
  private readonly rota = inject(ActivatedRoute);
  private readonly campoCodigo = viewChild<ElementRef<HTMLInputElement>>('campoCodigo');

  protected email = '';
  protected senha = '';
  protected codigo = '';
  protected readonly etapa = signal<'senha' | 'codigo'>('senha');
  protected readonly nome = signal('');
  protected readonly mostrarSenha = signal(false);
  protected readonly enviando = signal(false);
  protected readonly erro = signal('');

  protected readonly pilares = [
    { icone: 'ramo', titulo: 'Jornada organizada', texto: '47 etapas em 13 fases, com dependências e fonte de cada regra.' },
    { icone: 'carimbo', titulo: 'Fluxo entre atores', texto: 'CAIXA, municípios, cartórios e incorporadoras no mesmo protocolo.' },
    { icone: 'escudo-check', titulo: 'Rastreabilidade', texto: 'Versões com SHA-256 e histórico imutável de cada decisão.' },
    { icone: 'raio', titulo: 'Verificação automática', texto: 'Regras checadas continuamente, antes que virem retrabalho.' },
  ];

  protected async entrar(): Promise<void> {
    if (!this.email || !this.senha) {
      this.erro.set('Informe e-mail e senha.');
      return;
    }
    await this.executar(async () => {
      const r = await this.auth.entrar(this.email.trim(), this.senha);
      if ('mfa_requerido' in r) {
        this.nome.set(r.nome);
        this.etapa.set('codigo');
        this.senha = '';
        setTimeout(() => this.campoCodigo()?.nativeElement.focus());
      } else {
        this.seguir(r);
      }
    });
  }

  protected async confirmarCodigo(): Promise<void> {
    await this.executar(async () => this.seguir(await this.auth.entrarCodigo(this.codigo)));
  }

  protected voltar(): void {
    this.etapa.set('senha');
    this.codigo = '';
    this.erro.set('');
  }

  private async executar(fn: () => Promise<void>): Promise<void> {
    this.enviando.set(true);
    this.erro.set('');
    try {
      await fn();
    } catch (e) {
      this.erro.set(lerErro(e).mensagem);
      if (this.etapa() === 'codigo') this.codigo = '';
      else this.senha = '';
    } finally {
      this.enviando.set(false);
    }
  }

  private seguir(u: Usuario): void {
    if (u.deve_trocar_senha) {
      this.router.navigate(['/definir-senha']);
      return;
    }
    const voltar = this.rota.snapshot.queryParamMap.get('voltar');
    this.router.navigateByUrl(voltar && voltar.startsWith('/') ? voltar : '/painel');
  }
}
