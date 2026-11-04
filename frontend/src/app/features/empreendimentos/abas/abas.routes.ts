import { Routes } from '@angular/router';

export const ABAS: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'resumo' },
  { path: 'resumo', title: 'Resumo · Prumo', loadComponent: () => import('./resumo.component').then(m => m.AbaResumo) },
  { path: 'jornada', title: 'Jornada · Prumo', loadComponent: () => import('./jornada.component').then(m => m.AbaJornada) },
  { path: 'documentos', title: 'Documentos · Prumo', loadComponent: () => import('./documentos.component').then(m => m.AbaDocumentos) },
  { path: 'pendencias', title: 'Pendências · Prumo', loadComponent: () => import('./pendencias.component').then(m => m.AbaPendencias) },
  { path: 'protocolos', title: 'Protocolos · Prumo', loadComponent: () => import('./protocolos.component').then(m => m.AbaProtocolos) },
  { path: 'reunioes', title: 'Reuniões · Prumo', loadComponent: () => import('./reunioes.component').then(m => m.AbaReunioes) },
  { path: 'participantes', title: 'Participantes · Prumo', loadComponent: () => import('./participantes.component').then(m => m.AbaParticipantes) },
  { path: 'unidades', title: 'Terreno e unidades · Prumo', loadComponent: () => import('./unidades.component').then(m => m.AbaUnidades) },
  { path: 'historico', title: 'Histórico · Prumo', loadComponent: () => import('./historico.component').then(m => m.AbaHistorico) },
];
