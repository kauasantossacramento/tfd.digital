# MANUAL DE DESENVOLVIMENTO — SISTEMA TFD DIGITAL
### Documento técnico de referência para agente de IA / equipe de desenvolvimento
**Projeto:** Sistema Web de Gestão de Tratamento Fora de Domicílio (TFD)
**Cliente-modelo:** Secretarias Municipais de Saúde (replicável por município)
**Desenvolvedor:** KS TEC SOLUÇÕES DE TECNOLOGIA LTDA — CNPJ 62.501.281/0001-13
**Stack obrigatória:** Django + PostgreSQL + Celery + Redis + Docker
**Modelo de distribuição:** Single-Tenant Físico (uma instância/banco por prefeitura)
**Referência visual:** Sistema SIGAL (Prefeitura de Valença/BA)

---

## COMO USAR ESTE MANUAL

Este documento é a especificação mestra do projeto. Ele está organizado em **fases sequenciais**, cada uma com objetivo, entregáveis, modelagem envolvida, telas a construir e critérios de aceite. Um agente de IA (ou desenvolvedor humano) deve executar as fases **em ordem**, sem pular etapas, pois cada fase depende das entidades e da infraestrutura criadas na anterior.

Antes de iniciar qualquer fase, releia:
1. A seção **2. Arquitetura do Sistema** (estrutura de apps, modelo de dados);
2. A seção **3. Sistema de Design (UX/UI)** (para que toda tela nova nasça consistente);
3. Os **critérios de aceite** da fase específica antes de considerá-la concluída.

Nada deve ser "hardcoded" por município. Tudo que for visual (cores, logo, brasão, nome da prefeitura, banner) ou textual (nome do programa, telefone da secretaria) deve vir de configuração — pois o mesmo código-fonte será clonado para dezenas de municípios diferentes (modelo Single-Tenant Físico, um banco de dados e um servidor por prefeitura, conforme documento de arquitetura de DevOps anexo ao projeto).

---

## 1. VISÃO GERAL DO PRODUTO

### 1.1 O que é o sistema

Uma plataforma web onde o **cidadão** (paciente do SUS) solicita, acompanha e gerencia seus processos de **Tratamento Fora de Domicílio (TFD)** junto à Secretaria Municipal de Saúde, e onde a **Secretaria** analisa, aprova, agenda viagens e se comunica com o paciente sobre cada etapa — tudo isso sem necessidade de o cidadão se deslocar fisicamente, exceto para a entrega presencial de documentos quando exigido.

### 1.2 Problema que resolve

Hoje o processo de TFD é majoritariamente manual: papel, filas, ligações telefônicas, planilhas soltas na secretaria e nenhuma visibilidade para o paciente sobre o andamento do seu pedido. O sistema digitaliza esse fluxo de ponta a ponta, mantendo a exigência legal de laudo médico e documentação, mas eliminando a opacidade do processo.

### 1.3 Princípio de design mais importante do projeto

> **O público-alvo do sistema é, em grande parte, formado por pessoas com baixa familiaridade digital: idosos, pessoas com pouca escolaridade, pacientes debilitados e seus familiares.**

Isso não é um detalhe de UX — é o requisito não-funcional mais importante do projeto e deve guiar toda decisão de tela, texto e fluxo. Interfaces "bonitas mas confusas" são uma falha de produto aqui. Simplicidade, linguagem clara e assistência ativa (IA + voz) têm prioridade sobre qualquer sofisticação visual.

### 1.4 Modelo de negócio / distribuição

- **Arquitetura Single-Tenant Físico:** cada prefeitura contratante recebe seu próprio servidor, seu próprio banco de dados PostgreSQL e seu próprio arquivo `.env`. Não há dados de municípios diferentes compartilhando tabelas.
- **Código-fonte único:** o mesmo repositório é implantado em todos os municípios; a personalização (nome, cores, logo, brasão, banner) é 100% dirigida por configuração, nunca por fork de código.
- **Administração DEV:** um painel especial, acessível apenas pela KS TEC, permite ajustar a identidade visual de cada instância sem tocar em código (ver Fase 7).

### 1.5 Personas

| Persona | Quem é | Necessidade principal |
|---|---|---|
| **Paciente/Cidadão** | Usuário do SUS que precisa de TFD; frequentemente idoso ou com baixa literacia digital | Solicitar, entender o que falta, saber a data/hora/veículo da viagem, sem confusão |
| **Responsável/Familiar** | Cadastra e acompanha em nome de um paciente menor, idoso ou com deficiência | Mesma experiência do paciente, com vínculo de responsabilidade |
| **Atendente TFD (Secretaria)** | Servidor que recebe, triagem e organiza solicitações | Fila de trabalho clara, poucos cliques, busca rápida |
| **Médico Auditor / Comissão Reguladora** | Avalia tecnicamente o laudo e aprova/nega | Visualizar laudo e exames rapidamente, decisão registrada e justificada |
| **Coordenador/Gestor da Secretaria** | Supervisiona indicadores, aprova casos críticos, gerencia agenda de viagens/veículos | Dashboard, relatórios, visão de fila e SLA |
| **Motorista/Logística** (opcional, fase avançada) | Recebe a escala de viagens | Lista de passageiros e horários do dia |
| **Administrador DEV (KS TEC)** | Equipe interna que configura e mantém cada instância | Trocar identidade visual, monitorar saúde do sistema, sem mexer em código |

---

## 2. ARQUITETURA DO SISTEMA

### 2.1 Stack tecnológica

- **Backend:** Django 5.x (LTS mais recente disponível), Python 3.12+
- **Banco de dados:** PostgreSQL 15+
- **Fila assíncrona:** Celery + Redis (broker e result backend)
- **Frontend:** Django Templates + HTMX (para interatividade sem SPA pesada) + Alpine.js (micro-interações) + CSS puro/utilitário (sem dependência de frameworks JS pesados, mantendo o site leve para conexões de internet ruins, comuns em municípios pequenos)
- **Autenticação:** Django auth nativo customizado (`AbstractUser`), com 2FA opcional para perfis internos (Secretaria)
- **Armazenamento de arquivos:** sistema de arquivos local com criptografia em repouso ou S3-compatível (MinIO), configurável por `.env`
- **Assinatura/validação de documentos:** geração de PDF com código de verificação único (mesmo padrão usado no SIGAL)
- **IA (assistente e leitura de tela):**
  - Assistente conversacional: **Google Gemini API** via backend (chave `GEMINI_API_KEY` lida do `.env` de cada instância, nunca exposta ao frontend); modelo configurável por variável de ambiente (`GEMINI_MODEL`) para permitir trocar de versão sem alterar código — mesmo padrão de integração de IA já usado em outros projetos da KS TEC
  - Leitura de tela por voz: Web Speech API (`SpeechSynthesis`) no navegador — não depende de serviço externo pago, funciona offline no client
  - Reconhecimento de voz (opcional, fase avançada): Web Speech API (`SpeechRecognition`) para navegação por comando de voz
- **Containerização:** Docker + docker-compose (app, db, redis, celery worker, celery beat, nginx)
- **CI/CD:** GitHub Actions (build de imagem) + Ansible (distribuição multi-servidor) — ver seção 9
- **Observabilidade:** Sentry (erros) + Grafana/Prometheus (saúde do servidor), ambos reportando a um painel central da KS TEC
- **PWA (Progressive Web App):** `manifest.json` dinâmico por município (nome, ícone e cor lidos de `ConfiguracaoInstitucional`) + Service Worker para cache de assets estáticos e prompt de instalação ("Adicionar à tela inicial") — ver seção 3.12
- **Iconografia:** biblioteca própria de ícones SVG ilustrados (documentos, cartão SUS, etc.), inline no template ou como sprite `<symbol>`, sempre herdando `currentColor`/variáveis de cor do tenant — ver seção 3.11

### 2.2 Estrutura de apps Django

Cada app tem responsabilidade única (Single Responsibility). Isso facilita manutenção quando o sistema crescer para múltiplos municípios com o mesmo código-base.

