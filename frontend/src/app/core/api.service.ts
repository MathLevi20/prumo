import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

type Params = Record<string, string | number | boolean | null | undefined>;

/** Acesso único à API. Todas as URLs são relativas (/api), servidas pelo proxy do Angular ou pelo servidor web. */
@Injectable({ providedIn: 'root' })
export class Api {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';

  get<T>(url: string, params?: Params): Observable<T> {
    return this.http.get<T>(this.base + url, { params: this.params(params) });
  }

  post<T>(url: string, body: unknown = {}): Observable<T> {
    return this.http.post<T>(this.base + url, body);
  }

  patch<T>(url: string, body: unknown): Observable<T> {
    return this.http.patch<T>(this.base + url, body);
  }

  delete<T>(url: string): Observable<T> {
    return this.http.delete<T>(this.base + url);
  }

  /** Envio multipart (arquivos). Campos nulos/vazios são omitidos. */
  upload<T>(url: string, campos: Record<string, unknown>): Observable<T> {
    const form = new FormData();
    for (const [chave, valor] of Object.entries(campos)) {
      if (valor === null || valor === undefined || valor === '') continue;
      if (valor instanceof Blob) form.append(chave, valor, (valor as File).name ?? 'arquivo');
      else form.append(chave, String(valor));
    }
    return this.http.post<T>(this.base + url, form);
  }

  /** Link de download direto (o navegador envia o cookie de sessão). */
  url(caminho: string): string {
    return this.base + caminho;
  }

  private params(p?: Params): HttpParams | undefined {
    if (!p) return undefined;
    let params = new HttpParams();
    for (const [k, v] of Object.entries(p)) {
      if (v !== null && v !== undefined && v !== '') params = params.set(k, String(v));
    }
    return params;
  }
}

/** Converte erros do DRF em uma mensagem legível e um mapa por campo. */
export function lerErro(erro: unknown): { mensagem: string; campos: Record<string, string> } {
  const campos: Record<string, string> = {};
  if (!(erro instanceof HttpErrorResponse)) return { mensagem: 'Algo deu errado. Tente novamente.', campos };
  if (erro.status === 0) return { mensagem: 'Sem conexão com o servidor. Verifique se o Prumo está em execução.', campos };
  const corpo = erro.error;
  const texto = (v: unknown): string => (Array.isArray(v) ? v.map(texto).join(' ') : typeof v === 'object' && v ? Object.values(v).map(texto).join(' ') : String(v));
  if (corpo && typeof corpo === 'object') {
    for (const [k, v] of Object.entries(corpo)) {
      if (k !== 'detail' && k !== 'non_field_errors') campos[k] = texto(v);
    }
    const geral = corpo.detail ?? corpo.non_field_errors;
    if (geral) return { mensagem: texto(geral), campos };
    const primeiro = Object.values(campos)[0];
    if (primeiro) return { mensagem: Object.keys(campos).length === 1 ? primeiro : 'Revise os campos destacados.', campos };
  }
  if (erro.status === 404) return { mensagem: 'Registro não encontrado.', campos };
  if (erro.status === 403) return { mensagem: 'Seu perfil não permite esta ação.', campos };
  if (erro.status >= 500) return { mensagem: 'Erro no servidor. A equipe técnica foi registrada no log.', campos };
  return { mensagem: 'Não foi possível concluir a operação.', campos };
}
