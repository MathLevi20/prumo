import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, throwError } from 'rxjs';

import { Auth } from './auth.service';
import { Toasts } from './toast.service';

/** Sessão expirada → volta ao login; senha provisória → tela de definição; falhas de rede/servidor → aviso. */
export const sessaoInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(Auth);
  const router = inject(Router);
  const toasts = inject(Toasts);

  return next(req).pipe(
    catchError((erro: unknown) => {
      if (erro instanceof HttpErrorResponse) {
        const ehAuth = req.url.includes('/auth/');
        if (erro.status === 401 && !ehAuth && auth.usuario()) {
          toasts.info('Sua sessão expirou. Entre novamente.');
          auth.encerrarLocalmente();
        } else if (erro.status === 403 && String(erro.error?.detail ?? '').includes('senha definitiva')) {
          router.navigate(['/definir-senha']);
        } else if (erro.status === 0) {
          toasts.erro('Sem conexão com o servidor do Prumo.');
        } else if (erro.status >= 500) {
          toasts.erro('Erro inesperado no servidor. Tente novamente em instantes.');
        }
      }
      return throwError(() => erro);
    }),
  );
};
