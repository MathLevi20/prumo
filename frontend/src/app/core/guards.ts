import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { Auth } from './auth.service';

export const autenticado: CanActivateFn = (_rota, estado) => {
  const auth = inject(Auth);
  const router = inject(Router);
  const u = auth.usuario();
  if (!u) return router.createUrlTree(['/entrar'], { queryParams: { voltar: estado.url !== '/' ? estado.url : null } });
  if (u.deve_trocar_senha) return router.createUrlTree(['/definir-senha']);
  return true;
};

export const anonimo: CanActivateFn = () => {
  const auth = inject(Auth);
  return auth.usuario() ? inject(Router).createUrlTree(['/']) : true;
};

export const senhaProvisoria: CanActivateFn = () => {
  const u = inject(Auth).usuario();
  if (!u) return inject(Router).createUrlTree(['/entrar']);
  return u.deve_trocar_senha ? true : inject(Router).createUrlTree(['/']);
};

export const somenteInterno: CanActivateFn = () =>
  inject(Auth).interno() ? true : inject(Router).createUrlTree(['/']);

export const somenteAdmin: CanActivateFn = () =>
  inject(Auth).administrador() ? true : inject(Router).createUrlTree(['/']);