```
tfd_sistema/
├── config/                     # settings, urls raiz, wsgi/asgi
│   ├── settings/
│   │   ├── base.py
│   │   ├── dev.py
│   │   └── prod.py
│   ├── urls.py
│   └── celery.py
│
├── core/                       # utilitários cross-app, mixins, middlewares
│   ├── mixins.py                # LoginRequiredMixin customizado, RoleRequiredMixin
│   ├── validators.py            # CPF, CNS, CEP
│   ├── middleware.py            # auditoria, rate-limit de tentativas de login
│   └── templatetags/
│
├── tenant_config/               # configuração visual/institucional (white-label)
│   ├── models.py                # ConfiguracaoInstitucional (singleton por instância)
│   ├── context_processors.py    # injeta cores/logo em todos os templates
│   └── views.py                 # painel admin DEV
│
├── accounts/                    # autenticação, perfis, permissões
│   ├── models.py                # Usuario (AbstractUser customizado)
│   ├── forms.py
│   ├── views.py                 # login, cadastro, recuperação de senha
│   └── permissions.py           # RBAC (Paciente, Atendente, Auditor, Gestor, Admin)
│
├── pacientes/                   # cadastro e dados do cidadão
│   ├── models.py                # Paciente, Acompanhante, EnderecoPaciente
│   ├── forms.py                 # WizardForms segmentados
│   ├── views.py                 # FormWizard de cadastro
│   └── wizard.py                # lógica do wizard + salvamento de rascunho
│
├── solicitacoes/                # núcleo do negócio: pedidos de TFD
│   ├── models.py                # SolicitacaoTFD, LaudoMedico, DocumentoAnexo,
│   │                             # HistoricoSolicitacao, TipoTratamento, Especialidade
│   ├── forms.py
│   ├── views.py                 # criação, listagem, detalhe, timeline
│   ├── services.py               # regras de negócio (máquina de estados)
│   └── signals.py                # dispara notificações em mudanças de status
│
├── agenda/                      # agendamento de viagens e logística
│   ├── models.py                # Viagem, UnidadeReferencia, VeiculoEscalado
│   ├── views.py
│   └── services.py
│
├── notificacoes/                # comunicação com o paciente
│   ├── models.py                # Notificacao (in-app), LogEnvio (email/SMS/whatsapp)
│   ├── services.py               # NotificationService (canal-agnóstico)
│   └── tasks.py                  # tarefas assíncronas de envio (Celery)
│
├── integracao_esus/             # módulo isolado de integração externa
│   ├── services/
│   │   └── esus_api_client.py   # único arquivo que fala com o e-SUS
│   ├── models.py                 # LogIntegracao
│   ├── tasks.py                  # Celery: envio assíncrono + retry/backoff
│   └── serializers.py            # payload LEDI APS
│
├── ia_assistente/                # assistente de IA e acessibilidade
│   ├── services.py               # cliente da API Gemini
│   ├── views.py                  # endpoint de chat (AJAX/HTMX)
│   └── prompts.py                # prompts de sistema por contexto de tela
│
├── auditoria/                    # trilha de auditoria e LGPD
│   ├── models.py                 # LogAcesso, LogAlteracaoDado, ConsentimentoLGPD
│   └── middleware.py
│
├── dashboard/                    # painéis (paciente e secretaria)
│   ├── views_paciente.py
│   └── views_secretaria.py
│
├── static/
│   ├── css/design-tokens.css     # variáveis de cor injetadas por município
│   └── js/
│
└── templates/
    ├── base.html
    ├── components/                # botões, cards, badges, stepper — reuso total
    ├── pacientes/
    ├── solicitacoes/
    ├── dashboard/
    └── emails/
```

### 2.3 Modelo de dados (entidades principais)

> Nomenclatura em português, seguindo o domínio do SUS, para facilitar validação por servidores da secretaria que não são técnicos.

#### `ConfiguracaoInstitucional` (tenant_config) — *singleton por instância*
| Campo | Tipo | Observação |
|---|---|---|
| nome_municipio | CharField | Ex.: "Valença" |
| nome_programa | CharField | Ex.: "TFD Valença Digital" (customizável) |
| logo | ImageField | Logo da gestão |
| brasao | ImageField | Brasão oficial da prefeitura |
| banner_capa | ImageField | Banner da home |
| cor_primaria | CharField (hex) | Injetada via CSS custom properties |
| cor_secundaria | CharField (hex) | |
| telefone_secretaria | CharField | Exibido em toda tela de contato/ajuda |
| endereco_secretaria | CharField | |
| distancia_minima_km | IntegerField | Default 50, ajustável por regulamentação estadual |
| habilitar_assistente_voz | BooleanField | Liga/desliga por instância |
| texto_ajuda_home | TextField | Editável pelo admin DEV |

#### `Usuario` (accounts) — estende `AbstractUser`
| Campo | Tipo |
|---|---|
| cpf | CharField (único, validado) |
| telefone | CharField |
| tipo_perfil | CharField (choices: `PACIENTE`, `ATENDENTE`, `AUDITOR`, `GESTOR`, `MOTORISTA`, `ADMIN_DEV`) |
| primeiro_acesso | BooleanField |
| aceite_termos_lgpd_em | DateTimeField |

#### `Paciente` (pacientes)
| Campo | Tipo |
|---|---|
| usuario | OneToOne → Usuario |
| nome_completo | CharField |
| data_nascimento | DateField |
| cartao_sus | CharField (validado, 15 dígitos) |
| rg / orgao_emissor | CharField |
| nome_mae | CharField |
| endereco (cep, logradouro, numero, bairro, cidade, uf) | — |
| telefone_contato | CharField |
| telefone_alternativo | CharField (opcional) |
| eh_pcd | BooleanField |
| eh_idoso | BooleanField (calculado a partir da idade ≥ 60) |
| responsavel_legal | ForeignKey → Usuario (nullable — para cadastros feitos por terceiros) |
| cadastro_completo | BooleanField |
| rascunho_wizard_step | IntegerField (para retomar wizard onde parou) |
| rascunho_wizard_dados | JSONField (armazena progresso não finalizado) |

#### `Acompanhante` (pacientes)
| Campo | Tipo |
|---|---|
| nome_completo, cpf, rg, telefone | — |
| parentesco | CharField |
| vinculado_a | ForeignKey → SolicitacaoTFD |

#### `TipoTratamento` / `Especialidade` (solicitacoes) — tabelas de domínio configuráveis pela secretaria
| Campo | Tipo |
|---|---|
| nome | CharField |
| ativo | BooleanField |

#### `SolicitacaoTFD` (solicitacoes) — **entidade central do sistema**
| Campo | Tipo | Observação |
|---|---|---|
| protocolo | CharField (único, gerado automaticamente, ex.: `TFD-2026-000123`) | |
| paciente | ForeignKey → Paciente | |
| especialidade | ForeignKey → Especialidade | |
| tipo_tratamento | ForeignKey → TipoTratamento | |
| cidade_origem | CharField | preenchido automaticamente pelo cadastro |
| cidade_destino | CharField | |
| unidade_referencia | ForeignKey → UnidadeReferencia (nullable até agendamento) | |
| necessita_acompanhante | BooleanField | |
| justificativa_acompanhante | TextField (nullable) | |
| status | CharField (choices, ver **máquina de estados** abaixo) | |
| data_criacao | DateTimeField | |
| data_ultima_atualizacao | DateTimeField | |
| responsavel_analise | ForeignKey → Usuario (nullable) | atendente/auditor designado |
| motivo_negativa | TextField (nullable) | obrigatório se status = NEGADO |
| pendencia_descricao | TextField (nullable) | obrigatório se status = DOCUMENTACAO_PENDENTE |
| observacoes_internas | TextField (nullable) | visível apenas para secretaria |

**Máquina de estados de `status`:**

```
RASCUNHO
   │  (paciente envia)
   ▼
AGUARDANDO_ANALISE
   │  (atendente faz triagem)
   ▼
EM_ANALISE ──────────────┐
   │                     │ (falta documento/laudo incompleto)
   │ (auditor aprova)    ▼
   │              DOCUMENTACAO_PENDENTE
   │                     │ (paciente reenvia)
   │                     └──────► volta para EM_ANALISE
   ▼
APROVADO
   │  (secretaria define data/veículo/unidade)
   ▼
AGENDADO
   │  (data da viagem chega)
   ▼
CONCLUIDO

  (em qualquer ponto antes de CONCLUIDO, pode ir para:)
NEGADO         — com motivo_negativa obrigatório
CANCELADO      — cancelado pelo paciente ou pela secretaria
```

Cada transição de estado **deve** gerar automaticamente:
1. Um registro em `HistoricoSolicitacao` (auditoria/timeline);
2. Uma `Notificacao` para o paciente, com linguagem simples explicando o que aconteceu e o que fazer a seguir.

#### `LaudoMedico` (solicitacoes)
| Campo | Tipo |
|---|---|
| solicitacao | OneToOne → SolicitacaoTFD |
| arquivo_pdf | FileField |
| nome_medico_assistente | CharField |
| crm_medico | CharField |
| unidade_saude_origem | CharField |
| cid10 | CharField (opcional, mas recomendado) |
| justificativa_tecnica | TextField |
| data_emissao | DateField |

#### `DocumentoAnexo` (solicitacoes) — genérico para qualquer arquivo comprobatório
| Campo | Tipo |
|---|---|
| solicitacao | ForeignKey → SolicitacaoTFD |
| tipo_documento | CharField (choices: `CNS`, `RG`, `CPF`, `COMPROVANTE_RESIDENCIA`, `EXAME`, `LAUDO`, `OUTRO`) |
| arquivo | FileField (PDF/JPG/PNG, com limite de tamanho e validação de tipo MIME) |
| enviado_em | DateTimeField |
| status_validacao | CharField (choices: `PENDENTE`, `VALIDO`, `REJEITADO`) |
| motivo_rejeicao | TextField (nullable) |

#### `HistoricoSolicitacao` (solicitacoes) — timeline auditável, somente leitura para o paciente
| Campo | Tipo |
|---|---|
| solicitacao | ForeignKey → SolicitacaoTFD |
| status_anterior / status_novo | CharField |
| autor | ForeignKey → Usuario (nullable — sistema pode gerar automaticamente) |
| descricao | TextField (linguagem simples, voltada ao paciente) |
| criado_em | DateTimeField |

#### `UnidadeReferencia` (agenda)
| Campo | Tipo |
|---|---|
| nome, cidade, endereco, telefone | — |

