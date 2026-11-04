// Tipos espelhando a API do Prumo (Django REST Framework)

export type Papel = 'admin' | 'equipe' | 'profissional' | 'cliente' | 'orgao';

export interface Usuario {
  id: number;
  nome: string;
  email: string;
  papel: Papel;
  papel_label: string;
  telefone: string;
  deve_trocar_senha: boolean;
  interno: boolean;
  administrador: boolean;
  mfa_ativo: boolean;
  orgao: number | null;
  orgao_nome: string | null;
}

export interface RespostaLogin { mfa_requerido: true; nome: string; }

export interface ContaGerida {
  id: number;
  nome: string;
  email: string;
  papel: Papel;
  papel_label: string;
  telefone: string;
  is_active: boolean;
  deve_trocar_senha: boolean;
  criado_em: string;
  last_login: string | null;
  orgao: number | null;
  orgao_nome: string | null;
  mfa_ativo: boolean;
  senha_provisoria?: string;
}

export interface Opcao { id: number; nome: string; }
export interface MembroEquipe { id: number; nome: string; papel: Papel; papel_label: string; }

export interface Orgao { id: number; nome: string; tipo: string; tipo_label: string; uf: string; contato: string; }
export interface Modalidade { id: number; nome: string; descricao: string; classificacao: string; financiamento_caixa: boolean; }
export interface TipoDocumento {
  id: number; nome: string; titular: 'empresa' | 'pessoa' | 'empreendimento';
  fase: string; fase_label: string; classificacao: string; classificacao_label: string; fonte: string;
}
export interface ModeloJornada {
  id: number; nome: string; versao: number; situacao: 'rascunho' | 'ativo' | 'arquivado';
  descricao: string; criado_em: string; total_etapas: number; total_empreendimentos: number;
}
export interface EtapaModelo {
  id: number; codigo: string; nome: string; fase: string; fase_label: string; ordem: number; quem_age: string;
  condicao: string; condicao_label: string; classificacao: string; classificacao_label: string; fonte: string;
  depende_de: string[]; documentos_esperados: string[];
}

export interface Empresa {
  id: number; razao_social: string; nome_fantasia: string; cnpj: string | null; tipo: string; tipo_label: string;
  municipio: string; uf: string; email: string; telefone: string; observacoes: string; criado_em: string;
  total_empreendimentos: number;
}
export interface Pessoa {
  id: number; nome: string; cpf: string | null; email: string; telefone: string; municipio: string;
  atuacao: string; atuacao_label: string; registro_profissional: string; criado_em: string;
}
export interface VinculoSocietario {
  id: number; empresa: number; socio_pessoa: number | null; socio_empresa: number | null;
  socio_nome: string; qualificacao: string; percentual: string | null;
}

export interface Empreendimento {
  id: number; nome: string; empresa: number; empresa_nome: string; modalidade: number; modalidade_nome: string;
  modelo_jornada: number; modelo_jornada_nome: string; municipio: string; uf: string; endereco: string;
  responsavel_interno: number | null; responsavel_interno_nome: string | null; situacao: string; situacao_label: string;
  terreno_proprio: boolean; possui_spe: boolean; patrimonio_afetacao: boolean; financiamento_caixa: boolean;
  terreno_a_regularizar: boolean; usa_bim: boolean; latitude: string | null; longitude: string | null; vgv_estimado: string | null; unidades_previstas: number | null; descricao: string;
  criado_em: string; pode_registrar: boolean;
}

export interface Progresso { aplicaveis: number; concluidas: number; percentual: number; }

export interface ItemCarteira {
  id: number; nome: string; empresa: string; empresa_id: number; municipio: string; uf: string; modalidade: string;
  situacao: string; responsavel_interno: string | null; responsavel_interno_id: number | null;
  fase_atual: string | null; fase_atual_nome: string; progresso: Progresso; pendencias_abertas: number;
  impeditivas: number; atrasadas: number; sem_responsavel: number; em_exigencia: number; proximo_prazo: string | null;
  latitude: number | null; longitude: number | null; usa_bim: boolean;
  conformidade: { nota: number; faixa: FaixaConformidade; contagem: Record<Severidade, number> };
}

export type Severidade = 'alta' | 'media' | 'baixa';
export type FaixaConformidade = 'boa' | 'atencao' | 'critica';

export interface AlertaConformidade {
  regra: string; severidade: Severidade; titulo: string; detalhe: string; fonte: string; aba: string; ref: number | null;
}
export interface Conformidade {
  nota: number; faixa: FaixaConformidade; contagem: Record<Severidade, number>; alertas: AlertaConformidade[]; verificado_em: string;
}

