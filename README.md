# Prumo — Plataforma de Gestão de Empreendimentos

Plataforma da **Repasse CCA** (Teresina/PI) para a consultoria de incorporação, construída a partir do
*Documento de Abertura do Projeto v1.0 (03/11/2026)*. Centrada no empreendimento, responde a qualquer
momento às seis perguntas do projeto:

1. Em que etapa está? · 2. O que impede o avanço? · 3. Quem precisa agir e até quando?
4. Qual documento ou decisão fundamenta a pendência? · 5. Qual é a próxima providência?
6. O que mudou desde a última reunião?

> Ferramenta própria da Repasse CCA, sem vínculo oficial com a CAIXA, prefeituras ou cartórios.
> Progresso documental mede trabalho feito, não chance de aprovação.

## Alinhamento ao Edital CAIXA LC 243/7081-2026 (Hub de Moradia — Piloto B2G)

O edital busca uma **plataforma central integradora, modular, parametrizável e interoperável** para digitalizar e dar
rastreabilidade ao licenciamento e à regularização de empreendimentos habitacionais. Como o Prumo responde a cada critério (item 7.2):

| Critério (peso) | O que o edital pede | No Prumo |
|---|---|---|
| 1. Potencial de resolução (25%) | jornada, menos retrabalho, rastreabilidade, status e pendências, fluxo entre CAIXA, municípios e incorporadoras | Jornada de 47 etapas; pendências com dono e evidência; **perfil Órgão** (CAIXA/prefeitura registram exigências, manifestações e decisões nos próprios protocolos); **central de avisos** |
| 2. Viabilidade técnica e interoperabilidade (20%) | SaaS, segurança, **APIs**, integração, **CDE/BIM/IFC**, atender com e sem BIM | **API v1 com chaves e escopos** (`/api/v1/…`), documentação **OpenAPI** em `/api/docs`; marcação **BIM/IFC** por empreendimento e por arquivo; sem BIM, basta PDF |
| 5. Custo-benefício, segurança e governança (10%) | LGPD, segurança, auditabilidade | Histórico imutável no banco, **login em duas etapas (TOTP)**, chaves de API só com hash, menor privilégio |
| 6. Inovação e diferenciais (20%) | checklists inteligentes, **rule-checking**, **dashboards**, **georreferenciamento**, análise de dados, governança documental, UX | **Verificação automática de regras** com nota de conformidade (venda antes do registro — art. 32, obra sem alvará, documentos vencidos…); **Análise da carteira** com gráficos; **mapa da carteira** e seleção de localização |

Cada alerta automático informa a natureza da sua fonte (norma oficial, orientação, método) e não substitui a análise dos órgãos.

## Agente Prumo — verificação contínua, avisos e conversa

A tela **Agente Prumo** (`/agente`) transforma a jornada em uma rotina de acompanhamento. O agente é
**determinístico e auditável**: cada achado nasce de uma regra explícita (prazo, validade, situação do
documento, exigência do órgão ou requisito da jornada), sem IA externa e sem inventar dados.

| O que faz | Como |
|---|---|
| Verifica o status | Lê jornada, pendências, protocolos, exigências, documentos e regras legais; calcula risco, impacto e urgência |
| Valida documentos | Aponta vencidos, a vencer, devolvidos, em exigência, sem versão e requisitos ainda não localizados |
| Avisa o usuário | Persiste notificações por usuário, com deduplicação por impressão digital e resolução automática quando o achado desaparece; o menu mostra o contador de não lidas |
| Conversa | Chat com histórico por usuário; entende carteira, processo pelo nome, prazos, pendências, documentos, quadrante e dossiê CAIXA |
| Prioriza | Quadrante **impacto × urgência** com quatro grupos: Agir agora, Planejar, Resolver rápido e Monitorar |
| Prepara a habilitação | Checklist do item 9 do Edital CAIXA LC 0243/7081-2026 (jurídica, fiscal, econômico-financeira, declarações e integridade) |

Endpoints: `GET /api/agente/visao`, `POST /api/agente/verificar`, `GET|POST /api/agente/conversa|chat`,
`GET /api/agente/edital?empreendimento=<id>` e `POST /api/agente/notificacoes/<id>/ler`.
O dossiê e os avisos são **apoio à decisão**; a habilitação é decidida pela Comissão Especial da CAIXA.

## Stack

| Camada | Tecnologia |
|---|---|
| Frontend | Angular 21 (standalone, signals, zoneless, control flow), **Tailwind CSS v4** com design system próprio, Leaflet, Inter local |
| Backend | Django 5.2 LTS + Django REST Framework, sessão + CSRF |
| Banco | PostgreSQL 17 (Docker, porta **5434**) com gatilhos de imutabilidade |

## Como rodar

Pré-requisitos: Docker, Python 3.12, Node 22 e Yarn.