#### `Viagem` (agenda)
| Campo | Tipo |
|---|---|
| solicitacao | OneToOne → SolicitacaoTFD |
| data_viagem, horario_saida | DateField / TimeField |
| local_embarque | CharField |
| veiculo | CharField (placa/identificação) |
| motorista_nome | CharField (opcional) |
| status_viagem | CharField (choices: `AGENDADA`, `REALIZADA`, `REMARCADA`, `CANCELADA`) |

#### `Notificacao` (notificacoes)
| Campo | Tipo |
|---|---|
| destinatario | ForeignKey → Usuario |
| solicitacao | ForeignKey → SolicitacaoTFD (nullable) |
| titulo, mensagem | CharField / TextField |
| lida | BooleanField |
| canal | CharField (choices: `IN_APP`, `EMAIL`, `SMS`, `WHATSAPP`) |
| criado_em | DateTimeField |

#### `ConfiguracaoIntegracaoEsus` (integracao_esus) — *singleton por instância, editável apenas pelo Admin DEV*
| Campo | Tipo | Observação |
|---|---|---|
| habilitado | BooleanField (default `False`) | Liga/desliga a integração inteira; se `False`, nenhuma tarefa de envio ao e-SUS é sequer enfileirada |
| endpoint_url | URLField | Pré-preenchido no primeiro acesso com o endpoint padrão do LEDI APS/e-SUS, mas **editável** — municípios com instância on-premise do e-SUS podem ter URL própria |
| cnes_unidade_padrao | CharField (nullable) | Código CNES padrão de referência, quando aplicável |
| token_cifrado | TextField | Token/chave de API armazenado com **criptografia simétrica reversível** (nunca texto plano) — ver nota técnica abaixo |
| token_ultimos_digitos | CharField (4 chars) | Só para exibição mascarada na tela (`•••• 4a1f`); nunca o valor completo |
| status_ultima_verificacao | CharField (choices: `NUNCA_TESTADO`, `SUCESSO`, `FALHA`) | Resultado do botão "Testar Conexão" |
| testado_em | DateTimeField (nullable) | |
| atualizado_por | ForeignKey → Usuario | Auditoria de quem alterou a configuração |
| atualizado_em | DateTimeField | |

> **Nota técnica — por que criptografia reversível, e não hash.** O pedido original é para "guardar em hash", mas vale um esclarecimento técnico importante: hash (SHA-256, bcrypt etc.) é uma função de **mão única** — ótima para senhas, que só precisam ser *verificadas*, nunca recuperadas. O token de API do e-SUS é diferente: o `esus_api_client.py` precisa **ler o valor original** a cada chamada, para enviá-lo como cabeçalho de autenticação à API externa. Se fosse armazenado como hash, seria impossível recuperá-lo, e a integração nunca funcionaria. Por isso, o requisito de "nunca guardar em texto plano" é implementado corretamente com **criptografia simétrica reversível** (`Fernet`, via `django-cryptography` ou `cryptography.fernet`), não com hash. A chave que cifra/decifra (`ESUS_TOKEN_ENCRYPTION_KEY`) fica exclusivamente no `.env` do servidor daquele município — nunca no banco de dados — separando "onde o segredo mora" (banco, cifrado) de "o que destrava o segredo" (arquivo do servidor). Assim, um vazamento isolado do banco de dados não é suficiente para expor o token.

#### `LogIntegracao` (integracao_esus)
| Campo | Tipo |
|---|---|
| solicitacao | ForeignKey → SolicitacaoTFD |
| payload_enviado | JSONField |
| resposta_recebida | JSONField (nullable) |
| status_envio | CharField (choices: `SUCESSO`, `FALHA`, `AGUARDANDO_RETRY`, `INTEGRACAO_DESABILITADA`) |
| tentativas | IntegerField |
| proxima_tentativa_em | DateTimeField (nullable) |

#### `LogAcesso` / `ConsentimentoLGPD` (auditoria)
Trilha de quem acessou dados sensíveis de saúde de quem, quando, e registro do aceite dos termos de uso e LGPD no primeiro cadastro.

### 2.4 Segurança e conformidade (LGPD)

Dados de TFD são **dados sensíveis de saúde** (Art. 5º, II da LGPD). Requisitos obrigatórios:

- **Criptografia em trânsito:** HTTPS obrigatório em todo ambiente (nunca servir a aplicação em HTTP puro, nem em homologação).
- **Criptografia em repouso:** campos sensíveis (CNS, CPF, RG) armazenados com criptografia de aplicação (`django-cryptography` ou equivalente), além da criptografia de disco do servidor.
- **Controle de acesso por papel (RBAC):** um atendente não pode ver dados de saúde de pacientes fora de sua secretaria; um auditor médico vê o laudo, mas o atendente administrativo pode ter acesso restrito ao CID (configurável).
- **Log de auditoria imutável:** toda leitura de dado sensível de um paciente por um funcionário da secretaria é registrada em `LogAcesso` (quem, quando, o quê).
- **Consentimento explícito:** tela de aceite de termos de uso e política de privacidade no primeiro acesso, com registro de data/hora/versão do termo aceito.
- **Direito de exclusão/portabilidade:** o admin DEV deve ter uma rotina de anonimização/exportação de dados de um paciente mediante solicitação, conforme LGPD.
- **Rate limiting e proteção de login:** bloqueio progressivo após tentativas de senha incorretas (`django-axes` ou middleware customizado).
- **Sessões:** expiração automática por inatividade (crítico para computadores compartilhados em UBS ou lan houses usadas por pacientes).

### 2.5 Integração com e-SUS APS (referência)

O módulo `integracao_esus` segue estritamente o padrão já definido pela equipe:

- `services/esus_api_client.py`: único ponto de contato com a API externa (padrão *anti-corruption layer* — a lógica de domínio do TFD nunca conhece o formato do e-SUS diretamente).
- **Assíncrono via Celery:** qualquer ação que precise refletir no prontuário do e-SUS (ex.: aprovação e agendamento do TFD) dispara uma tarefa em background; a interface do funcionário **nunca trava esperando** essa chamada externa.
- **Resiliência:** falhas de rede da prefeitura acionam retry automático com *exponential backoff* (ex.: 5 min, 15 min, 45 min, até um limite configurável), e cada tentativa é registrada em `LogIntegracao` para auditoria e para que o admin DEV veja o status em um painel de saúde da integração.
- **Autenticação por instância:** `URL_ESUS` e `TOKEN_ESUS` residem exclusivamente no `.env` daquele servidor — nunca no código-fonte, nunca no banco de dados sem criptografia.

---

## 3. SISTEMA DE DESIGN (UX/UI)

### 3.1 Princípios não-negociáveis

1. **Uma tarefa por tela.** Nunca misturar "preencher dados" com "ler instruções longas" na mesma tela sem separação visual clara.
2. **Linguagem do cidadão, não do sistema.** Nunca mostrar "Status: EM_ANALISE" cru. Sempre traduzir: *"Seu pedido está sendo avaliado pela equipe médica."*
3. **Sempre mostrar o próximo passo.** Toda tela de acompanhamento deve responder à pergunta implícita do paciente: *"E agora, o que eu faço?"*
4. **Nada se perde.** Rascunhos são salvos automaticamente. Ninguém preenche um formulário longo duas vezes por ter fechado o navegador sem querer.
5. **Toque grande, texto grande.** Público majoritariamente idoso: botões com no mínimo 44×44px de área de toque, corpo de texto nunca abaixo de 16px, contraste mínimo AA (WCAG 2.1).
6. **Ajuda sempre visível, nunca escondida.** O assistente de IA (chat + voz) fica acessível em todas as telas, como já ocorre no SIGAL (ícone flutuante no canto inferior direito).
7. **Zero jargão técnico ou administrativo** nas telas do paciente. Termos como "protocolo", "laudo", "CID" só aparecem quando estritamente necessários e sempre acompanhados de uma explicação de um clique/toque ("O que é isso?").

### 3.2 Identidade visual — herdada do padrão SIGAL, parametrizada

O layout de referência (imagens anexadas do SIGAL) define o padrão visual-base do produto da KS TEC e deve ser reaproveitado, com as cores trocadas via `ConfiguracaoInstitucional`:

- **Header fixo e simples:** logo do sistema + brasão da prefeitura à esquerda/centro, menu com no máximo 3–4 itens (`Início`, `Minhas Solicitações`, `Manual/Ajuda`), botão de login/entrar em destaque à direita, e `botao_instalar_app.html` (ícone de instalação, sempre visível quando o app ainda não estiver instalado — ver seção 3.12).
- **Cartão central com header colorido:** blocos de conteúdo (login, formulários, cards de ação) usam um cabeçalho em cor sólida (cor primária do município) com título grande e subtítulo explicativo, e corpo em fundo branco — exatamente o padrão do card "Acesso ao SIGAL" enviado como referência.
- **Hero/banner da home:** fundo em gradiente com a cor institucional, título forte, subtítulo explicando o propósito do sistema em uma frase, dois botões de ação primários ("Solicitar TFD" / "Entrar no Sistema") e, quando o app ainda não estiver instalado, um terceiro CTA secundário de destaque **"📲 Instalar Aplicativo"** — a home é o ponto de maior visibilidade para converter o cidadão em usuário instalado, então a chamada aqui deve ser mais evidente do que a versão discreta usada no painel logado (ver seção 3.12).
- **Seção "O que você deseja fazer":** cards de ação únicos (aqui, diferente do SIGAL que tem só "Alvará", o TFD terá um card principal: *"Solicitar Tratamento Fora de Domicílio"*, mais os secundários: *"Consultar minha solicitação"*, *"Falar com a Secretaria"*).
- **Seção "Jornada do Cidadão"** (herdada do padrão de 5 passos numerados do SIGAL), adaptada para o fluxo do TFD:
  1. Cadastro Único
  2. Envio do Laudo e Documentos
  3. Análise Médica
  4. Aprovação e Agendamento
  5. Acompanhamento da Viagem
