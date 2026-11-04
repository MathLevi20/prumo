import { Routes } from '@angular/router';

import { anonimo, autenticado, senhaProvisoria, somenteAdmin, somenteInterno } from './core/guards';
import { Shell } from './layout/shell.component';

export const routes: Routes = [
  { path: 'entrar', canActivate: [anonimo], title: 'Entrar · Prumo', loadComponent: () => import('./features/auth/entrar.component').then(m => m.Entrar) },
  { path: 'definir-senha', canActivate: [senhaProvisoria], title: 'Definir senha · Prumo', loadComponent: () => import('./features/auth/senha.component').then(m => m.DefinirSenha) },
  { path: 'relatorio/:id', canActivate: [autenticado], title: 'Relatório de andamento · Prumo', loadComponent: () => import('./features/relatorio/relatorio.component').then(m => m.Relatorio) },
  {
    path: '',
    component: Shell,
    canActivate: [autenticado],
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'painel' },
      { path: 'painel', title: 'Visão geral · Prumo', loadComponent: () => import('./features/painel/painel.component').then(m => m.PainelPage) },
      { path: 'agente', title: 'Agente Prumo · Prumo', loadComponent: () => import('./features/agente/agente.component').then(m => m.AgentePage) },
      { path: 'empreendimentos', title: 'Empreendimentos · Prumo', loadComponent: () => import('./features/empreendimentos/lista.component').then(m => m.ListaEmpreendimentos) },
      { path: 'empreendimentos/novo', canActivate: [somenteInterno], title: 'Novo empreendimento · Prumo', loadComponent: () => import('./features/empreendimentos/form.component').then(m => m.FormEmpreendimento) },
      { path: 'empreendimentos/:id/editar', canActivate: [somenteInterno], title: 'Editar empreendimento · Prumo', loadComponent: () => import('./features/empreendimentos/form.component').then(m => m.FormEmpreendimento) },
      {
        path: 'empreendimentos/:id',
        loadComponent: () => import('./features/empreendimentos/detalhe.component').then(m => m.DetalheEmpreendimento),
        loadChildren: () => import('./features/empreendimentos/abas/abas.routes').then(m => m.ABAS),
      },
      { path: 'prazos', title: 'Prazos · Prumo', loadComponent: () => import('./features/prazos/prazos.component').then(m => m.Prazos) },
      { path: 'responsaveis', title: 'Por responsável · Prumo', loadComponent: () => import('./features/responsaveis/responsaveis.component').then(m => m.Responsaveis) },
      { path: 'empresas', canActivate: [somenteInterno], title: 'Empresas · Prumo', loadComponent: () => import('./features/cadastros/empresas.component').then(m => m.Empresas) },
      { path: 'empresas/:id', canActivate: [somenteInterno], title: 'Empresa · Prumo', loadComponent: () => import('./features/cadastros/empresa-detalhe.component').then(m => m.EmpresaDetalhe) },
      { path: 'pessoas', canActivate: [somenteInterno], title: 'Pessoas · Prumo', loadComponent: () => import('./features/cadastros/pessoas.component').then(m => m.Pessoas) },
      { path: 'analise', canActivate: [somenteInterno], title: 'Análise da carteira · Prumo', loadComponent: () => import('./features/gestao/analise.component').then(m => m.AnalisePage) },
      { path: 'indicadores', canActivate: [somenteInterno], title: 'Indicadores do piloto · Prumo', loadComponent: () => import('./features/gestao/indicadores.component').then(m => m.IndicadoresPage) },
      { path: 'historico', canActivate: [somenteInterno], title: 'Histórico · Prumo', loadComponent: () => import('./features/gestao/historico.component').then(m => m.Historico) },
      { path: 'configuracoes', canActivate: [somenteAdmin], title: 'Configurações · Prumo', loadComponent: () => import('./features/gestao/configuracoes.component').then(m => m.Configuracoes) },
      { path: 'conta', title: 'Segurança da conta · Prumo', loadComponent: () => import('./features/auth/senha.component').then(m => m.AlterarSenha) },
    ],
  },
  { path: '**', redirectTo: '' },
];
