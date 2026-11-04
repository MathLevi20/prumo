// Rótulos e tons visuais de cada situação. Um único lugar para manter a linguagem consistente.

export type Tom = 'ok' | 'warn' | 'risk' | 'info' | 'brand' | 'violet' | 'neutral';

interface Rotulo { label: string; tom: Tom; }

const R = (label: string, tom: Tom): Rotulo => ({ label, tom });

export const SITUACOES: Record<string, Record<string, Rotulo>> = {
  etapa: {
    nao_iniciada: R('Não iniciada', 'neutral'),
    em_andamento: R('Em andamento', 'info'),
    em_exigencia: R('Em exigência', 'risk'),
    concluida: R('Concluída', 'ok'),
    nao_se_aplica: R('Não se aplica', 'neutral'),
  },
  fase: {
    nao_iniciada: R('Não iniciada', 'neutral'),
    em_andamento: R('Em andamento', 'info'),
    em_exigencia: R('Em exigência', 'risk'),
    concluida: R('Concluída', 'ok'),
    nao_se_aplica: R('Não se aplica', 'neutral'),
  },
  pendencia: {
    aberta: R('Aberta', 'warn'),
    em_andamento: R('Em andamento', 'info'),
    aguardando: R('Aguardando terceiros', 'violet'),
    concluida: R('Concluída', 'ok'),
    cancelada: R('Cancelada', 'neutral'),
  },
  documento: {
    recebido: R('Recebido', 'neutral'),
    conferido: R('Conferido', 'brand'),
    devolvido: R('Devolvido', 'risk'),
    protocolado: R('Protocolado', 'info'),
    em_exigencia: R('Em exigência', 'warn'),
    aprovado: R('Aprovado pelo órgão', 'ok'),
    superado: R('Superado', 'neutral'),
  },
  protocolo: {
    em_analise: R('Em análise', 'info'),
    em_exigencia: R('Em exigência', 'risk'),
    deferido: R('Deferido', 'ok'),
    indeferido: R('Indeferido', 'risk'),
  },
  exigencia: {
    aberta: R('Aguardando resposta', 'risk'),
    respondida: R('Respondida · aguardando órgão', 'violet'),
    atendida: R('Atendida', 'ok'),
    nao_atendida: R('Não atendida', 'risk'),
  },
  prioridade: {
    baixa: R('Baixa', 'neutral'),
    media: R('Média', 'info'),
    alta: R('Alta', 'warn'),
    critica: R('Crítica', 'risk'),
  },
  unidade: {
    disponivel: R('Disponível', 'neutral'),
    reservada: R('Reservada', 'warn'),
    vendida: R('Vendida', 'info'),
    repassada: R('Repassada', 'ok'),
  },
  classificacao: {
    norma: R('Norma oficial', 'ok'),
    orientacao: R('Orientação operacional', 'info'),
    didatico: R('Didático (curso)', 'violet'),
    metodo: R('Método da consultoria', 'brand'),
    caso: R('Caso particular', 'neutral'),
    pendente: R('Pendente de confirmação', 'warn'),
    propria: R('Proposta própria', 'neutral'),
  },
  empreendimento: {
    ativo: R('Ativo', 'ok'),
    pausado: R('Pausado', 'warn'),
    encerrado: R('Encerrado', 'neutral'),
  },
};

export function rotulo(tipo: string, valor: string | null | undefined): Rotulo {
  if (!valor) return R('—', 'neutral');
  return SITUACOES[tipo]?.[valor] ?? R(valor, 'neutral');
}

export const FASES: { valor: string; nome: string }[] = [
  { valor: 'terreno', nome: 'Terreno e viabilidade' },
  { valor: 'societaria', nome: 'Estrutura societária' },
  { valor: 'habilitacao', nome: 'Habilitação e GERIC' },
  { valor: 'regularizacao', nome: 'Regularização' },
  { valor: 'projetos', nome: 'Projetos' },
  { valor: 'licenciamento', nome: 'Licenciamento' },
  { valor: 'registro', nome: 'Registro da incorporação' },
  { valor: 'proposta', nome: 'Proposta à CAIXA' },
  { valor: 'analises', nome: 'Análises' },
  { valor: 'contratacao', nome: 'Contratação' },
  { valor: 'obra', nome: 'Obra' },
  { valor: 'comercializacao', nome: 'Comercialização e repasses' },
  { valor: 'conclusao', nome: 'Conclusão e entrega' },
];

export const ORIGENS = [
  { valor: 'exigencia', nome: 'Exigência de órgão' },
  { valor: 'caixa', nome: 'CAIXA' },
  { valor: 'prefeitura', nome: 'Prefeitura' },
  { valor: 'cartorio', nome: 'Cartório' },
  { valor: 'consultoria', nome: 'Consultoria' },
  { valor: 'reuniao', nome: 'Reunião' },
  { valor: 'cliente', nome: 'Cliente' },
];

export const PRIORIDADES = [
  { valor: 'baixa', nome: 'Baixa' },
  { valor: 'media', nome: 'Média' },
  { valor: 'alta', nome: 'Alta' },
  { valor: 'critica', nome: 'Crítica' },
];