- **Rodapé institucional:** nome do sistema, nome da prefeitura, ano + assinatura "Desenvolvido por KS Tec – [CNPJ]" (igual ao rodapé do SIGAL).
- **Widget de assistente de IA flutuante:** ícone circular fixo no canto inferior direito, com balão de boas-vindas contextual (*"Posso te ajudar a entender seu pedido de TFD. Clique para conversar!"*), presente em 100% das telas, autenticado ou não.

### 3.3 Paleta e tokens de design (CSS custom properties)

```css
:root {
  --cor-primaria: var(--tenant-cor-primaria, #0B5E3D);   /* injetada pelo backend por município */
  --cor-primaria-escura: color-mix(in srgb, var(--cor-primaria) 80%, black);
  --cor-secundaria: var(--tenant-cor-secundaria, #1877F2);
  --cor-sucesso: #1E8E3E;
  --cor-atencao: #E8A400;
  --cor-erro: #C62828;
  --cor-texto: #1A1A1A;
  --cor-texto-suave: #5A5A5A;
  --cor-fundo: #F5F6F7;
  --fonte-base: 'Inter', system-ui, sans-serif;
  --tamanho-texto-base: 16px;
  --raio-borda: 14px;
  --raio-borda-botao: 999px; /* botões em pílula, como no SIGAL */
}
```

`cor-primaria` e `cor-secundaria` nunca são fixas no CSS estático — são injetadas via `context_processor` do app `tenant_config`, lendo de `ConfiguracaoInstitucional`, e aplicadas via `<style>` inline no `<head>` de `base.html`. Isso garante que **cada prefeitura tenha sua própria cor institucional sem duplicar código**.

### 3.4 Componentes reutilizáveis obrigatórios

| Componente | Uso |
|---|---|
| `stepper.html` | Barra de progresso do wizard, com passos nomeados e indicador de "rascunho salvo" |
| `card_acao.html` | Card com ícone, título, descrição curta e CTA — base da home e do dashboard |
| `badge_status.html` | Traduz o status técnico da solicitação em rótulo colorido e amigável (ex.: amarelo "Em análise", verde "Aprovado", vermelho "Pendência") |
| `timeline_solicitacao.html` | Linha do tempo vertical mostrando o histórico da solicitação em linguagem simples, com data e ícone por evento |
| `upload_documento.html` | Campo de upload com preview, indicação clara de formatos aceitos, e botão "tirar foto" (mobile) além de "escolher arquivo" — usa `icone_documento.html` internamente |
| `icone_documento.html` | Renderiza o ícone SVG ilustrado do sprite (seção 3.11) correto por tipo de documento + rótulo em texto + estado visual (neutro/pendente/validado) |
| `assistente_flutuante.html` | Widget de IA presente no `base.html`, com botão de leitura de tela por voz |
| `alerta_pendencia.html` | Banner de destaque quando há pendência de documentação, com botão direto para resolver |
| `modal_confirmacao.html` | Confirmação de ações irreversíveis (cancelar solicitação, etc.) |
| `botao_instalar_app.html` | Botão "Instalar aplicativo" (captura `beforeinstallprompt`), com sinalização de estado (instalável/instalando/já instalado) — presente na home e no painel do paciente — ver seção 3.12 |
| `modal_instalar_app.html` | Modal explicativo exibido antes do prompt nativo do navegador, com ilustração, texto simples sobre o que vai acontecer e botões "Instalar agora" / "Agora não" — ver seção 3.12 |

### 3.5 Wizard de cadastro do paciente — fluxo tela a tela

O cadastro é **segmentado em etapas curtas**, cada uma com no máximo 4–5 campos, usando `django-formtools` (`SessionWizardView` ou implementação própria com salvamento em `rascunho_wizard_dados`).

**Etapa 1 — Identificação**
- Nome completo, CPF, data de nascimento, nome da mãe.
- Validação de CPF em tempo real (máscara + dígito verificador).

**Etapa 2 — Contato e Endereço**
- CEP (com autopreenchimento via API de CEP), logradouro, número, bairro, cidade, telefone principal e alternativo.

**Etapa 3 — Dados do SUS**
- Cartão Nacional de Saúde (CNS), com `icone_documento.html` (`icon-cartao-sus.svg`) ilustrando visualmente o campo, e explicação inline "Não sei meu número do Cartão SUS" → orienta a consultar na UBS ou no app Conecte SUS, com um botão de ajuda por voz explicando isso.

**Etapa 4 — Documento de identidade**
- Upload de RG/CNH ou Certidão de Nascimento (se menor), usando `upload_documento.html` com `icon-identidade.svg`, + upload de comprovante de residência, com `icon-comprovante-residencia.svg`.
- Preview do arquivo enviado, com opção de refazer o upload; o ícone muda de estado (neutro → pendente → validado) conforme a seção 3.11.

**Etapa 5 — Revisão e confirmação**
- Tela de resumo de tudo preenchido, editável por clique em cada bloco (não obriga a refazer o wizard inteiro para corrigir um campo).
- Checkbox de aceite dos Termos de Uso e Política de Privacidade (LGPD), com link para leitura.
- Botão final **"Concluir Cadastro"**.

**Comportamento de rascunho (obrigatório em todas as etapas):**
- A cada "Próximo", os dados são persistidos em `rascunho_wizard_dados` (JSONField) e `rascunho_wizard_step`.
- Se o paciente sair e voltar depois, o sistema deve exibir uma mensagem clara: *"Você tem um cadastro iniciado. Deseja continuar de onde parou?"* com opção de continuar ou recomeçar.
- Barra de progresso (`stepper.html`) sempre visível no topo, indicando etapa atual de 5.

### 3.6 Wizard de solicitação de TFD — fluxo tela a tela

Reaproveita o mesmo padrão de stepper.

**Etapa 1 — Sobre o tratamento**
- Especialidade médica necessária (select), tipo de tratamento (select), cidade de destino sugerida (se souber) ou "Não sei" (a secretaria define).

**Etapa 2 — Laudo médico**
- Upload obrigatório do Laudo Médico de TFD, com `icon-laudo-medico.svg` no topo do bloco de upload.
- Campos: nome do médico assistente, CRM, unidade de saúde de origem, data de emissão.
- Texto de ajuda fixo: *"O laudo deve ser preenchido pelo médico que está te acompanhando. Se ainda não tiver esse documento, procure sua Unidade de Saúde antes de continuar."*

**Etapa 3 — Exames e documentos de apoio**
- Upload múltiplo de exames/relatórios (drag-and-drop + botão "tirar foto" no mobile), com `icon-exame.svg` identificando o bloco.

**Etapa 4 — Acompanhante**
- Pergunta simples: *"Você vai precisar de alguém para te acompanhar na viagem?"* (Sim/Não, com explicação de quando é obrigatório por lei — menores, idosos 60+, PCD), ilustrada com `icon-acompanhante.svg`.
- Se sim: formulário curto com dados do acompanhante.

**Etapa 5 — Revisão e envio**
- Resumo completo, com selos indicando quais documentos já foram enviados e quais estão faltando (cada linha usa `icone_documento.html` no estado correspondente — nenhum campo obrigatório pode passar despercebido).
- Botão **"Enviar Solicitação"** → muda status para `AGUARDANDO_ANALISE` e dispara notificação de confirmação com o número de protocolo.

### 3.7 Painel do Paciente (Dashboard)

Tela inicial após login, com:
- **Cartão de destaque** no topo: status da solicitação mais recente, em linguagem simples, com `badge_status` e próximo passo esperado.
- **Lista de "Minhas Solicitações"**, cada item mostrando protocolo (com `icon-protocolo.svg`), especialidade, status e data — clique abre `timeline_solicitacao.html`.
- **Painel de documentos da solicitação:** grade com o `icone_documento.html` de cada documento exigido (Cartão SUS, RG, laudo, exames...), no estado neutro/pendente/validado, para o paciente entender de relance o que falta sem precisar ler uma lista de texto.
- **Bloco de alerta** (se houver): pendência de documento, com o ícone do documento específico em destaque e botão direto de reenvio.
- **Bloco de próxima viagem** (se `Viagem` agendada): data, horário, local de embarque, veículo, com `icon-viagem.svg` — em destaque, tipo "cartão de embarque".
- **Botão "Nova Solicitação"** sempre visível.
- **Meus Dados**: acesso para atualizar endereço/telefone sem precisar refazer o wizard inteiro.
- **Botão "Instalar aplicativo"** (`botao_instalar_app.html`), visível de forma discreta no topo/rodapé do painel, para o paciente adicionar o sistema à tela inicial do celular — ver seção 3.12.

### 3.8 Painel da Secretaria (Backoffice)