export interface Aviso {
  tipo: string; titulo: string; empreendimento: { id: number; nome: string }; data: string | null; dias: number | null;
  gravidade: 'alta' | 'media'; meu: boolean; ref: number;
}
export interface Avisos { total: number; altas: number; itens: Aviso[]; }

export interface Analise {
  fases: { fase: string; nome: string; total: number }[];
  pendencias: {
    por_situacao: Record<string, number>;
    por_origem: { origem: string; nome: string; total: number }[];
    fluxo: { semana: string; criadas: number; concluidas: number }[];
    atrasadas: number;
  };
  orgaos: { orgao: string; total: number; abertas: number; tempo_medio: number | null }[];
  devolucoes: { tipo: string; total: number }[];
  progresso: { id: number; nome: string; percentual: number; concluidas: number; aplicaveis: number }[];
}

export interface ChaveIntegracao {
  id: number; nome: string; prefixo: string; escopos: string[]; orgao: number | null; orgao_nome: string | null;
  empreendimentos: number[]; criada_em: string; ultimo_uso: string | null; revogada_em: string | null; ativa: boolean; chave?: string;
}

export interface PendenciaResumo {
  id: number; titulo: string; empreendimento: { id: number; nome: string };
  etapa: { id: number; codigo: string; nome: string } | null; origem: string; origem_label: string; fundamento: string;
  responsavel: string; responsavel_chave: string; prazo: string | null; dias_para_prazo: number | null; atrasada: boolean;
  prioridade: string; impeditiva: boolean; situacao: string; proxima_providencia: string;
}

export interface Painel {
  indicadores: {
    empreendimentos_ativos: number; pendencias_abertas: number; impeditivas: number; atrasadas: number;
    sem_responsavel: number; documentos_vencidos: number; documentos_a_vencer: number; exigencias_abertas: number;
  };
  impedimentos: PendenciaResumo[];
  proximas_providencias: PendenciaResumo[];
  carteira: ItemCarteira[];
}

export interface EtapaCurta { id: number; codigo: string; nome: string; fase: string; situacao: string; prazo: string | null; motivo?: string; }
export interface FaseResumo { fase: string; nome: string; total: number; aplicaveis: number; concluidas: number; estado: string; }

export interface GrupoResponsavel {
  chave: string; nome: string; tipo: string; telefone: string; pendencias: PendenciaResumo[];
  atrasadas: number; proximo_prazo: string | null;
}

export interface Mudanca { quando: string; acao: string; descricao: string; usuario: string; }

export interface SeisPerguntas {
  etapa: {
    fase_atual: string | null; fase_atual_nome: string; progresso: Progresso;
    em_curso: EtapaCurta[]; disponiveis: EtapaCurta[]; fases: FaseResumo[];
  };
  impedimentos: { pendencias: PendenciaResumo[]; etapas_em_exigencia: EtapaCurta[]; etapas_para_revisar: EtapaCurta[] };
  quem_age: GrupoResponsavel[];
  proxima_providencia: PendenciaResumo | null;
  mudancas: { desde: string; referencia: string; itens: Mudanca[] };
}

export interface Requisito {
  id: number; tipo_documento: number; tipo_documento_nome: string; nao_se_aplica: boolean; motivo: string; atendido: boolean;
}

export interface Etapa {
  id: number; codigo: string; nome: string; fase: string; fase_label: string; ordem: number; quem_age: string;
  classificacao: string; classificacao_label: string; fonte: string; situacao: string; justificativa: string;
  responsavel: number | null; responsavel_nome: string | null; prazo: string | null; evidencia_conclusao: string;
  concluida_em: string | null; concluida_por_nome: string | null; revisar: boolean; motivo_revisao: string;
  depende_de: { id: number; codigo: string; nome: string; situacao: string }[];
  requisitos: Requisito[]; pendencias_abertas: number; bloqueada: boolean; atualizado_em: string;
}

export interface SituacaoDocumento {
  id: number; situacao: string; situacao_label: string; motivo: string; orgao: number | null; orgao_nome: string | null;
  data_ato: string | null; evidencia: string; registrado_por_nome: string | null; registrado_em: string;
}
export interface EstadoCde {
  codigo: 'WIP' | 'SHARED' | 'PUBLISHED' | 'ARCHIVED';
  nome: string;
  tom: string;
  norma: string;
}