export const TIPOS_EMPRESA = [
  { valor: 'incorporadora', nome: 'Incorporadora' },
  { valor: 'construtora', nome: 'Construtora' },
  { valor: 'incorp_constr', nome: 'Incorporadora e construtora' },
  { valor: 'spe', nome: 'SPE' },
  { valor: 'prestadora', nome: 'Prestadora de serviços' },
  { valor: 'outra', nome: 'Outra' },
];

export const ATUACOES = [
  { valor: 'socio', nome: 'Sócio / administrador' },
  { valor: 'engenheiro', nome: 'Engenheiro(a)' },
  { valor: 'arquiteto', nome: 'Arquiteto(a)' },
  { valor: 'contador', nome: 'Contador(a)' },
  { valor: 'advogado', nome: 'Advogado(a)' },
  { valor: 'despachante', nome: 'Despachante' },
  { valor: 'corretor', nome: 'Corretor(a)' },
  { valor: 'proprietario', nome: 'Proprietário(a) de terreno' },
  { valor: 'contato', nome: 'Contato' },
  { valor: 'outro', nome: 'Outro' },
];

export const PAPEIS_PARTICIPACAO = [
  { valor: 'incorporadora', nome: 'Incorporadora' },
  { valor: 'construtora', nome: 'Construtora' },
  { valor: 'proponente', nome: 'Proponente' },
  { valor: 'spe', nome: 'SPE' },
  { valor: 'socio', nome: 'Sócio' },
  { valor: 'proprietario', nome: 'Proprietário do terreno' },
  { valor: 'resp_tecnico', nome: 'Responsável técnico' },
  { valor: 'arquiteto', nome: 'Arquiteto' },
  { valor: 'contador', nome: 'Contador' },
  { valor: 'advogado', nome: 'Advogado' },
  { valor: 'despachante', nome: 'Despachante' },
  { valor: 'corretor', nome: 'Corretor' },
  { valor: 'outro', nome: 'Outro' },
];

export const PAPEIS_USUARIO = [
  { valor: 'admin', nome: 'Administrador', desc: 'Toda a carteira; contas, acessos, modelos e parâmetros.' },
  { valor: 'equipe', nome: 'Equipe interna', desc: 'Toda a carteira; registra, confere e lança decisões oficiais.' },
  { valor: 'profissional', nome: 'Profissional restrito', desc: 'Só empreendimentos autorizados; registra se tiver permissão.' },
  { valor: 'cliente', nome: 'Cliente', desc: 'Só empreendimentos autorizados; apenas consulta.' },
  { valor: 'orgao', nome: 'Órgão / agente público', desc: 'CAIXA, prefeitura, cartório: registra exigências e decisões nos protocolos do próprio órgão.' },
];

export const ESCOPOS_API = [
  { valor: 'carteira:leitura', nome: 'Ler carteira e situação', desc: 'Fase, progresso, nota de conformidade.' },
  { valor: 'pendencias:leitura', nome: 'Ler pendências', desc: 'Responsável, prazo, fundamento e próxima providência.' },
  { valor: 'documentos:leitura', nome: 'Ler metadados de documentos', desc: 'Tipo, versão, situação e SHA-256 — nunca o arquivo.' },
  { valor: 'exigencias:escrita', nome: 'Registrar exigências', desc: 'O órgão da chave registra exigências nos próprios protocolos.' },
];

export const TIPOS_DECISAO = [
  { valor: 'aprovacao', nome: 'Aprovação' },
  { valor: 'licenca', nome: 'Licença' },
  { valor: 'registro', nome: 'Registro' },
  { valor: 'contrato', nome: 'Contrato' },
  { valor: 'resultado', nome: 'Resultado de análise' },
  { valor: 'indeferimento', nome: 'Indeferimento' },
];

export const CARACTERISTICAS = [
  { campo: 'financiamento_caixa', nome: 'Financiamento à produção pela CAIXA', desc: 'Ativa habilitação GERIC, proposta, análises, contratação e medições.' },
  { campo: 'possui_spe', nome: 'Haverá SPE', desc: 'Inclui a etapa de contrato da SPE.' },
  { campo: 'terreno_proprio', nome: 'Terreno já é do incorporador', desc: 'Dispensa a etapa de contratação do terreno.' },
  { campo: 'terreno_a_regularizar', nome: 'Terreno precisa de regularização registral', desc: 'Retificação, unificação, desmembramento ou servidão.' },
  { campo: 'patrimonio_afetacao', nome: 'Patrimônio de afetação', desc: 'Inclui a averbação da afetação e a adesão ao RET.' },
  { campo: 'usa_bim', nome: 'Projetos em BIM', desc: 'Aceita modelos IFC. Sem BIM, a jornada funciona só com PDF.' },
] as const;

export const ACOES_HISTORICO: Record<string, string> = {
  criacao: 'Criação', alteracao: 'Alteração', situacao: 'Situação', conclusao: 'Conclusão', cancelamento: 'Cancelamento',
  reabertura: 'Reabertura', evidencia: 'Evidência', exigencia: 'Exigência', resposta: 'Resposta', manifestacao: 'Manifestação',
  decisao: 'Decisão', nova_versao: 'Nova versão', vinculo: 'Vínculo', download: 'Download', exportacao: 'Exportação',
  texto_gerado: 'Texto gerado', login: 'Entrada', senha: 'Senha', acesso: 'Acesso', revisao: 'Revisão', exclusao: 'Remoção',
};