Interface diferente da do paciente — mais densa em informação, pois o usuário é um profissional treinado, mas ainda deve seguir os princípios de clareza:

- **Fila de trabalho em formato Kanban ou lista filtrável** por status (`AGUARDANDO_ANALISE`, `EM_ANALISE`, `DOCUMENTACAO_PENDENTE`, `APROVADO`, `AGENDADO`).
- **Filtros:** por especialidade, por urgência (calculada por tempo em fila), por atendente responsável.
- **Tela de análise de solicitação:** visualizador de PDF do laudo embutido (sem precisar baixar o arquivo), checklist de documentos com toggle "Válido/Rejeitado" por item, campo de observações internas, e botões de ação claros: `Aprovar`, `Solicitar Documentação`, `Negar` (cada um abrindo um modal pedindo justificativa quando aplicável).
- **Tela de agendamento:** formulário simples para definir unidade de referência, data, horário, veículo — dispara notificação automática ao paciente ao salvar.
- **Dashboard gerencial (perfil Gestor):** indicadores — total de solicitações por status, tempo médio de análise, solicitações por especialidade, gráfico de evolução mensal (usando Chart.js).

### 3.9 Assistente de IA + Acessibilidade por voz

O requisito original do projeto é explícito: *"Assistente de IA para instruir e instrução por voz, do conteúdo da tela."* Isso significa que a voz não deve apenas **ler literalmente** o que está escrito — ela deve **instruir**, isto é, explicar o que fazer naquele ponto específico da jornada, mesmo que essa explicação não exista como texto visível na tela. São três camadas, não duas:

- **Chat contextual (texto):** o widget de IA sabe em qual tela e em qual etapa do wizard o usuário está (contexto enviado ao backend a cada interação) e responde dúvidas específicas ("O que é CID?", "Por que meu pedido está pendente?", "Como envio meu laudo?"), sempre com respostas curtas e em linguagem simples. O prompt de sistema do assistente deve ser rígido: nunca opinar sobre aprovação/negativa de casos, apenas orientar sobre uso do sistema e dúvidas gerais sobre o processo de TFD.
- **Leitura de tela por voz (TTS literal):** botão de "ouvir esta página" em toda tela, usando `SpeechSynthesis` do navegador, lendo em voz alta e em português o conteúdo textual que já está escrito na tela (títulos, labels, instruções) — funciona offline no navegador, sem custo de API, e deve estar disponível mesmo quando o assistente de IA estiver desligado.
- **Instrução contextual por voz (IA, camada adicional sobre o TTS):** ao chegar em cada etapa crítica (ex.: campo do Cartão SUS, upload do laudo, tela de pendência), o sistema oferece — automaticamente ou por toque no botão de voz — uma explicação falada gerada/selecionada de forma contextual, adaptada ao que o usuário precisa fazer *naquele momento*, e não apenas o texto estático da tela. Exemplos: no campo do Cartão SUS, a voz explica onde encontrar o número mesmo sem esse texto aparecer escrito; em uma tela de `DOCUMENTACAO_PENDENTE`, a voz resume em uma frase o que exatamente precisa ser reenviado e por quê. Tecnicamente, essa camada é implementada com um conjunto de roteiros de voz por contexto de tela/etapa (`ia_assistente/prompts.py`), podendo ser texto pré-escrito revisado por humano (mais previsível e barato) ou gerado dinamicamente pela **API Gemini** a partir do estado real da solicitação (mais flexível, com custo de API).
- **Ativação/desativação por instância:** controlada pelo campo `habilitar_assistente_voz` em `ConfiguracaoInstitucional`. A leitura literal (TTS local do navegador) pode ficar sempre ativa por não ter custo de API; já a instrução contextual dinâmica via IA pode ser ligada apenas para municípios que contratarem esse nível de serviço, sem exigir alteração de código.

### 3.10 Responsividade

- **Mobile-first obrigatório.** A maioria dos pacientes acessará por celular. Todo componente deve ser desenhado primeiro para tela pequena (360–414px) e depois expandido para desktop.
- Botões de ação principais sempre no rodapé fixo em telas de formulário no mobile (não obrigar scroll até o topo para encontrar "Próximo").
- Uploads de documento devem oferecer captura direta pela câmera do celular.

### 3.11 Ícones SVG ilustrados de documentos

Texto puro ("Cartão SUS", "Comprovante de Residência") é mais difícil de escanear visualmente do que texto + ícone, especialmente para o público idoso e de baixa literacia digital que é o foco deste sistema. Toda referência a um tipo de documento — no wizard de cadastro, no wizard de solicitação e na página de acompanhamento — deve vir acompanhada de um **ícone SVG ilustrado**, não apenas um ícone de linha genérico de biblioteca (evitar usar só um ícone de "clipe de papel" para tudo).

**Conjunto mínimo de ícones a produzir (`static/icons/documentos/`):**

| Ícone | Documento representado | Onde aparece |
|---|---|---|
| `icon-cartao-sus.svg` | Cartão Nacional de Saúde (CNS) | Wizard cadastro (Etapa 3), acompanhamento |
| `icon-identidade.svg` | RG / CNH / Certidão de Nascimento | Wizard cadastro (Etapa 4), acompanhamento |
| `icon-cpf.svg` | CPF | Wizard cadastro, acompanhamento |
| `icon-comprovante-residencia.svg` | Comprovante de residência | Wizard cadastro (Etapa 4), acompanhamento |
| `icon-laudo-medico.svg` | Laudo Médico de TFD | Wizard solicitação (Etapa 2), acompanhamento |
| `icon-exame.svg` | Exames/relatórios/biópsias | Wizard solicitação (Etapa 3), acompanhamento |
| `icon-acompanhante.svg` | Documentos do acompanhante | Wizard solicitação (Etapa 4), acompanhamento |
| `icon-protocolo.svg` | Protocolo/solicitação genérica | Painel do paciente, timeline |
| `icon-viagem.svg` | Cartão de viagem/agendamento | Painel do paciente (próxima viagem) |

**Diretrizes de estilo do conjunto de ícones:**
- Estilo **ilustrado consistente** (não fotográfico), com traço único e formas simples — pense em um estilo "outline duotone": contorno em `currentColor` e um preenchimento leve em `var(--cor-primaria)` a 12–15% de opacidade, para o ícone herdar a identidade visual de cada município automaticamente.
- Tamanho de desenho padronizado em viewBox `0 0 48 48`, para que todos os ícones do conjunto tenham a mesma escala visual lado a lado.
- Nunca usar cor fixa/hardcoded dentro do SVG — sempre `currentColor` ou variável CSS, para herdar a paleta do tenant.
- Implementar como **sprite único** (`static/icons/documentos/sprite.svg` com `<symbol>` por ícone) referenciado via `<use href="#icon-cartao-sus">`, evitando 9 requisições HTTP separadas — importante para conexões ruins de municípios pequenos.
- Componente reutilizável `icone_documento.html` (adicionar à tabela da seção 3.4) que recebe o tipo de documento e renderiza automaticamente o ícone correto + rótulo em texto, garantindo consistência: nunca um desenvolvedor escreve `<svg>` solto em uma tela.
- Cada ícone deve ter três estados visuais coerentes com `badge_status.html`: **neutro** (ainda não enviado, tom cinza), **enviado/pendente de validação** (tom âmbar/atenção) e **validado** (tom de sucesso, com um selo de check sobreposto ao ícone) — assim o paciente entende o status de cada documento sem precisar ler nada.

### 3.12 PWA — Aplicativo instalável (Progressive Web App)

O sistema deve poder ser "baixado" pelo paciente como um aplicativo, direto do navegador, sem passar por loja de aplicativos — essencial dado que grande parte do público acessa por celular e terá mais familiaridade com um "ícone no aparelho" do que com "abrir o navegador e digitar um endereço".

**Requisitos técnicos:**
- **`manifest.json` dinâmico por município:** gerado por uma view Django (não um arquivo estático fixo), lendo de `ConfiguracaoInstitucional` o `nome_programa`, `cor_primaria` (usada como `theme_color` e `background_color`) e um ícone derivado do `logo`/`brasao` do município nos tamanhos exigidos (192×192, 512×512, e versão *maskable* para Android). Isso garante que, ao instalar o app da Prefeitura de Valença, o ícone e nome exibidos no celular do paciente sejam os da Prefeitura de Valença — e o mesmo código sirva, com identidade diferente, para qualquer outro município.
- **Service Worker (`sw.js`):** cache de assets estáticos (CSS, JS, sprite de ícones, fontes) para carregamento quase instantâneo em conexões ruins; cache de "shell" da aplicação (header, footer, navegação) para permitir abrir o app mesmo momentaneamente offline, com uma tela clara de "Sem conexão — tente novamente" para as partes que exigem dados do servidor (não fingir que o app funciona 100% offline, já que a maior parte do valor do sistema depende de dados ao vivo da secretaria).
- **Prompt de instalação nativo:** captura do evento `beforeinstallprompt` (Android/desktop) para exibir um botão próprio "Instalar aplicativo", em vez de depender apenas do prompt automático do navegador — com uma orientação separada, em texto simples e com ilustração, para o fluxo de instalação no iOS (Safari), que não dispara esse evento e exige o caminho manual "Compartilhar → Adicionar à Tela de Início".
- **Ícone do app:** deve seguir o mesmo `logo`/`brasao` configurado pelo Admin DEV para aquele município (ver seção 3.13 sobre nome e formato de logo do sistema), nunca um ícone fixo genérico do sistema.