```bash
./iniciar.sh                       # sobe Postgres, API (127.0.0.1:8010) e Angular (127.0.0.1:4200)
cd backend && .venv/bin/python manage.py dados_demo   # opcional: dados FICTÍCIOS de demonstração
```

Acesse **http://127.0.0.1:4200**. Contas de demonstração (senha `Prumo#Demo2026`):

| E-mail | Perfil |
|---|---|
| admin@prumo.local | Administrador |
| marina@prumo.local, rafael@prumo.local | Equipe interna |
| paulo.sena@prumo.local | Profissional restrito (Carnaúbas e Mirante, com registro) |
| lucia@prumo.local | Cliente (Carnaúbas e Jardins, só consulta) |
| analista.pmt@prumo.local | Órgão — Prefeitura de Teresina (Carnaúbas) |
| gerente.caixa@prumo.local | Órgão — CAIXA (Carnaúbas) |

Para criar o primeiro administrador num banco vazio: `python manage.py createsuperuser`.

## Funcionalidades (Anexo F)

- **Cadastros**: empresas (CNPJ validado), pessoas (CPF validado), vínculos societários, participantes por papel.
- **Jornada**: modelo versionado com **47 etapas em 13 fases** (Anexo A), dependências, condição de aplicação
  ("não se aplica" com justificativa), fonte e classificação de cada regra. Concluir exige dependências resolvidas,
  documentos esperados conferidos e evidência; reabrir exige motivo e marca dependentes para revisão; ciclos recusados.
- **Documentos**: 48 tipos (Anexo B), cadastro único com vínculo a vários empreendimentos, versões com SHA-256
  (a anterior vira "superada"), validade com alertas, situações com regras (aprovação só pela equipe, com órgão, data e evidência).
- **Pendências**: origem, fundamento, responsável (equipe, participante ou órgão), prazo, prioridade, impeditiva,
  próxima providência; conclusão só com evidência; cancelamento/reabertura só pela equipe, com motivo.
- **Ciclo do órgão**: protocolo → exigência (vira pendência impeditiva) → resposta → manifestação → decisão com arquivo.
- **Reuniões** com ata e encaminhamentos; **resumo para reunião** ("o que mudou desde…").
- **Painel da carteira**, **prazos** (janela ajustável), **visão por responsável**, **texto para WhatsApp**
  (revisão e envio manual), **relatório de andamento** imprimível em PDF, **indicadores do piloto**.
- **Agente Prumo**: verificação de status, validação documental, notificações persistidas, chat e quadrante
  de prioridades (impacto × urgência), com dossiê de habilitação do Edital CAIXA LC 0243/7081-2026.
- **Exportações** CSV (carteira, pendências, documentos com hash) e JSON por empreendimento.
- **Histórico imutável** com antes/depois e IP; **registro de acessos**; **backup** com manifesto de hashes.

## Segurança (cap. 12)

- Autorização no servidor em todas as telas, arquivos e exportações; quem não tem acesso recebe **404**.
- Senhas ≥ 12 caracteres, sem senhas comuns/numéricas/parecidas com o nome; senha provisória trocada no 1º acesso.
- Bloqueio após 5 falhas em 15 min por conta e limite por IP. Sessão de 8 h, encerrada ao fechar o navegador.
- CSP restritiva e `no-store` na API; arquivos fora do código (`PRUMO_DADOS_DIR`), nomes aleatórios, download só como anexo autorizado.
- Versões, situações, evidências, respostas, decisões, histórico, medições e acessos são **imutáveis**
  na aplicação e por **gatilhos no PostgreSQL** (nem um `UPDATE` direto passa).

- Login em duas etapas (TOTP) opcional por usuário, configurável em **Segurança da conta**; o administrador pode redefinir.

Pendentes para a fase 1 (antes de acesso externo): HTTPS e hospedagem no Brasil, criptografia em repouso, tornar MFA obrigatório.
O mapa usa blocos do OpenStreetMap (serviço externo); para operação isolada, troque por um servidor de mapas próprio.

## Operação

```bash
cd backend
.venv/bin/python manage.py test                       # 23 testes de aceitação (Anexo C + Agente Prumo)
.venv/bin/python manage.py backup --destino /disco/protegido
.venv/bin/python manage.py verificar_backup /disco/protegido/prumo-AAAAMMDD-HHMMSS
```

## Estrutura

```
backend/
  config/         configurações, URLs
  contas/         usuários, perfis, login com limite de tentativas, registro de acessos
  nucleo/         cadastros, jornada, documentos, pendências, protocolos, reuniões, histórico, relatórios
  incorporacao/   terrenos, tipologias, unidades e a carga do modelo base (Anexos A e B)
frontend/src/
  styles/         design tokens e componentes base
  app/core/       API, autenticação, guards, rótulos
  app/shared/     ícones, modal acessível, selos, pipes
  app/features/   painel, agente, empreendimentos (+ abas), prazos, responsáveis, cadastros, gestão, relatório
```