export interface BimInfo {
  valido_step: boolean;
  esquema: string;
  projeto: string;
  ferramenta: string;
  data_modelo: string | null;
  pavimentos: number;
  pavimentos_nomes: string[];
  espacos: number;
  unidades_ifc: number;
  elementos: { paredes: number; lajes: number; portas: number; janelas: number; pilares: number; vigas: number };
  total_elementos: number;
  total_entidades: number;
  area_construida_m2: number | null;
  cde: EstadoCde;
  versao_id: number;
  versao_numero: number;
  sha256: string;
}

export interface ModeloBimResumo extends BimInfo {
  documento_id: number;
  titulo: string;
  tipo_nome: string;
  etapa_codigo: string | null;
  nome_original: string;
  tamanho: number;
  enviado_em: string;
}

export interface ResumoBim {
  usa_bim: boolean;
  total_modelos: number;
  unidades_cadastro: number;
  divergencia_unidades: { unidades_ifc: number; unidades_cadastro: number; diferenca: number } | null;
  modelos: ModeloBimResumo[];
}

export interface VersaoDocumento {
  id: number; numero: number; nome_original: string; tamanho: number; sha256: string; validade: string | null;
  enviado_por_nome: string; enviado_em: string; situacao_atual: string | null; situacoes: SituacaoDocumento[];
  formato: 'bim' | 'cad' | 'pdf' | 'planilha' | 'imagem' | 'outro';
  estado_cde?: EstadoCde;
  bim_info?: BimInfo | null;
}
export interface Documento {
  id: number; tipo: number; tipo_nome: string; titulo: string; titular: string; empresa: number | null; pessoa: number | null;
  empreendimento: number | null; titular_nome: string; observacao: string; criado_em: string;
  versao_atual: VersaoDocumento | null; total_versoes: number;
  vinculos: { id: number; empreendimento: number; empreendimento_nome: string; etapa: number | null; etapa_codigo: string | null }[];
  versoes?: VersaoDocumento[];
}

export interface Evidencia {
  id: number; descricao: string; nome_original: string; sha256: string; versao_documento: number | null;
  versao_documento_info: { documento: number; numero: number; nome: string } | null;
  registrada_por_nome: string; registrada_em: string; tem_arquivo: boolean;
}

export interface Pendencia {
  id: number; empreendimento: number; empreendimento_nome: string; etapa: number | null;
  etapa_info: { id: number; codigo: string; nome: string } | null; titulo: string; descricao: string; origem: string;
  origem_label: string; fundamento: string; protocolo: number | null; reuniao: number | null;
  responsavel_usuario: number | null; responsavel_pessoa: number | null; responsavel_orgao: number | null;
  responsavel_nome: string; responsavel_chave: string; prazo: string | null; prioridade: string; prioridade_label: string;
  impeditiva: boolean; proxima_providencia: string; situacao: string; situacao_label: string; como_atendida: string;
  motivo: string; atrasada: boolean; criado_por_nome: string | null; criado_em: string; atualizado_em: string;
  concluida_em: string | null; concluida_por_nome: string | null; evidencias: Evidencia[];
}

export interface Resposta {
  id: number; descricao: string; enviada_em: string; nome_original: string; sha256: string;
  registrada_por_nome: string; registrada_em: string; tem_comprovante: boolean;
}
export interface Exigencia {
  id: number; protocolo: number; descricao: string; recebida_em: string; prazo_resposta: string | null;
  pendencia: number | null; pendencia_situacao: string | null; situacao: string; situacao_label: string;
  manifestacao: string; manifestada_em: string | null; respostas: Resposta[]; criado_em: string;
}
export interface Decisao {
  id: number; empreendimento: number; protocolo: number | null; etapa: number | null; etapa_codigo: string | null;
  orgao: number; orgao_nome: string; tipo: string; tipo_label: string; data: string; descricao: string;
  nome_original: string; sha256: string; registrada_por_nome: string; registrada_em: string;
}
export interface ComparativoVersao {
  documento_id: number;
  titulo: string;
  tipo_nome: string;
  etapa_codigo: string | null;
  total_versoes: number;
  corrigido_apos_exigencia: boolean;
  versao_atual: {
    id: number; numero: number; nome_original: string; sha256: string; validade: string | null;
    enviado_em: string; situacao: string; situacao_label: string; estado_cde: string;
  };
  versao_anterior: {
    id: number; numero: number; nome_original: string; sha256: string; enviado_em: string;
    situacao: string; motivo: string;
  } | null;
}

export interface Protocolo {
  id: number; empreendimento: number; etapa: number | null; etapa_info: { id: number; codigo: string; nome: string } | null;
  orgao: number; orgao_nome: string; numero: string; assunto: string; data_protocolo: string;
  previsao_resposta: string | null; situacao: string; situacao_label: string; documentos: number[];
  documentos_info: { id: number; documento: number; nome: string; numero: number }[]; observacao: string;
  criado_em: string; exigencias: Exigencia[]; decisoes: Decisao[]; pode_atuar_orgao: boolean;
  comparativo_versoes?: ComparativoVersao[];
  dias_em_analise?: number;
}