**Onde o botão de instalação aparece (dois pontos, com pesos diferentes):**

| Local | Comportamento |
|---|---|
| **Tela inicial (home, não logado)** | CTA de destaque no hero (*"📲 Instalar Aplicativo"*), mais visível — é o ponto de maior alcance, incluindo visitantes que nem chegaram a se cadastrar ainda. Reforça a ideia de que o cidadão pode "levar o TFD no bolso" antes mesmo de criar conta. |
| **Painel do paciente (logado)** | Botão discreto no cabeçalho do dashboard (`botao_instalar_app.html`), para quem já usa o sistema autenticado e ainda não instalou. |

Em ambos os pontos, o botão só aparece quando o navegador sinaliza que a instalação **ainda não foi feita** (ver "sinalização de status" abaixo) — nunca insiste com um usuário que já instalou.

**Modal explicativo (obrigatório antes de disparar o prompt nativo do navegador):**
Clicar em "Instalar Aplicativo" não deve chamar `prompt()` do navegador diretamente sem contexto — para um público com baixa familiaridade digital, o prompt nativo do sistema operacional, sozinho, gera insegurança ("isso é seguro?", "vai consumir minha internet?"). O clique abre primeiro `modal_instalar_app.html`, explicando em linguagem simples:
- **O que vai acontecer:** *"Vamos adicionar um atalho do [nome do sistema] na tela do seu celular, como um aplicativo. Você não precisa baixar nada de loja de aplicativos."*
- **Por que fazer isso:** acesso mais rápido, sem precisar lembrar o endereço do site; funciona parecido com abrir qualquer outro aplicativo.
- **Que é gratuito e seguro:** *"Não ocupa quase espaço no celular e não cobra nada."*
- Ilustração simples (ícone do app aparecendo na tela de um celular) usando os SVGs da seção 3.11/3.13.
- Dois botões: **"Instalar agora"** (dispara o `beforeinstallprompt` real do navegador ou, no iOS, avança para a tela de instrução manual "Compartilhar → Adicionar à Tela de Início") e **"Agora não"** (fecha o modal sem repetir o convite na mesma sessão).

**Sinalização de status (feedback visual claro em cada estado):**
- **Não instalado + instalável:** botão em destaque com um indicador visual (ex.: ponto/badge pulsante sutil, como o balão do assistente de IA) chamando atenção sem ser intrusivo, presente na home e no painel.
- **Instalação em andamento:** enquanto o navegador processa o `beforeinstallprompt`, o botão mostra estado de carregamento (evitar duplo clique/confusão).
- **Já instalado:** o sistema detecta via `matchMedia('(display-mode: standalone)')` (ou `navigator.standalone` no iOS) que está rodando como app instalado e, nesse caso, **o botão de instalar desaparece por completo** de todas as telas (home e painel) — não faz sentido oferecer instalar de dentro do próprio app já instalado.
- **Instalado, mas acessando pelo navegador:** exibir um selo discreto de confirmação (*"✓ Você já tem o app instalado — abra pelo ícone na tela inicial para uma experiência mais rápida"*) em vez do botão de instalar, evitando reinstalação duplicada.

### 3.13 Identidade do produto — nome do sistema e formato de logo

Assim como o **SIGAL** é o nome-produto do sistema de alvarás da KS TEC (exibido junto ao brasão de cada prefeitura no header, no padrão `SIGAL | Prefeitura de Valença`), o sistema de TFD precisa de um nome-produto próprio, fixo, que se repete em todas as instâncias municipais — enquanto o `nome_municipio` e o brasão mudam por tenant, o nome do sistema em si **não muda**.

**Opções de nome avaliadas para o produto** (decisão final cabe à KS TEC/cliente; ver mensagem de resposta desta conversa para a lista completa com justificativas) — parâmetro a ser definido em `ConfiguracaoInstitucional.nome_produto_fixo` ou constante de projeto, dependendo da decisão de manter um nome único para todos os municípios ou permitir apelido local.

**Formato de logo recomendado (arquivos a produzir):**
- `logo-simbolo.svg` — marca isolada (sem texto), vetorial, usada no ícone do app/PWA quando não houver brasão municipal configurado, no favicon e em qualquer aplicação pequena (< 48px).
- `logo-completo.svg` — lockup horizontal marca + nome do sistema por extenso, usado no header ao lado do brasão da prefeitura (mesmo padrão do header do SIGAL).
- `logo-completo-mono.svg` — versão monocromática (uma cor só, herdando `currentColor`) para uso em documentos PDF gerados (laudos, comprovantes) e em contextos de baixo contraste.
- Ícones de app derivados do símbolo: 192×192, 512×512 e uma versão *maskable* com **zona de segurança de 80% do canvas** (ícones Android cortam bordas em formas variadas — círculo, squircle, etc. — então elementos importantes não podem ficar nos 10% externos de cada lado).
- `favicon.ico` (multi-resolução) + `apple-touch-icon.png` (180×180) para instalação em iOS.

**Diretrizes de design da marca:**
- Precisa funcionar em **duas cores no máximo**, pois será tingida pela `cor_primaria` de cada município via SVG com `currentColor` — evitar gradientes complexos ou detalhes finos que se percam em monocromia.
- Legibilidade em tamanho pequeno é mais importante que detalhe — o símbolo será visto principalmente como ícone de app de 48–192px, não como peça gráfica grande.
- Coerência conceitual com o produto: o campo semântico de TFD é **deslocamento + cuidado em saúde** (uma pessoa saindo do seu município para ser atendida em outro) — símbolos que combinam bem: uma rota/caminho, uma seta de destino, uma cruz de saúde estilizada, um mapa-pino, ou a combinação de uma casa (origem) com um destino — evitar símbolos genéricos de "hospital" isolados, que não comunicam o aspecto de deslocamento que diferencia o TFD de qualquer outro sistema de saúde.

---

## 4. FLUXOS FUNCIONAIS DETALHADOS (resumo de regras de negócio)

### 4.1 Regra de elegibilidade
- O sistema **não bloqueia** o envio de uma solicitação com distância menor que `distancia_minima_km`, mas exibe um aviso educativo antes da etapa final: *"Tratamentos com menos de 50 km de distância normalmente não se enquadram no TFD. A secretaria fará a avaliação, mas isso pode levar à negativa do pedido."* — decisão final é sempre humana (auditor), o sistema apenas orienta.

### 4.2 Regra de acompanhante obrigatório
- Se `Paciente.eh_idoso` (idade ≥ 60), `Paciente.eh_pcd` = True, ou idade calculada < 18 anos → o campo `necessita_acompanhante` é pré-marcado como obrigatório e o sistema explica que é direito garantido por lei, não uma opção.

### 4.3 Regra de reenvio de documentação
- Quando a secretaria marca um `DocumentoAnexo` como `REJEITADO` com `motivo_rejeicao`, a solicitação inteira muda para `DOCUMENTACAO_PENDENTE`, e uma notificação clara é enviada ao paciente listando exatamente **quais** documentos precisam ser reenviados e **por quê**. O paciente reenvia apenas o(s) documento(s) apontado(s), sem refazer o processo inteiro.

### 4.4 Regra de notificação
- Toda mudança de `status` em `SolicitacaoTFD` **deve**, via `signals.py`, criar uma `Notificacao` in-app e (se configurado) disparar tarefa Celery de envio por e-mail/SMS/WhatsApp através do `NotificationService` (canal-agnóstico, para permitir trocar o provedor de SMS/WhatsApp sem reescrever regra de negócio).

### 4.5 Regra de auditoria
- Toda visualização de `LaudoMedico` ou `DocumentoAnexo` do tipo `EXAME` por um usuário do tipo `ATENDENTE` gera um registro em `LogAcesso` (dado sensível de saúde).

---

## 5. PERFIS DE USUÁRIO E PERMISSÕES (RBAC)

| Ação | Paciente | Atendente | Auditor | Gestor | Admin DEV |
|---|:---:|:---:|:---:|:---:|:---:|
| Criar solicitação | ✅ (própria) | ➖ | ➖ | ➖ | ➖ |
| Ver todas as solicitações do município | ❌ | ✅ | ✅ | ✅ | ✅ |
| Aprovar/Negar solicitação | ❌ | ❌ | ✅ | ✅ | ❌ |
| Agendar viagem | ❌ | ✅ | ❌ | ✅ | ❌ |
| Ver dashboard gerencial | ❌ | ❌ | ❌ | ✅ | ✅ |
| Editar identidade visual (cores/logo) | ❌ | ❌ | ❌ | ❌ | ✅ |
| Ver logs de integração e-SUS | ❌ | ❌ | ❌ | ➖ (resumo) | ✅ |
| Exportar/anonimizar dados (LGPD) | ❌ | ❌ | ❌ | ❌ | ✅ |

Implementar via `core/mixins.py` (`RoleRequiredMixin`) e/ou `django-guardian` caso seja necessário controle por objeto (ex.: um atendente restrito a uma unidade de saúde específica).

---

## 6. FASES DE DESENVOLVIMENTO (ROADMAP PARA O AGENTE DE IA)

