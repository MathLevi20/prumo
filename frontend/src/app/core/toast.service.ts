import { Injectable, signal } from '@angular/core';

export interface Toast {
  id: number;
  tipo: 'ok' | 'erro' | 'info';
  texto: string;
}

@Injectable({ providedIn: 'root' })
export class Toasts {
  private seq = 0;
  readonly itens = signal<Toast[]>([]);

  ok(texto: string): void { this.mostrar('ok', texto); }
  erro(texto: string): void { this.mostrar('erro', texto, 7000); }
  info(texto: string): void { this.mostrar('info', texto); }

  fechar(id: number): void {
    this.itens.update(lista => lista.filter(t => t.id !== id));
  }

  private mostrar(tipo: Toast['tipo'], texto: string, ms = 4200): void {
    const id = ++this.seq;
    this.itens.update(lista => [...lista.slice(-3), { id, tipo, texto }]);
    setTimeout(() => this.fechar(id), ms);
  }
}
