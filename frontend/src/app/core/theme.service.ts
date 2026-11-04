import { Injectable, signal } from '@angular/core';

const CHAVE = 'prumo.tema';
type Tema = 'light' | 'dark';

/** Alterna o tema claro/escuro gravando a preferência em localStorage. */
@Injectable({ providedIn: 'root' })
export class Theme {
  readonly tema = signal<Tema>(this.ler());

  constructor() {
    this.aplicar(this.tema());
  }

  alternar(): void {
    this.tema.update(t => (t === 'dark' ? 'light' : 'dark'));
    this.aplicar(this.tema());
  }

  private aplicar(t: Tema): void {
    document.documentElement.setAttribute('data-theme', t);
    try { localStorage.setItem(CHAVE, t); } catch { /* sem armazenamento */ }
  }

  private ler(): Tema {
    try {
      const salvo = localStorage.getItem(CHAVE);
      if (salvo === 'light' || salvo === 'dark') return salvo;
    } catch { /* sem armazenamento */ }
    return matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
}