> Cada fase deve terminar com: código funcionando, testes automatizados mínimos passando, e a tela correspondente navegável e visualmente consistente com a seção 3. Não avançar de fase sem cumprir os critérios de aceite.

### **FASE 0 — Fundação do Projeto**
**Objetivo:** preparar esqueleto do projeto, ambiente e infraestrutura de configuração multi-instância.

**Entregáveis:**
- Projeto Django criado com a estrutura de apps da seção 2.2.
- `settings/base.py`, `dev.py`, `prod.py` configurados, lendo tudo sensível de `.env` (`django-environ`).
- App `tenant_config` com model `ConfiguracaoInstitucional` (singleton) e `context_processor` já injetando cor/logo em `base.html`.
- `base.html` com header, footer e widget de assistente flutuante (mesmo que ainda sem funcionalidade), replicando o padrão visual do SIGAL descrito na seção 3.2.
- `design-tokens.css` implementado com as variáveis da seção 3.3.
- `static/icons/documentos/sprite.svg` com o conjunto mínimo de ícones da seção 3.11 (mesmo que com desenhos provisórios/placeholder nesta fase — o importante é o mecanismo de `<use>` e o componente `icone_documento.html` já funcionando) e componente `icone_documento.html`.
- Esqueleto de PWA: view Django gerando `manifest.json` dinâmico a partir de `ConfiguracaoInstitucional` (seção 3.12), `sw.js` básico (cache de estáticos), componente `botao_instalar_app.html` (com os três estados de sinalização) capturando `beforeinstallprompt`, componente `modal_instalar_app.html`, e o CTA de instalação já posicionado no header/hero da home (seção 3.2).
- Docker Compose local funcional (app + PostgreSQL + Redis).

**Critérios de aceite:**
- [ ] `docker-compose up` sobe a aplicação sem erros.
- [ ] Alterar `cor_primaria` no admin do Django reflete instantaneamente no visual do site.
- [ ] Layout base é responsivo em 360px, 768px e 1280px.
- [ ] `icone_documento.html` renderiza corretamente qualquer um dos ícones do conjunto mínimo, respeitando `currentColor`.
- [ ] `manifest.json` gerado reflete `nome_programa` e `cor_primaria` corretos quando `ConfiguracaoInstitucional` é alterada, sem precisar de deploy.
- [ ] O site passa no critério mínimo de instalabilidade de PWA (Lighthouse "Installable" ✅) em ambiente de homologação com HTTPS.
- [ ] Clicar em "Instalar Aplicativo" (home ou painel) sempre abre `modal_instalar_app.html` primeiro — o prompt nativo do navegador nunca dispara direto sem essa explicação intermediária.
- [ ] Abrindo o sistema já instalado (modo standalone), nenhum botão de instalação aparece em nenhuma tela.

---

### **FASE 1 — Autenticação e Perfis**
**Objetivo:** sistema de login/cadastro de acesso e controle de papéis.

**Entregáveis:**
- Model `Usuario` customizado (`AbstractUser` + `tipo_perfil`).
- Telas: login, "esqueci minha senha", tela de aceite de termos/LGPD no primeiro acesso.
- `RoleRequiredMixin` implementado e testado.
- Rate limiting de tentativas de login.

**Critérios de aceite:**
- [ ] Um usuário `PACIENTE` não acessa nenhuma URL do backoffice (`/secretaria/...`), mesmo digitando a URL diretamente (retorna 403).
- [ ] Tela de login segue exatamente o padrão visual do card de referência ("Acesso ao Sistema") descrito na seção 3.2.
- [ ] Aceite de LGPD é registrado com data/hora e não pode ser pulado.

---

### **FASE 2 — Cadastro do Paciente (Wizard)**
**Objetivo:** implementar o wizard de 5 etapas descrito em 3.5, com salvamento de rascunho.

**Entregáveis:**
- Model `Paciente` e `Acompanhante`.
- `SessionWizardView` (ou implementação própria) com as 5 etapas.
- Mecanismo de salvamento automático de rascunho a cada etapa.
- Tela de retomada de cadastro incompleto.
- Validadores de CPF e CNS reutilizáveis em `core/validators.py`.
- Integração com API pública de CEP para autopreenchimento de endereço.

**Critérios de aceite:**
- [ ] Fechar o navegador na etapa 3 e retornar depois reabre exatamente na etapa 3 com os dados preservados.
- [ ] CPF inválido é rejeitado com mensagem clara antes do envio ao servidor (validação client-side + server-side).
- [ ] Tela de revisão final permite editar qualquer bloco sem perder os demais dados.
- [ ] Etapas 3 e 4 exibem o ícone SVG ilustrado correspondente (Cartão SUS, identidade, comprovante de residência) via `icone_documento.html`, não apenas texto.

---

### **FASE 3 — Núcleo de Solicitações de TFD**
**Objetivo:** implementar a entidade central do sistema e seu wizard de criação.

**Entregáveis:**
- Models `SolicitacaoTFD`, `LaudoMedico`, `DocumentoAnexo`, `HistoricoSolicitacao`, `TipoTratamento`, `Especialidade`.
- Máquina de estados implementada em `solicitacoes/services.py` (nunca alterar `status` diretamente via `.save()` solto — sempre por método de transição validada, ex.: `solicitacao.aprovar(usuario)`).
- Wizard de solicitação (5 etapas, seção 3.6).
- Geração automática de número de protocolo único.
- `signals.py` disparando criação de `HistoricoSolicitacao` a cada transição.

**Critérios de aceite:**
- [ ] Não é possível, via código, mover uma solicitação de `RASCUNHO` direto para `APROVADO` pulando etapas — a máquina de estados impede transições inválidas.
- [ ] Cada mudança de status gera automaticamente uma entrada de timeline em linguagem simples.
- [ ] Upload de laudo aceita apenas PDF/imagem, com limite de tamanho configurável.

---

### **FASE 4 — Painel do Paciente**
**Objetivo:** dashboard descrito na seção 3.7.

**Entregáveis:**
- View de listagem de solicitações do paciente logado.
- `timeline_solicitacao.html` funcional, consumindo `HistoricoSolicitacao`.
- `badge_status.html` com tradução de todos os estados possíveis.
- Painel de documentos da solicitação com `icone_documento.html` por tipo, no estado correto (neutro/pendente/validado).
- Bloco de pendências com CTA de reenvio de documento específico.
- Edição de dados cadastrais fora do wizard completo.
- `botao_instalar_app.html` integrado ao cabeçalho do dashboard (variante discreta, complementar ao CTA já presente na home desde a Fase 0).

**Critérios de aceite:**
- [ ] Paciente nunca vê o nome técnico de um status (`EM_ANALISE`), sempre a versão traduzida.
- [ ] Ao reenviar um documento pendente, apenas aquele documento é substituído — o resto da solicitação permanece intacto.
- [ ] O estado visual do ícone de cada documento (neutro/pendente/validado) reflete corretamente `DocumentoAnexo.status_validacao` em tempo real.
- [ ] O botão de instalação do painel só aparece quando o app ainda não está instalado, e some automaticamente após a instalação, sem precisar recarregar a página manualmente.

---

### **FASE 5 — Painel da Secretaria (Backoffice)**
**Objetivo:** interface de triagem, análise, aprovação/negativa, descrita em 3.8.

**Entregáveis:**
- Fila de trabalho com filtros por status/especialidade/atendente.
- Tela de análise com visualizador de PDF embutido e checklist de documentos.
- Ações de `Aprovar`, `Solicitar Documentação`, `Negar` com modais de justificativa.
- Restrição de ações por `tipo_perfil` (só `AUDITOR`/`GESTOR` aprova/nega).

**Critérios de aceite:**
- [ ] Um `ATENDENTE` consegue fazer triagem e mover para `EM_ANALISE`, mas o botão `Aprovar`/`Negar` não aparece para esse perfil.
- [ ] Negar uma solicitação sem preencher `motivo_negativa` é bloqueado no formulário.
- [ ] Toda ação de aprovação/negativa/pendência dispara notificação ao paciente (Fase 6 valida o conteúdo).

---

### **FASE 6 — Agendamento e Notificações**
**Objetivo:** módulos `agenda` e `notificacoes`, incluindo Celery.

**Entregáveis:**
- Models `UnidadeReferencia`, `Viagem`.
- Tela de agendamento (data, horário, veículo, local de embarque).
- `NotificationService` canal-agnóstico + `tasks.py` Celery para envio assíncrono.
- Templates de notificação para cada evento (aprovação, pendência, negativa, agendamento, lembrete de viagem D-1).
- Cartão de "próxima viagem" no dashboard do paciente.

**Critérios de aceite:**
- [ ] Agendar uma viagem gera notificação in-app imediatamente e tarefa assíncrona de e-mail/SMS não bloqueia a resposta da tela ao atendente.
- [ ] Lembrete automático de viagem é dependente de `Celery Beat` agendado (job diário).
- [ ] Todos os textos de notificação passam pelo crivo de "linguagem simples" (revisão obrigatória de copy antes de aceitar a fase).

---

### **FASE 7 — Assistente de IA e Acessibilidade por Voz**
**Objetivo:** implementar seção 3.9.