export interface ProtocoloMesaOrgao {
  id: number; numero: string; assunto: string; situacao: string; situacao_label: string;
  data_protocolo: string; previsao_resposta: string | null; dias_em_analise: number;
  dias_restantes_sla: number | null; status_sla: 'no_prazo' | 'atencao' | 'vencido' | 'concluido';
  orgao: { id: number; nome: string; tipo: string };
  empreendimento: { id: number; nome: string; empresa: string; municipio: string; uf: string };
  etapa: { id: number; codigo: string; nome: string } | null;
  pode_atuar_orgao: boolean; exigencias_respondidas: number; exigencias_abertas: number;
  comparativo_versoes: ComparativoVersao[];
  exigencias: {
    id: number; descricao: string; situacao: string; situacao_label: string; recebida_em: string;
    prazo_resposta: string | null; manifestacao: string; manifestada_em: string | null;
    respostas: { id: number; descricao: string; enviada_em: string; registrada_por_nome: string; nome_original: string; sha256: string; tem_comprovante: boolean }[];
  }[];
}

export interface MesaOrgao {
  orgao_usuario: string | null;
  resumo: {
    total: number; ativos: number; aguardando_parecer_orgao: number; respostas_para_avaliar: number;
    em_exigencia: number; sla_vencido: number; tempo_medio_dias: number;
  };
  protocolos: ProtocoloMesaOrgao[];
}

export interface Reuniao {
  id: number; empreendimento: number; data: string; titulo: string; participantes: string; ata: string;
  criado_por_nome: string | null; criado_em: string;
  encaminhamentos: { id: number; titulo: string; situacao: string; responsavel: string; prazo: string | null }[];
}

export interface Participacao {
  id: number; empreendimento: number; papel: string; papel_label: string; empresa: number | null; pessoa: number | null;
  nome: string; contato: { email: string; telefone: string }; observacao: string;
}

export interface Evento {
  id: number; empreendimento: number | null; empreendimento_nome: string | null; usuario_nome: string; acao: string;
  entidade: string; entidade_id: string; descricao: string; antes: Record<string, unknown> | null;
  depois: Record<string, unknown> | null; ip: string | null; criado_em: string;
}

export interface ItemPrazo {
  tipo: 'pendencia' | 'etapa' | 'exigencia' | 'protocolo' | 'validade'; data: string; titulo: string; detalhe: string;
  responsavel: string; situacao: string; empreendimento: { id: number; nome: string }; ref: number;
  atrasado: boolean; dias: number;
}

export interface Medicao {
  id: number; indicador: string; indicador_label: string; tipo: string; tipo_label: string; valor: string;
  metodo: string; data: string; registrada_por_nome: string; registrada_em: string;
}
export interface Indicadores {
  apurados: { sem_responsavel: number; devolucoes: number; tempo_exigencia: number | null; tempo_exigencia_amostras: number; tempo_dossie: number | null };
  medicoes: Medicao[];
}

export interface Acesso {
  id: number; usuario: number; usuario_nome: string; empreendimento: number; empreendimento_nome: string;
  pode_registrar: boolean; concedido_em: string; revogado_em: string | null; ativo: boolean;
}

export interface Terreno {
  id: number; empreendimento: number; endereco: string; matricula: string; cartorio: string; area_m2: string | null;
  poligono?: [number, number][]; area_calculada_m2?: string | null; divergencia_area_pct?: number | null;
  forma_aquisicao: string; forma_aquisicao_label: string; observacao: string;
}
export interface Tipologia {
  id: number; empreendimento: number; nome: string; area_privativa_m2: string | null; quartos: number | null;
  valor_estimado: string | null; total_unidades: number;
}
export interface Unidade {
  id: number; empreendimento: number; tipologia: number | null; tipologia_nome: string | null; identificacao: string;
  bloco: string; andar: number | null; situacao: string; situacao_label: string;
}

export interface RelatorioAndamento {
  empreendimento: { id: number; nome: string; empresa: string; modalidade: string; municipio: string; responsavel_interno: string | null };
  gerado_em: string;
  etapa: SeisPerguntas['etapa'];
  impedimentos: SeisPerguntas['impedimentos'];
  pendencias: PendenciaResumo[];
  protocolos: { id: number; orgao: string; numero: string; assunto: string; data_protocolo: string; previsao_resposta: string | null; situacao: string; situacao_label: string }[];
  validades: { documento: string; versao: number; validade: string; vencido: boolean }[];
  mudancas: SeisPerguntas['mudancas'];
}

// ---------------------------------------------------------------------------
// Agente Prumo
// ---------------------------------------------------------------------------
export type GravidadeAgente = 'critica' | 'alta' | 'media' | 'baixa';
export type StatusAgente = 'critico' | 'atencao' | 'em_dia' | 'concluido';
export type ChaveQuadrante = 'agir' | 'planejar' | 'resolver' | 'monitorar';

export interface AchadoAgente {
  tipo: 'status' | 'documento' | 'pendencia' | 'prazo' | 'exigencia' | 'edital';
  gravidade: GravidadeAgente;
  titulo: string;
  detalhe: string;
  link: string;
  chave: string;
  empreendimento_id: number;
  empreendimento_nome: string;
  ref: number | null;
}

export interface DocumentoAgente {
  id: number; titulo: string; tipo: string; tipo_id: number; etapa: string | null; versao: number | null;
  validade: string | null; situacao: string | null; atendido: boolean; devolvido: boolean; em_exigencia: boolean; vencido: boolean;
}

export interface ProcessoAgente {
  id: number; nome: string; empresa: string; empresa_id: number; municipio: string; uf: string;
  fase: string | null; fase_nome: string; progresso: Progresso; status: StatusAgente; status_label: string;
  risco: number; impacto: number; urgencia: number; quadrante: ChaveQuadrante;
  pendencias_abertas: number; impeditivas: number; atrasadas: number; sem_responsavel: number;
  exigencias_abertas: number; protocolos_abertos: number; documentos_total: number;
  documentos_vencidos: number; documentos_a_vencer: number; documentos_devolvidos: number; documentos_em_exigencia: number;
  requisitos_faltando: number; proximo_prazo: string | null; dias_para_prazo: number | null;
  achados: AchadoAgente[]; contagem: Record<GravidadeAgente, number>; documentos: DocumentoAgente[];
}

export interface GrupoQuadrante {
  chave: ChaveQuadrante; titulo: string; descricao: string; tom: string; total: number; itens: ProcessoAgente[];
}

export interface NotificacaoAgente {
  id: number; tipo: string; tipo_label: string; gravidade: GravidadeAgente; gravidade_label: string;
  titulo: string; detalhe: string; link: string; empreendimento_id: number | null; empreendimento_nome: string | null;
  lida: boolean; criada_em: string; resolvida_em: string | null;
}

export interface NotificacoesAgente {
  total: number; nao_lidas: number; por_gravidade: Record<GravidadeAgente, number>; itens: NotificacaoAgente[];
}

export interface EditalItem {
  grupo: string; requisito: string; base: string; situacao: 'ok' | 'faltante' | 'vencido' | 'pendente';
  documento: string | null; documento_id?: number | null; versao_id?: number | null; sha256?: string | null;
  validade: string | null; detalhe: string; modelo_declaracao?: 'menor_aprendiz' | 'integridade_anexo_v' | null;
}
export interface EditalValidacao {
  empreendimento: { id: number; nome: string };
  empresas: { id: number; nome: string }[];
  itens: EditalItem[];
  resumo: { ok: number; faltantes: number; vencidos: number; pendentes: number };
  verificado_em: string;
}

export interface CartaoAgente {
  tipo: string; gravidade: GravidadeAgente; titulo: string; detalhe: string; link: string;
}
export interface DadosAgente {
  tipo: string; cartoes?: CartaoAgente[]; sugestoes?: string[]; processo?: ProcessoAgente;
  resumo?: VisaoAgente['resumo']; edital?: EditalValidacao; notificacoes?: NotificacoesAgente;
  quadrante?: GrupoQuadrante[];
}
export interface MensagemAgente {
  id: number; papel: 'usuario' | 'agente'; conteudo: string; dados: DadosAgente | null; criada_em: string;
}

export interface VisaoAgente {
  gerado_em: string;
  resumo: {
    processos: number; criticos: number; atencao: number; em_dia: number; achados: number;
    criticos_achados: number; altos: number; pendencias_atrasadas: number; documentos_vencidos: number;
    documentos_a_vencer: number; requisitos_faltando: number; notificacoes_nao_lidas: number;
  };
  processos: ProcessoAgente[];
  quadrante: GrupoQuadrante[];
  notificacoes: NotificacoesAgente;
  documentos: AchadoAgente[];
  sugestoes: string[];
  ultima_verificacao: string | null;
  notificacoes_criadas?: number;
}