**Entregáveis:**
- Widget de chat flutuante (`assistente_flutuante.html`) presente em `base.html`.
- Endpoint backend (`ia_assistente/views.py`) que recebe pergunta + contexto de tela e retorna resposta da **API Gemini**, com prompt de sistema restrito ao domínio do TFD e ao uso do sistema (nunca opina sobre mérito de casos individuais).
- Botão "Ouvir esta página" em todas as telas, usando Web Speech API no client (leitura literal do conteúdo visível).
- Mapa de roteiros de instrução contextual por etapa (`ia_assistente/prompts.py`), cobrindo no mínimo: cada etapa do wizard de cadastro, cada etapa do wizard de solicitação, e a tela de `DOCUMENTACAO_PENDENTE` — com explicação falada específica daquele ponto da jornada, não apenas leitura do texto da tela.
- Toggle de ativação via `ConfiguracaoInstitucional.habilitar_assistente_voz`, com granularidade entre "TTS literal sempre ativo" e "instrução contextual dinâmica" (dependente de contrato/orçamento do município).

**Critérios de aceite:**
- [ ] O assistente responde corretamente a perguntas de navegação básica ("como envio meu laudo", "onde vejo minha solicitação").
- [ ] O assistente **recusa educadamente** perguntas fora de escopo (ex.: opinar se um caso será aprovado) e direciona para a secretaria.
- [ ] Leitura literal por voz funciona em português em pelo menos duas telas críticas (home e wizard).
- [ ] Em pelo menos três pontos críticos do fluxo (campo do Cartão SUS, upload do laudo, tela de pendência), a instrução por voz vai além do texto escrito na tela e orienta ativamente o que fazer — testável comparando o áudio reproduzido com o texto literal visível, que devem ser diferentes.

---

### **FASE 8 — Customização White-Label (Admin DEV)**
**Objetivo:** painel especial para a KS TEC personalizar cada instância sem tocar em código.

**Entregáveis:**
- Área administrativa restrita a `ADMIN_DEV` para editar todos os campos de `ConfiguracaoInstitucional` (cores, logo, brasão, banner, textos, telefone, distância mínima em km).
- Preview em tempo real das mudanças antes de publicar.

**Critérios de aceite:**
- [ ] Trocar a cor primária e o logo não exige deploy nem alteração de código — só uso do painel.
- [ ] Alteração fica auditada (quem mudou o quê e quando) em `auditoria`.

---

### **FASE 9 — Segurança, LGPD e Auditoria**
**Objetivo:** consolidar tudo descrito na seção 2.4.

**Entregáveis:**
- Criptografia de campos sensíveis (CPF, CNS, RG).
- `LogAcesso` cobrindo leitura de laudo/exames por perfis internos.
- Rotina de exportação/anonimização de dados de um paciente (LGPD).
- Expiração de sessão por inatividade configurável.
- Testes de penetração básicos (checklist OWASP Top 10 aplicado manualmente ou via ferramenta).

**Critérios de aceite:**
- [ ] Dump direto do banco de dados não expõe CPF/CNS em texto plano.
- [ ] Existe uma rotina documentada e testada de exclusão/anonimização de um paciente a pedido.
- [ ] Sessão expira automaticamente após período configurável de inatividade.

---

### **FASE 10 — Integração e-SUS APS**
**Objetivo:** implementar o módulo `integracao_esus` conforme a arquitetura já definida (documento de referência anexo).

**Entregáveis:**
- `services/esus_api_client.py` isolado.
- `tasks.py` com Celery + retry exponencial em caso de falha.
- Model `LogIntegracao` com status de tentativas.
- Serializer de payload seguindo o manual LEDI APS.
- Painel de saúde da integração visível ao Admin DEV.

**Critérios de aceite:**
- [ ] Uma queda simulada de rede não perde a informação — a tarefa é reagendada automaticamente com backoff crescente.
- [ ] `LogIntegracao` mostra claramente o histórico de tentativas de cada envio.

---

### **FASE 11 — DevOps: Docker, CI/CD e Observabilidade**
**Objetivo:** produção da infraestrutura de escala descrita no documento de arquitetura anexo.

**Entregáveis:**
- `docker-compose.yml` de produção com app, PostgreSQL, Redis, Celery worker, Celery beat, Nginx.
- Pipeline GitHub Actions: lint → testes → build da imagem Docker → push para registry.
- Playbook Ansible para distribuição da nova imagem a múltiplos servidores municipais simultaneamente.
- Integração com Sentry (erros) e Grafana/Prometheus (saúde do servidor), reportando a um painel central da KS TEC.
- Estratégia de versionamento do `sw.js` (Service Worker) integrada ao pipeline de build, garantindo que usuários com o app instalado (PWA) recebam a nova versão do cache automaticamente após um deploy, sem precisar desinstalar/reinstalar.

**Critérios de aceite:**
- [ ] Um `git push` na branch principal resulta em nova imagem publicada automaticamente após testes passarem.
- [ ] Um playbook único é capaz de atualizar N servidores de municípios diferentes em uma única execução.
- [ ] Um erro simulado em produção aparece no painel Sentry central em menos de 1 minuto.
- [ ] Após um deploy, um usuário com o PWA já instalado recebe a versão nova do app na próxima abertura (cache antigo invalidado automaticamente).

---

### **FASE 12 — Testes, QA e Acessibilidade**
**Objetivo:** garantir qualidade antes da homologação com a primeira prefeitura piloto.

**Entregáveis:**
- Testes unitários para toda a máquina de estados de `SolicitacaoTFD` (todas as transições válidas e inválidas).
- Testes de integração dos wizards (cadastro e solicitação).
- Auditoria de acessibilidade (contraste, `aria-label`, navegação por teclado, leitura por voz) em todas as telas do paciente.
- Testes de carga básicos no módulo de upload de documentos.

**Critérios de aceite:**
- [ ] Cobertura de testes ≥ 80% no módulo `solicitacoes` (núcleo do negócio).
- [ ] Todas as telas do paciente passam em verificação automática de contraste WCAG AA.
- [ ] Navegação 100% por teclado é possível em login, wizard de cadastro e wizard de solicitação.

---

### **FASE 13 — Homologação e Piloto**
**Objetivo:** validar com uma secretaria real antes de replicar para outros municípios.

**Entregáveis:**
- Ambiente de homologação com dados fictícios completos (massa de teste realista).
- Roteiro de teste guiado para servidores da secretaria (não técnico).
- Ajustes finais de copy e fluxo com base no feedback de uso real por pessoas com baixa familiaridade digital (teste de usabilidade com usuários reais, se possível).
- Manual do Cidadão e Manual da Secretaria (documentação final de uso, no mesmo espírito do "Manual do SIGAL" já existente).

**Critérios de aceite:**
- [ ] Pelo menos 3 usuários reais (perfil paciente) completam o fluxo de solicitação sem ajuda externa, apenas com o assistente de IA/voz do próprio sistema.
- [ ] Secretaria consegue operar a fila de trabalho completa (triagem → aprovação → agendamento) sem suporte técnico presencial.

---

## 7. CONVENÇÕES DE CÓDIGO

- **Nomenclatura em português** para modelos e campos de domínio (alinhado ao vocabulário do SUS e da secretaria), mas **código técnico interno** (nomes de métodos utilitários, mixins, etc.) pode seguir inglês quando for convenção Django padrão.
- **Nunca** lógica de negócio em `views.py` — sempre extrair para `services.py` (facilita testes e reuso entre view web e futura API).
- **Nunca** hardcode de textos institucionais (nome do município, telefone, distância mínima) — tudo via `ConfiguracaoInstitucional`.
- **Todo formulário voltado ao paciente** passa por revisão de "linguagem simples" antes de ser aceito como concluído.
- **Migrations** sempre revisadas manualmente antes de aplicar em produção (nunca `makemigrations` + deploy automático sem revisão humana, dado o histórico de problemas de migração já enfrentado em outros projetos Django do portfólio).
- **Commits semânticos** (`feat:`, `fix:`, `refactor:`, `docs:`) para manter histórico limpo, essencial num projeto que será mantido em múltiplas instâncias por anos.

---

## 8. CHECKLIST FINAL DE ENTREGA DO PROJETO

- [ ] Todas as 13 fases concluídas com critérios de aceite validados.
- [ ] Sistema testado em pelo menos 2 resoluções de tela mobile reais.
- [ ] Identidade visual 100% parametrizável sem alteração de código.
- [ ] LGPD: consentimento, criptografia, auditoria e rotina de exclusão implementados.
- [ ] Integração e-SUS resiliente a falhas de rede, testada com simulação de queda.
- [ ] Pipeline de CI/CD capaz de atualizar múltiplos municípios com um único comando.
- [ ] Assistente de IA e leitura por voz funcionando e limitados ao escopo correto.
- [ ] Conjunto completo de ícones SVG ilustrados de documentos produzido, aplicado em cadastro, solicitação e acompanhamento.
- [ ] Sistema instalável como PWA em Android e iOS, com manifest e ícone corretos por município.
- [ ] Manual do Cidadão e Manual da Secretaria escritos e validados por usuários reais.
- [ ] Ambiente de produção monitorado (Sentry + Grafana) com alertas configurados para o time da KS TEC.

---

*Documento vivo — deve ser atualizado a cada fase concluída, registrando decisões técnicas tomadas e eventuais desvios em relação a este manual, para manter a rastreabilidade do projeto ao longo do tempo e entre diferentes municípios atendidos.*
