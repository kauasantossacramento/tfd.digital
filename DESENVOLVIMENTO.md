# Registro de Desenvolvimento — TFD.Digital

Diário exigido pelo manual ("documento vivo"): decisões técnicas e desvios por fase.

## Fase 0 — Fundação do Projeto (concluída em 22/07/2026)

**Entregue:**
- Estrutura completa de apps da seção 2.2 (config, core, tenant_config, accounts, pacientes, solicitacoes, agenda, notificacoes, integracao_esus, ia_assistente, auditoria, dashboard).
- Settings `base/dev/prod` com `django-environ`; tudo sensível via `.env` (ver `.env.example`).
- `ConfiguracaoInstitucional` (singleton, com cache) + context processor injetando cores/logo/textos em todos os templates; cores aplicadas via `<style>` inline no `<head>` (`--tenant-cor-primaria`).
- `base.html` no padrão SIGAL: header fixo, hero em gradiente, cards de ação, jornada de 5 passos, rodapé institucional com logo da KS TEC.
- `design-tokens.css` (seção 3.3) + `base.css` mobile-first.
- Sprite SVG com os 9 ícones de documentos (+ selo de validado), outline duotone com `currentColor`/`var(--cor-primaria)`, inlinado via templatetag `{% sprite_icones %}`; componente `icone_documento.html` com estados neutro/pendente/validado.
- PWA: `manifest.json` dinâmico (view Django lendo da configuração), `sw.js` servido na raiz (template, cache-first para estáticos, network-first com fallback `/offline/` para navegação), `botao_instalar_app.html` (destaque na home + discreto no header), `modal_instalar_app.html` sempre antes do prompt nativo, detecção de standalone/iOS em `static/js/pwa.js`.
- Docker: `Dockerfile` + `docker-compose.yml` (app, PostgreSQL 16, Redis 7, Celery worker).
- 8 testes automatizados passando (singleton, cor refletindo no HTML, manifest dinâmico, sprite/rodapé, sw.js, validadores CPF/CNS).

**Decisões técnicas / desvios registrados:**
1. **`Usuario` (accounts) criado já na Fase 0** — entregável formal da Fase 1, mas `AUTH_USER_MODEL` precisa existir antes da primeira migração do Django; trocar depois exigiria recriar o banco. Telas de login/cadastro continuam na Fase 1.
2. **Django fixado em 5.2 LTS** (`~=5.2.0`), conforme "LTS mais recente" do manual — o pip instalaria 6.0 por padrão.
3. **Dev local sem Docker:** máquina de desenvolvimento sem Docker instalado; `dev.py` usa SQLite como fallback quando `DATABASE_URL` não está definida e `CELERY_TASK_ALWAYS_EAGER=True`. Produção/compose usam PostgreSQL + Redis normalmente.
4. **Logo da KS TEC no rodapé:** arquivo em `static/img/ks-tec-logo.png` (azul sólido). Em fundo escuro (rodapé padrão) o CSS aplica `filter: brightness(0) invert(1)` (fica branca); classe `.rodape--claro` mantém a cor original em fundos claros.
5. **Sprite inlinado no HTML** (templatetag lê `static/icons/documentos/sprite.svg` com cache) em vez de `<use>` para arquivo externo — evita problemas de compatibilidade e requisição extra em conexões ruins.
6. **Ícones fallback do PWA** (`static/img/icons/icon-192/512.png`) gerados da logo KS TEC com zona de segurança de 80% — usados apenas quando o município ainda não configurou logo própria.

**Pendências conhecidas para próximas fases:**
- Critério "Lighthouse Installable" só é verificável em ambiente com HTTPS (homologação — Fase 11).
- Widget do assistente é placeholder visual; chat/voz na Fase 7.
- Links "Entrar", "Minhas Solicitações" apontam para rotas que nascem na Fase 1/4.

## Fase 1 — Autenticação e Perfis (concluída em 22/07/2026)

**Entregue:**
- Login por CPF (aceita com/sem máscara; normalizado para 11 dígitos), tela no padrão do cartão "Acesso ao Sistema".
- Cadastro de conta simplificado (nome, CPF validado, telefone, e-mail opcional, senha) criando perfil `PACIENTE` — o cadastro completo do paciente é o wizard da Fase 2.
- Recuperação de senha (fluxo completo do Django com templates próprios em linguagem simples; e-mail via console em dev).
- Aceite LGPD obrigatório: `AceiteLGPDMiddleware` bloqueia qualquer navegação de usuário autenticado sem `aceite_termos_lgpd_em`; aceite registra data/hora; POST sem checkbox não aceita.
- Rate limiting de login em `core/ratelimit.py`: 5 falhas por IP+CPF → bloqueio progressivo (2 min dobrando até 1h), zerado em login válido.
- `RoleRequiredMixin` em uso: `/secretaria/` (stub da fila) retorna 403 para `PACIENTE`, 200 para perfis internos, redirect ao login para anônimo.
- 11 novos testes (total 19) cobrindo os critérios de aceite da fase.

**Decisões:**
1. Rate limiting via cache próprio (sem `django-axes`) — menos uma dependência; janela 15 min, limite 5, backoff exponencial.
2. Superusuário é isento do middleware LGPD (senão o primeiro acesso ao `/admin/` de uma instância recém-instalada ficaria travado).
3. Username interno = CPF (11 dígitos) para pacientes; perfis internos podem usar username tradicional.

## Fase 2 — Cadastro do Paciente / Wizard (concluída em 22/07/2026)

**Entregue:**
- Model `Paciente` com todos os campos da seção 2.3, propriedades calculadas (`idade`, `eh_idoso`, `eh_menor`, `acompanhante_obrigatorio` — regra 4.2) e campos de rascunho (`rascunho_wizard_step`, `rascunho_wizard_dados` JSON).
- Wizard próprio de 5 etapas (`pacientes/wizard.py` orquestra; views finas): Identificação → Contato/Endereço → Cartão SUS → Documentos → Revisão.
- Rascunho automático a cada "Próximo"; tela de retomada ("continuar de onde parou / recomeçar"); guard que impede pular etapas não alcançadas.
- Revisão final com blocos editáveis (link "Corrigir" volta à etapa com `?de=revisao` e retorna direto à revisão após salvar) — sem refazer o wizard.
- Validação de CPF client-side (máscara + dígito verificador em `static/js/formularios.js`) e server-side; CNS validado pelo algoritmo oficial.
- CEP com autopreenchimento via ViaCEP (fetch no blur, tolerante a falta de internet).
- `stepper.html` com indicador de "rascunho salvo"; ícones ilustrados nas etapas 3 e 4 via `icone_documento.html` (estados neutro/validado conforme upload).
- Uploads (RG/CNH, comprovante) com validação de extensão e tamanho (10 MB), atributo `capture` para tirar foto no celular.
- 8 novos testes (total 27) cobrindo os critérios de aceite: retomada exata da etapa com dados preservados, CPF inválido rejeitado, revisão editável sem perda, fluxo completo.

**Decisões:**
1. Wizard com implementação própria (permitida pelo manual) em vez de `django-formtools` — o rascunho precisa viver no banco (`rascunho_wizard_dados`), não na sessão, para sobreviver a troca de aparelho/navegador.
2. `Acompanhante` adiado para a Fase 3: o model tem FK obrigatória para `SolicitacaoTFD`, que ainda não existe.
3. Arquivos da Etapa 4 salvos direto em `FileField`s do `Paciente` (`documento_identidade`, `comprovante_residencia`) — arquivo não é serializável em JSON de rascunho. O manual não previa esses campos no model; desvio pragmático registrado.
4. Mensagens (`django.contrib.messages`) renderizadas globalmente no `base.html` — alertas de pendência aparecem em qualquer tela.

## Fase 3 — Núcleo de Solicitações de TFD (concluída em 22/07/2026)

**Entregue:**
- Models `SolicitacaoTFD` (com protocolo `TFD-AAAA-NNNNNN` gerado com `select_for_update`), `LaudoMedico`, `DocumentoAnexo`, `HistoricoSolicitacao`, `TipoTratamento`, `Especialidade`, `Acompanhante` (pacientes) e `UnidadeReferencia` (agenda, antecipado por FK) + `Notificacao` (notificacoes, antecipado pela regra 4.4).
- Máquina de estados em `solicitacoes/services.py`: transições nomeadas (`enviar`, `iniciar_analise`, `aprovar`, `solicitar_documentacao`, `reenviar_documentacao`, `negar`, `agendar`, `concluir`, `cancelar`); transições inválidas lançam `TransicaoInvalida`; `negar`/`solicitar_documentacao` exigem justificativa.
- Cada transição grava `HistoricoSolicitacao` (linguagem simples) e emite o signal `transicao_realizada`; receiver em `signals.py` cria `Notificacao` in-app via `notificacoes.services.notificar` (canal-agnóstico).
- Wizard de solicitação em 5 etapas (seção 3.6): tratamento → laudo → exames (multi-upload opcional) → acompanhante (pré-obrigatório para idoso/PCD/menor, regra 4.2) → revisão/envio; usa a própria `SolicitacaoTFD` em `RASCUNHO` como rascunho.
- Componentes `badge_status.html` (tradução amigável de todos os status) e `timeline_solicitacao.html` + tela de detalhe do pedido com timeline.
- Upload de laudo/exames validado (PDF/JPG/PNG, limite configurável `UPLOAD_TAMANHO_MAXIMO_MB`, default 10).
- Seed de domínio (15 especialidades, 5 tipos de tratamento) via data migration, editável no admin.
- 14 novos testes (total 41): transições inválidas bloqueadas, fluxo feliz completo, estados terminais, pendência/reenvio, notificação e timeline sem jargão técnico, wizard ponta a ponta, isolamento entre pacientes (404).

**Decisões:**
1. Rascunho da solicitação é a própria entidade com `status=RASCUNHO` (não JSON) — os anexos precisam de FK real.
2. `Notificacao` + `notificar()` antecipados da Fase 6 (mínimo in-app), porque a seção 2.3 exige notificação em toda transição já na Fase 3. Fase 6 adiciona Celery/e-mail/SMS.
3. Historico é criado dentro de `services._transicionar` (caminho único de escrita); o signal fica responsável só pela notificação — mais auditável que signal para ambos.
4. Aviso educativo de distância mínima (regra 4.1) adiado: depende de fonte de distância entre municípios (a definir — tabela IBGE/rotas). Registrado como pendência.

## Fase 4 — Painel do Paciente (concluída em 22/07/2026)

**Entregue:**
- `/painel/` (`dashboard/views_paciente.py`): cartão de destaque com status amigável da solicitação mais recente, lista "Minhas Solicitações" (protocolo + ícone + badge), grade de documentos com `icone_documento.html` nos estados neutro/pendente/validado refletindo `DocumentoAnexo.status_validacao`, alerta de rascunho não enviado, botão "Nova Solicitação" e botão de instalação do PWA (variante discreta).
- Bloco de pendência em destaque: documentos `REJEITADO` aparecem com motivo e formulário de reenvio direto no painel.
- Reenvio substitui apenas o documento apontado (regra 4.3); quando não resta rejeição, a solicitação volta automaticamente para `EM_ANALISE` via `services.reenviar_documentacao`.
- "Meus Dados": atualização de endereço/telefones reutilizando o form da etapa 2, sem reabrir o wizard.
- Pós-login direcionado por perfil: `PACIENTE` → `/painel/`, internos → `/secretaria/`; aceite LGPD idem. Menu "Minhas Solicitações" aponta para o painel.
- 5 novos testes (total 46): nunca exibe status técnico, reenvio isolado do documento, isolamento entre pacientes, meus dados sem wizard, RBAC do painel.

**Pendência:** bloco "próxima viagem" (cartão de embarque) entra na Fase 6 junto com o model `Viagem`.

## Fase 5 — Painel da Secretaria / Backoffice (concluída em 22/07/2026)

**Entregue:**
- `/secretaria/` (`FilaTrabalhoView`): fila filtrável por status, especialidade e "só meus casos", ordenada por data de criação (mais antigo primeiro — urgência), com contagem por status e paginação.
- `/secretaria/solicitacao/<pk>/` (`AnaliseSolicitacaoView`): laudo embutido (`<iframe>` para PDF, `<img>` para foto), checklist de documentos com botões Válido/Rejeitado (rejeição exige motivo, sempre visível ao paciente depois), dados do acompanhante, campo de observações internas (nunca exposto ao paciente).
- Ações via `AcaoSolicitacaoView` (`triar`, `aprovar`, `pendencia`, `negar`), sempre passando pela máquina de estados de `solicitacoes.services` — nunca `.save()` direto; `TransicaoInvalida` vira mensagem amigável em vez de erro 500.
- Restrição por perfil: `ATENDENTE` triagem apenas (bota Aprovar/Negar somem do HTML e o POST direto retorna 403 via `PermissionDenied` em `_exigir_decisao`); só `AUDITOR`/`GESTOR` aprovam ou negam.
- `ValidarDocumentoView`: aprova ou rejeita documento individual; rejeição sem motivo é bloqueada no servidor.
- Auditoria (regra 4.5): abrir a análise com laudo presente grava `LogAcesso` (usuário, solicitação, recurso `LAUDO_MEDICO`).
- Modal de confirmação reutilizável (`modal_confirmacao.html`) para pendência/negativa, sempre pedindo justificativa antes de confirmar.
- `badge_status.html` estendido para também traduzir `DocumentoAnexo.status_validacao` (PENDENTE/VALIDO/REJEITADO).
- 12 novos testes (total 58): filtro de fila, restrição de perfil (HTML e POST direto), negar sem motivo bloqueado, pendência exige descrição, transição inválida não quebra a tela, log de acesso ao laudo, RBAC do paciente na tela de análise.

**Decisões:**
1. `AcaoSolicitacaoView` usa um único endpoint parametrizado por `acao` (`triar|aprovar|pendencia|negar`) em vez de 4 views — menos rotas, mesma cobertura de teste.
2. Auditoria de acesso ao laudo é registrada no `GET` da tela de análise (não em endpoint separado) — é o único ponto onde o dado sensível é efetivamente exibido.
3. Dashboard gerencial (perfil Gestor, gráficos) fica para uma iteração futura — o manual já prevê isso como parte da seção 3.8, mas não é um critério de aceite explícito da Fase 5; registrado como pendência.

**Pendência conhecida:** dashboard gerencial com indicadores/gráficos (Chart.js) ainda não implementado.

## Interlúdio — Redesign de UX/UI e fluxo unificado "Começar" (22/07/2026)

**Motivação:** antes de seguir para a Fase 6, o cliente pediu uma interface mais dinâmica/moderna e uma mudança de UX: o clique em "Começar" não deveria abrir uma tela de login separada — deveria se sentir como o início do próprio wizard, pedindo Nome/Sobrenome/CPF e, a partir do CPF, revelando automaticamente o campo de senha (login) ou os campos de criação de conta, tudo na mesma tela.

**Entregue:**
- **Sistema de design elevado:** `design-tokens.css` ganhou escala de elevação (`--sombra-1/2/3`), durações/curva de movimento (`--duracao-*`, `--curva-suave`) e glow de cor primária. `base.css` recebeu micro-interações consistentes (botões com leve elevação/scale ao interagir, cards com hover elevado, header com blur+sombra ao rolar via `reveal.js`), hero da home com formas decorativas animadas ("aurora" em CSS puro, respeitando `prefers-reduced-motion`), stepper com linha de conexão entre os passos e destaque animado no passo atual, e entrada animada dos cartões de cada etapa do wizard (`.cartao--entrada`).
- **HTMX + Alpine.js auto-hospedados** (`static/js/vendor/`) — stack já prevista na seção 2.1 do manual mas ainda não usada até aqui. Baixados localmente (não via CDN) para manter a leveza/confiabilidade offline-first já seguida pelo PWA.
- **Utilitário `.reveal`** (`static/js/reveal.js`): entrada suave por `IntersectionObserver` ao rolar a home/painel, com fallback 100% funcional sem JS.
- **Fluxo unificado "Começar" (`accounts/forms.py::OnboardingForm`, `accounts/views.py::ComecarView`/`VerificarCPFView`, `/comecar/`):** uma única tela pede Nome, Sobrenome e CPF; ao sair do campo CPF, uma chamada HTMX (`/comecar/verificar-cpf/`) devolve um fragmento revelando **ou** o campo de senha (CPF já cadastrado) **ou** senha+confirmação+data de nascimento+nome da mãe (CPF novo) — sem qualquer redirecionamento a uma página de login separada. A validação de verdade (incluindo autenticação e o mesmo rate limiting de `core/ratelimit.py`) acontece só no POST final, nunca confiando no fragmento do HTMX. Criar conta pelo fluxo já semeia o rascunho da Etapa 1 do wizard (`rascunho_wizard_dados`, `rascunho_wizard_step=2`), pulando direto para a Etapa 2 (Contato).
- `_destino_pos_login` corrigido: pacientes agora são sempre roteados para `cadastro_paciente` (que decide sozinho entre continuar o wizard ou ir ao painel), em vez de cair direto em `/painel/` mesmo com cadastro incompleto — corrige um gap que já existia no login tradicional.
- Home e painel do paciente redesenhados: CTA único "Começar agora" no hero (a antiga separação "Solicitar TFD" / "Entrar no Sistema" foi unificada), cards de ação com ícone em destaque e hover elevado, jornada do cidadão com linha de conexão; painel do paciente reorganizado em classes dedicadas (`.painel-*`) substituindo estilos inline, com cabeçalho claro (saudação + ações), bloco de pendência mais destacado, grade de documentos com fundo diferenciado e lista de solicitações com hover.
- Login interno da Secretaria (`/entrar/`) mantido intacto — a nova tela `/comecar/` é exclusiva do fluxo do cidadão; `/entrar/` continua acessível (inclusive linkado a partir de `/comecar/`) para servidores e para quem prefere o login tradicional.
- 23 novos testes em `accounts/tests_onboarding.py` (total 70): criação inline de conta com validações (senha fraca, confirmação divergente, campos obrigatórios), autenticação inline de conta existente, bloqueio por tentativas reaproveitando o rate limiter, CPF inválido, usuário já autenticado pulando a tela.

**Decisões:**
1. A checagem de CPF via HTMX é **só uma prévia visual** — nunca decide sozinha se cria conta ou loga; o POST final sempre revalida tudo do zero, incluindo existência do CPF, para não abrir brecha de segurança em torno do rate limiting.
2. HTMX/Alpine self-hosted (não CDN) para não introduzir uma dependência de rede externa num sistema pensado para conexões ruins de municípios pequenos.
3. `/cadastro/` (formulário antigo) e `/entrar/` continuam existindo — não foram removidos, apenas deixaram de ser o caminho principal a partir da home. Isso preserva compatibilidade com qualquer link direto já compartilhado e mantém o login interno da Secretaria funcionando como antes.

## Interlúdio 2 — Correções de UX, KPIs, push (Firebase) e assistente de IA (22/07/2026)

**Motivação:** rodada de ajustes e pedidos do cliente sobre o redesign anterior — correções pontuais (CPF, botão de instalar), responsividade, KPIs no painel e dois recursos adiantados de fases futuras (push via Firebase da Fase 6, assistente de IA da Fase 7), porque o cliente queria os widgets funcionando agora.

**Correções:**
- Fluxo "Começar": CPF completo mas inválido agora devolve um aviso claro pedindo para redigitar (`existe="invalido"` no fragmento HTMX), em vez de ficar em silêncio — CPF incompleto (ainda digitando) continua silencioso, sem incomodar.
- Botão de instalar o PWA: removido o selo "Você já tem o app instalado" — dependia de uma flag em `localStorage` que nunca era limpa (permanecia `true` para sempre após uma instalação, mesmo depois de desinstalar), então podia aparecer errado; o cliente pediu para tirar mesmo, então a lógica e o markup do selo foram removidos por completo. Emoji 📲 trocado por ícone SVG (seta para "baixar/instalar") em `currentColor`.
- Responsividade: header ganhou menu hambúrguer (Alpine.js) abaixo de 768px — antes os links de navegação simplesmente desapareciam no celular sem alternativa nenhuma.
- Links secundários (esqueci minha senha, criar conta, entrar como servidor) viraram botões minimalistas (`.botao--fantasma`) em vez de texto sublinhado solto.

**Progresso/UI dos wizards:**
- Stepper (`components/stepper.html`) agora mostra um ícone SVG por etapa (do sprite de documentos + um novo `icon-endereco`) em vez de só o número — usa um filtro de template novo (`indice`, em `core/templatetags/tfd_icons.py`) para parear `nomes_etapas`/`icones_etapas` por posição. O indicador de rascunho salvo já existia (seção 3.4) e passou a aparecer também na tela de retomada.

**KPIs no painel (adiantado da Fase 6):**
- Model `Viagem` (`agenda/models.py`) criado agora — só a modelagem mínima para os KPIs funcionarem; a tela de agendamento da Secretaria continua sendo entregue de fato na Fase 6.
- Painel do paciente ganhou uma linha de KPIs minimalista: viagens realizadas (contagem) e próximo TFD confirmado (data/horário/local da próxima `Viagem` agendada, com estado vazio quando não há nenhuma).

**Notificações push via Firebase (adiantado da Fase 6):**
- Dependência nova: `firebase-admin` (backend, envia push).
- Model `DispositivoPush` (`notificacoes/models.py`) guarda o token FCM de cada dispositivo do usuário.
- `notificacoes/push.py::enviar_push_para_usuario` — no-op silencioso se `FIREBASE_CREDENTIALS_PATH` não estiver configurado (mesmo padrão do `GEMINI_API_KEY`/token do e-SUS já usados no projeto); nunca deixa uma falha de push quebrar uma transição de status. Chamado automaticamente de dentro de `notificacoes.services.notificar()` — ou seja, toda transição que já disparava notificação in-app (aprovação, negativa, pendência, agendamento — regra 4.4) agora *também* dispara push, sem precisar mudar quem chama.
- **Onde colocar as chaves:** documentado em `.env.example` e como comentário em `config/settings/base.py` — `FIREBASE_CREDENTIALS_PATH` (JSON da conta de serviço, só backend) e `FIREBASE_WEB_API_KEY`/`FIREBASE_AUTH_DOMAIN`/`FIREBASE_PROJECT_ID`/`FIREBASE_MESSAGING_SENDER_ID`/`FIREBASE_APP_ID`/`FIREBASE_VAPID_KEY` (config do app Web, não-secreta, injetada no `<head>` só quando presente).
- Frontend: SDK compat do Firebase auto-hospedado (`static/js/vendor/firebase-*-compat.js`), `static/js/push.js` (pede permissão só sob clique explícito em "Ativar notificações", nunca automático) e `templates/firebase-messaging-sw.js` (Service Worker exigido pelo Firebase para push em segundo plano, separado do `sw.js` do PWA).
- **Pendência explícita:** os lembretes agendados (D-1 antes da viagem, "confirme sua solicitação") dependem de uma tarefa periódica (Celery Beat), que só é montada na Fase 6 de verdade — o que existe agora é o envio reativo a cada mudança de status, não os lembretes por data.

**Assistente de IA (adiantado da Fase 7 — MVP da camada "chat contextual/texto" da seção 3.9):**
- App `ia_assistente` ganhou `prompts.py` (prompt de sistema rígido: só orienta sobre uso do sistema/processo de TFD, nunca opina sobre o mérito de um caso, e emite um marcador `[ATENDENTE]` quando não sabe responder ou o cidadão pede uma pessoa), `services.py` (chama a API Gemini) e `views.py` (`AssistenteChatView`, aberta a anônimos — o manual exige o assistente em 100% das telas).
- Dependência nova: **`google-genai`** — não `google-generativeai` (esse pacote foi descontinuado pela Google em 2025; o SDK atual é outro, `from google import genai`).
- Widget flutuante (`assistente_flutuante.html`) reescrito como um painel de chat de verdade (Alpine.js: `x-data="assistenteChat"`, definido em `static/js/assistente.js`), substituindo o placeholder de mensagem fixa.
- Botão de WhatsApp aparece automaticamente quando a IA não sabe responder, e também por escolha do cidadão a qualquer momento ("Prefiro falar com um atendente") — link `wa.me` montado a partir de `config.telefone_secretaria` via `tenant_config.context_processors._link_whatsapp`.
- Widget "Meus Dados" e "Tirar dúvidas" adicionados ao painel como cards de ação (`.widget-acao`); o de dúvidas dispara o assistente via evento customizado do Alpine (`$dispatch('abrir-assistente')`) sem acoplar os dois componentes diretamente.
- **Pendência explícita:** as camadas de leitura por voz (TTS literal) e instrução contextual falada por etapa (seção 3.9, camadas 2 e 3) continuam para a conclusão formal da Fase 7 — o que existe agora é só a camada de chat em texto.

**Achado à parte (não relacionado a este trabalho):** existe um arquivo `.env` na raiz do projeto (gitignorado) com uma única linha que parece um token/credencial, não criado por mim nesta sessão. Sinalizado ao usuário; não foi alterado.

- 13 novos testes (total 87): CPF inválido pede redigitação, KPIs (vazio/com viagem futura/conta só REALIZADA), registro de dispositivo push (inclui reatribuição de token entre usuários), no-op do push sem credenciais, assistente sem IA configurada aciona atendente, "pedir atendente" direto, anônimo consegue usar o assistente, link do WhatsApp formatado corretamente.

## Interlúdio 3 — Capa institucional, Painel Dev e Veículos/Viagens (22/07/2026)

Rodada de ajustes a partir do plano `plano-ajustes-capa-secretaria.md`
(escrito antes de executar, conforme pedido do cliente).

**1. Botão "Acessar minha conta":** volta a apontar para `/entrar/` (login
tradicional) em vez do fluxo unificado `/comecar/` — esse card é para quem
já sabe que tem conta; `/comecar/` continua sendo a porta de entrada para
quem talvez ainda não tenha.

**2. Capa institucional editável:** `ConfiguracaoInstitucional` ganhou
`titulo_capa` (o H1 da home, antes fixo no template). `banner_capa`
(existia desde a Fase 0, mas nunca era usado) passa a ser renderizado como
foto de fundo — na home (hero, com overlay gradiente na cor institucional
para manter contraste) e nas telas `entrar.html`/`comecar.html` (classe
`.secao-com-fundo`). Sem banner configurado, nada muda visualmente.

**3. Painel do Desenvolvedor (`/painel-dev/`, adiantado da Fase 8):**
`tenant_config.PainelInstitucionalView` edita `ConfiguracaoInstitucional`.
Admin DEV/superuser editam tudo; **Gestor edita só o conjunto "capa"**
(banner, título, texto de ajuda) — desvio pontual da RBAC da seção 5 do
manual (lá, só Admin DEV mexe em identidade visual), decidido pelo
cliente e reforçado no formulário: o Gestor nem recebe os outros campos
no `ModelForm` (não é só ocultar no template — um POST forçando
`nome_municipio` não tem efeito, porque o campo não existe no form).
Toda alteração é auditada em `LogAcesso`. `_destino_pos_login` agora manda
todo `is_superuser`/`ADMIN_DEV` direto para esse painel — nunca cai na
home pública.

**4. Aviso de rascunho salvo:** virou um banner de verdade (retângulo
arredondado, fundo e borda na cor de sucesso, ícone de check) em vez de
texto solto.

**5. Logo do sistema no header:** o texto `{{ config.nome_programa }}`
foi substituído por um logotipo próprio do produto (ícone + "TFD Digital"),
**inline no HTML** (não `<img src="...">`) — importante porque
`currentColor` só é herdado da página quando o SVG está inline; um `<img>`
apontando para um arquivo `.svg` externo carrega o SVG no seu próprio
contexto e ignora o CSS da página, então a marca não seria tingida pela
cor institucional. É um placeholder limpo (seção 3.13 do manual planeja
uma peça de marca definitiva depois — só trocar o arquivo/markup).

**6. Espaçamento + divisor no header:** brasão do município e logo do
sistema agora têm mais respiro entre si, com um "|" separando os dois.

**7. Botão "Instalar" removido do header global:** já existe em destaque
na home e discretamente no painel do paciente — duplicar no header de
toda página era redundante.

**8. Texto do KPI "próximo TFD":** removido o "—" solto; texto do estado
vazio agora é "Nenhum TFD confirmado para você neste momento."

**9. Secretaria — veículos, alocação de passageiros, PDF e histórico:**
- Model `Veiculo` novo (`agenda`): placa, modelo, capacidade, motorista
  padrão, ativo.
- `Viagem.veiculo` deixou de ser texto livre e virou `ForeignKey(Veiculo)`
  — é essa mudança que permite agrupar várias `Viagem` (uma por paciente)
  sob o mesmo veículo e data, sem precisar de um modelo novo de "corrida":
  a própria combinação veículo+data já identifica quem vai em qual carro.
- **Tela "Viagens por veículo"** (`/secretaria/viagens-por-veiculo/`):
  escolhe veículo + data, vê a lista de passageiros (nome, protocolo,
  telefone, se precisa acompanhante).
- **Manifesto em PDF** (dependência nova: `reportlab` — escolhido em vez
  de `weasyprint` por não depender de bibliotecas nativas do sistema,
  mais simples de instalar em servidor de prefeitura pequena): botão na
  mesma tela gera o PDF com veículo, placa, motorista, data e a lista de
  passageiros.
- **Histórico de viagens** (`/secretaria/historico-viagens/`): lista
  filtrável por veículo ou nome do paciente.
- **Fora do escopo desta rodada (fica para a Fase 6 completa):** a tela de
  "agendar uma viagem pela primeira vez" (associar solicitação aprovada a
  veículo/data) continua sendo feita pelo Django Admin por ora — é
  suficiente para operar o que foi pedido aqui (organizar quem já está
  alocado), mas o fluxo de auto-atendimento do atendente é Fase 6.

**Desvio técnico registrado:** cadastro de veículos em si (placa, modelo,
capacidade) também fica no Django Admin nesta rodada — não foi pedida uma
tela própria de CRUD de veículos, só a organização de passageiros por
veículo já cadastrado.

- 20 novos testes (total 100): CPF válido/GESTOR restrito ao form
  reduzido mesmo forçando POST, redirecionamento de superuser, viagens
  filtradas por veículo/data, geração real do PDF (verifica assinatura
  `%PDF` no conteúdo), histórico filtrado por veículo e por nome de
  paciente, RBAC de paciente bloqueado nas telas novas.

## Interlúdio 4 — Agendamento de viagens, motoristas e veículos (23/07/2026)

Plano em `plano-agendamento-viagens.md`, escrito antes de executar. Traz
para agora uma fatia real da Fase 6 (bem maior que os "adiantamentos"
anteriores) — o cliente pediu explicitamente a tela de agendamento do
atendente, então ela deixa de ser "fica para a Fase 6" e é entregue aqui.

**Ajustes rápidos:**
- Header: nome do município removido de baixo da logo do sistema (fica só brasão | logo).
- `nome_programa` agora é `editable=False` no model — some do Painel do Desenvolvedor e vira só leitura no Django Admin. Continua fixo em "TFD Digital".
- Novo campo `logo_sistema` (ImageField, só no formulário completo/Admin DEV): quando presente, o header usa essa imagem; na ausência, cai no SVG inline padrão (fallback).
- `core/mixins.py::RoleRequiredMixin` ganhou bypass para `is_superuser` — Admin DEV acessa qualquer tela, inclusive as de perfis internos da Secretaria, sem exceção por view.

**Reestruturação de modelagem (substitui o `Viagem` do Interlúdio 3):**
o modelo anterior (1 viagem = 1 paciente) não atendia ao pedido real —
agora é 1 viagem = N passageiros, com vagas contadas a partir da
capacidade do veículo:
- `Motorista` (novo): cadastro próprio, nunca fixo por veículo — o mesmo
  motorista pode dirigir carros diferentes em viagens diferentes no
  mesmo dia, exatamente como pedido.
- `Veiculo`: perdeu o campo `motorista_padrao` (não fazia mais sentido).
- `ViagemProgramada` (novo, substitui `Viagem`): veículo + motorista +
  data/horário/local. `vagas_disponiveis` é sempre uma propriedade
  calculada (`capacidade - passageiros.count()`), nunca um campo solto
  que possa dessincronizar.
- `PassageiroViagem` (novo): o assento em si. Vem de uma `SolicitacaoTFD`
  aprovada (dispara `solicitacoes.services.agendar`, já existente desde a
  Fase 3 — notifica o paciente) **ou** de um cadastro manual da
  Secretaria (nome + CPF, para quem foi ao balcão pedir uma vaga sem
  solicitação no sistema ainda).

**Vínculo automático por CPF:** `agenda/services.py::vincular_passageiro_por_cpf`
roda dentro de `OnboardingForm.identificar_ou_criar` (fluxo "Começar") —
ao criar a conta, qualquer assento manual reservado para aquele CPF (e
ainda sem conta vinculada) é associado na hora. Cadastro manual pela
Secretaria também já verifica na hora se aquele CPF tem conta e vincula
direto, sem esperar.

**Telas novas (Secretaria):**
- Cadastro de veículos e de motoristas (lista + formulário simples,
  ativar/desativar).
- Calendário mensal de viagens (`/secretaria/calendario/`) — grade
  server-rendered, sem biblioteca JS de calendário (mantém a filosofia
  leve do projeto), navegação mês anterior/próximo, atalho "+ Nova
  viagem" em qualquer dia.
- Criar viagem programada, detalhe (vagas ocupadas/totais, adicionar
  passageiro de solicitação aprovada **ou** manual, remover passageiro
  — libera a vaga na hora).
- Manifesto em PDF reescrito para `ViagemProgramada` (lista todos os
  passageiros, não mais 1 por PDF).

**Conclusão automática (no dia seguinte à viagem):**
`agenda/services.py::concluir_viagens_vencidas()` — toda viagem com data
passada vira "Realizada", e as solicitações vinculadas que estavam
"Agendado" recebem `solicitacoes.services.concluir(...)`. Exposta como
comando de management (`python manage.py concluir_viagens_vencidas` —
testável diretamente, é o que os testes automatizados exercitam) **e**
como tarefa Celery Beat (`agenda/tasks.py` + `CELERY_BEAT_SCHEDULE` às
3h da manhã, `docker-compose.yml` ganhou o serviço `celery-beat`) — essa
segunda via é o mecanismo de produção, mas depende de um processo
`celery beat` de verdade rodando, o que este ambiente de desenvolvimento
sem Docker não tem.

**Desvio técnico registrado:** a modelagem de "vagas" é sempre calculada,
nunca armazenada — decisão deliberada para não correr risco de
dessincronizar contagens (ex.: remover um passageiro sem atualizar um
contador solto).

- 21 novos testes (total 108): vagas calculadas corretamente, viagem fica
  lotada no limite exato, bloqueio ao tentar adicionar sem vaga,
  vinculação de paciente já existente na hora, vinculação retroativa ao
  criar conta depois, RBAC das novas telas (paciente bloqueado, superuser
  acessa), calendário mostra viagem do mês certo, manifesto PDF gerado
  para viagem com múltiplos passageiros, conclusão automática vira
  "Realizada" e conclui a solicitação vinculada, viagem futura não é
  afetada.

## Interlúdio 5 — Itinerário, viagens/passageiros recorrentes e dashboard da Secretaria (23/07/2026)

Dois planos escritos antes de executar: `plano-itinerario-recorrencia.md`
(itinerário + recorrência) e `plano-dashboard-secretaria-ux.md` (dashboard,
wizard, correções de UX pedidas depois).

**Itinerário:** model `Itinerario` (nome, ponto de partida padrão, paradas
padrão) — reaproveitável, não obrigatório. `ViagemProgramada` ganhou
`itinerario` (FK), `paradas` (texto, editável por viagem — "preenchido no
ato") e `previsao_retorno`. Manifesto em PDF e o bloco "próxima viagem" do
painel do paciente passaram a mostrar partida, paradas e previsão de
retorno — "compartilhado com os cidadãos" via notificação automática
sempre que uma viagem é criada com passageiro ou tem seus dados editados.

**Viagens e pacientes recorrentes:** `SerieViagemRecorrente` (dia da
semana, veículo, motorista, horário, itinerário, início/fim opcional) gera
`ViagemProgramada` automaticamente (`agenda.services.gerar_ocorrencias_recorrentes`,
comando de management + tarefa Celery Beat, mesmo padrão de
`concluir_viagens_vencidas`) numa janela de 8 semanas — idempotente, nunca
duplica. `RecorrenciaTransporte` liga um paciente a uma série; toda nova
ocorrência gerada já o adiciona como passageiro automaticamente (respeitando
vagas). **Edição não engessada:** editar uma ocorrência específica marca
`personalizada=True` (protege aquele dia); editar a série só afeta
ocorrências futuras *ainda não geradas*; a ação explícita "Aplicar a todas
as futuras" propaga veículo/motorista/horário/itinerário para as já
geradas que não foram personalizadas individualmente.

**Dashboard da Secretaria (correção de arquitetura):** `/secretaria/`
deixou de ser a fila de trabalho (que virou `/secretaria/fila/`) e passou
a ser um painel central com KPIs (solicitações pendentes, solicitações do
mês, cadastros no sistema, viagens do mês) e widgets para cada área de
gestão. `_destino_pos_login` de ATENDENTE/AUDITOR/GESTOR passou a apontar
para cá.

**Editar capa virou modal, não mais link para o Painel Dev:** o cliente
apontou que linkar `/painel-dev/` (exclusivo do Admin DEV) a partir da
tela da Secretaria não fazia sentido lógico. Corrigido: o widget "Editar
capa da home" no dashboard da Secretaria abre um **modal** com o mesmo
formulário reduzido do Gestor — `PainelInstitucionalView.post` ganhou
suporte a um campo `next` para redirecionar de volta ao dashboard da
Secretaria em vez de `/painel-dev/`, sem duplicar lógica de validação/permissão.

**Correção de CSS:** as telas de cadastro de veículo/motorista usavam
flex inline sem regra de empilhamento em telas estreitas (virava uma
bagunça de 2 colunas parciais no mobile). Trocado por uma classe dedicada
(`.formulario-linha`, com breakpoint explícito de empilhamento).

**Wizard de criação de viagem:** reconstruído com Alpine.js — um único
formulário, painéis client-side (sem round-trip por etapa, já que são
poucos campos): veículo → motorista → itinerário → data/horário → revisão.
Se não houver veículo/motorista cadastrado, o próprio passo já abre no
modo "cadastrar novo" e a criação acontece na mesma submissão que cria a
viagem. Itinerário e paradas deixaram de ser perguntados como coisas
separadas — escolher um itinerário salvo preenche partida/paradas na hora
(dados já carregados na página via Alpine, sem nova requisição), e isso
continua editável.

**Solicitações pendentes com modal de triagem:** nova tela
`/secretaria/pendentes/`, acessível pelo KPI do dashboard — lista compacta
com um modal Alpine (dados pré-carregados na página, sem requisição por
linha) mostrando o essencial para decidir se vale abrir a análise
completa. O modal não substitui as ações de aprovar/negar — só ajuda a
triar mais rápido.

- 10 novos testes (total 134): redirecionamento pós-login para o
  dashboard, KPIs corretos, permissão do widget de editar capa por
  perfil, modal de capa com `next` funcionando, fila acessível na nova
  URL, RBAC do dashboard, pendentes filtra corretamente, criação de
  viagem com veículo e motorista novos na mesma submissão, bloqueio sem
  placa informada. Também corrigidos dois testes antigos
  (`dashboard/tests_secretaria.py`) que ainda apontavam para `/secretaria/`
  esperando a fila — atualizados para `/secretaria/fila/` após a mudança
  de rota do dashboard.

## Correção — validação do wizard de Nova Viagem (23/07/2026)

Reportado pelo cliente: o wizard de criação de viagem deixava avançar de
etapa sem preencher os campos obrigatórios, e quando o servidor rejeitava
o formulário (placa em branco, motorista em branco, data inválida...) a
resposta era um redirect para a tela em branco — perdendo tudo que já
tinha sido preenchido, sem indicar em qual etapa estava o problema.

**Causa raiz do lado do cliente:** os passos usam `x-show` (Alpine) para
alternar visibilidade — isso só aplica `display:none`, nunca remove o
campo do DOM. Só que a especificação HTML5 marca um campo `display:none`
(ou dentro de um ancestral `display:none`) como "barrado da validação de
formulário" — ou seja, o atributo `required` de um campo em uma etapa que
não está visível no momento do submit é simplesmente ignorado pelo
navegador. Resultado: dava para clicar "Próximo" direto até a Revisão sem
preencher nada e o navegador não bloqueava.

**Correção:** os botões "Próximo" passaram a chamar um método Alpine
(`avancar(destino)`) que valida a etapa atual antes de mudar `passo`,
mostrando uma mensagem de erro inline — não depende mais da validação
nativa do HTML para campos que ficam escondidos.

Do lado do servidor, `CriarViagemProgramadaView.post` foi reescrita para
validar **tudo primeiro, sem efeito colateral** (nada é criado até passar
em todas as checagens) e, se algo falhar, **re-renderiza o mesmo
formulário** com os dados já digitados preservados e a etapa certa aberta
— em vez do redirect antigo que voltava sempre para a etapa 1 vazia.
Também corrigidos dois crashes silenciosos que essa reescrita revelou:
placa duplicada (`IntegrityError` não tratado) e capacidade não-numérica
(`ValueError` não tratado) — ambos agora viram mensagem de erro amigável.

- 3 novos testes (total 137): placa duplicada não derruba a tela,
  capacidade inválida não derruba a tela, erro numa etapa posterior
  preserva os dados já preenchidos das etapas anteriores.

## Fase 6 — Agendamento e Notificações (restante) (23/07/2026)

Plano: `plano-fase6-notificacoes.md`. O agendamento em si (models
`Veiculo`/`Motorista`/`ViagemProgramada`, tela de agendamento, cartão de
"próxima viagem" no painel do paciente) já tinha sido entregue nos
Interlúdios 4 e 5. Faltava só o canal assíncrono de e-mail e o lembrete
D-1 — a copy de cada evento (aprovação, negativa, pendência, agendamento,
itinerário) já existe em linguagem simples desde a Fase 3/Interlúdio 5
(`solicitacoes/services.py` e `agenda/services.py::_descricao_itinerario`),
não foi duplicada em um módulo de "templates" novo.

**E-mail assíncrono:** `notificacoes/email.py` (mesmo padrão *lazy/no-op*
de `push.py` — nunca derruba o fluxo principal, no-op se o usuário não
tiver e-mail) e `notificacoes/tasks.py`
(`enviar_notificacao_assincrona_task`). `notificar()` agora grava a
`Notificacao` in-app na hora e só **enfileira** o despacho de push + e-mail
— quem chama `notificar()` nunca fica esperando uma chamada de rede para
o Firebase ou para o servidor de e-mail responderem (critério de aceite
da Fase 6). `EMAIL_HOST`/`EMAIL_PORT`/`DEFAULT_FROM_EMAIL` etc. já
existiam em `config/settings/prod.py` desde o início do projeto — só
faltava o módulo que de fato chama `send_mail`.

**Lembrete de viagem D-1:** `agenda/services.py::enviar_lembretes_viagens_amanha()`
— roda diariamente (Celery Beat às 18h, `agenda.tasks.enviar_lembretes_viagens_amanha_task`,
mesmo padrão de `concluir_viagens_vencidas`/`gerar_ocorrencias_recorrentes`),
notifica todo passageiro com conta vinculada sobre a viagem do dia
seguinte. Idempotente via novo campo `ViagemProgramada.lembrete_enviado` —
seguro rodar mais de uma vez no mesmo dia sem duplicar aviso. Comando de
management equivalente para teste manual sem Celery Beat:
`enviar_lembretes_viagens_amanha`.

**Fora de escopo (decisão registrada):** SMS/WhatsApp reais não foram
implementados — não há provedor definido pelo município (Twilio, Zenvia
etc. envolvem custo e contrato próprios, uma decisão de negócio, não
técnica). O canal já existe no enum `Notificacao.Canal` e a arquitetura
(`tasks.py` assíncrono) já comporta plugar um `sms.py` no mesmo padrão de
`email.py`/`push.py` assim que houver um provedor escolhido.

- 6 novos testes (total 143): e-mail não quebra sem endereço cadastrado,
  e-mail enviado quando há endereço, `notificar()` popula `mail.outbox`
  via tarefa Celery (eager em dev/test), lembrete D-1 notifica só a
  viagem de amanhã (não a de depois), lembrete é idempotente (não duplica
  numa segunda chamada no mesmo dia), viagem cancelada não recebe
  lembrete.

## Correção — botão Voltar do wizard de viagem (23/07/2026)

Reportado pelo cliente logo após a correção anterior: o botão "Voltar"
do wizard de Nova Viagem também tinha ficado bloqueado. Causa: a correção
da validação por etapa (`avancar()`) tinha sido usada nos botões
"Voltar" também — então uma etapa incompleta (ex.: motorista "novo" sem
nome ainda) impedia até voltar para a etapa anterior. Separado em dois
métodos: `voltar()` nunca valida a etapa atual, só troca de etapa;
`avancar()` continua validando antes de progredir. Cada botão usa o
método certo.

- 1 novo teste de regressão (total 144): garante que nenhum botão
  "Voltar" está ligado a `avancar()`.

## Interlúdio 6 — Painel da Secretaria mais profissional + widget de Relatórios (23/07/2026)

Reportado pelo cliente: "o painel da secretaria ainda está muito
amador". Melhorias:

- **Widgets organizados por seção** ("Solicitações", "Frota e Viagens",
  "Gestão") em vez de uma grade única sem hierarquia — mais fácil de
  escanear visualmente.
- **Ícones distintos por widget**: antes vários widgets diferentes
  reaproveitavam o mesmo ícone (`icon-viagem` para Calendário, Séries E
  Veículos ao mesmo tempo). Adicionados três ícones novos ao sprite
  (`icon-calendario`, `icon-rota`, `icon-relatorio`), no mesmo estilo
  outline-duotone dos já existentes.
- **KPIs com ícone** — cada KPI ganhou um selo circular com ícone,
  reforçando o significado sem precisar ler o rótulo primeiro.
- **Widget "Relatórios"** (pedido explícito, "a partir de um modal"):
  abre um modal com dois tipos de relatório em PDF — viagens programadas
  ou solicitações de TFD — filtrado por período (padrão: mês corrente).
  Reaproveita o mesmo padrão reportlab do manifesto de viagem
  (`agenda/relatorio.py::gerar_manifesto_pdf`); novo
  `gerar_relatorio_viagens_periodo` no mesmo módulo e
  `solicitacoes/relatorio.py::gerar_relatorio_solicitacoes_periodo` (novo
  arquivo, mesmo padrão). Datas inválidas ou invertidas na URL nunca
  derrubam a tela — caem no padrão (mês corrente) ou são trocadas de
  ordem automaticamente.

- 6 novos testes (total 150): PDF de viagens gerado, PDF de solicitações
  gerado, datas invertidas não quebram, datas inválidas caem no padrão,
  paciente não acessa o relatório (RBAC), widget aparece no dashboard.

## Correção — botão do assistente de chat não abria (23/07/2026)

Reportado pelo cliente. Causa: `assistente.js` registra `Alpine.data()`
dentro de um listener de `alpine:init`, mas carregava DEPOIS do script
do Alpine em `base.html`. O Alpine dispara `alpine:init` de forma
síncrona assim que termina de executar seu próprio script (via
`queueMicrotask`) — isso acontece ANTES do próximo `<script defer>` da
lista rodar, já que scripts `defer` executam em ordem, mas cada um drena
a fila de microtasks antes do seguinte começar. Resultado: o listener de
`assistente.js` nunca chegava a ser anexado a tempo, `Alpine.data("assistenteChat", ...)`
nunca era registrado, e `x-data="assistenteChat"` falhava silenciosamente
(erro só visível no console do navegador). Corrigido invertendo a ordem:
`assistente.js` agora carrega antes de `alpine.min.js`.

- 1 novo teste de regressão (total 151): garante que `assistente.js`
  aparece antes de `alpine.min.js` no HTML renderizado.

## Fase 7 — Assistente de IA e Acessibilidade por Voz (23/07/2026)

O widget de chat (`assistente_flutuante.html`) e o endpoint Gemini já
tinham sido entregues num Interlúdio anterior. Completado o restante:

**Botão "Ouvir esta página"** (`static/js/voz.js`, novo): ícone no header,
visível em toda tela quando `ConfiguracaoInstitucional.habilitar_assistente_voz`
está ligado. Dois modos, escolhidos pelo município (`modo_assistente_voz`,
campo novo — `ModoVoz.LITERAL` / `ModoVoz.CONTEXTUAL`):
- **Literal:** lê o texto visível de `#conteudo` com `speechSynthesis` (pt-BR).
- **Contextual:** procura um elemento `[data-instrucao-voz]` visível na
  tela e lê esse roteiro específico em vez do texto literal.

**Roteiros de instrução contextual** (`ia_assistente/prompts.py::ROTEIROS_VOZ`):
um texto por etapa do wizard de cadastro (5), por etapa do wizard de
solicitação (5) e para a tela de acompanhamento quando
`DOCUMENTACAO_PENDENTE` — todos escritos para orientar ativamente o que
fazer (ex.: "aponte a câmera para o documento, com boa luz"), nunca só
repetindo o rótulo do campo, conforme o critério de aceite do manual.
Injetados via `data-instrucao-voz` nos templates-base dos dois wizards
(`pacientes/etapas/_base_etapa.html`, `solicitacoes/etapas/_base_etapa.html`)
e no alerta de pendência em `solicitacoes/detalhe.html`.

**Chat com voz** (pedido explícito do cliente: "leitura e resposta por
voz, além de texto"): botão de microfone no formulário do chat
(`Web Speech Recognition`, pt-BR) transcreve a fala para o campo de
pergunta; a resposta do assistente é falada em voz alta
(`speechSynthesis`) quando o assistente de voz está habilitado. Ambos
com checagem de suporte do navegador — sem quebrar em navegadores sem
essas APIs (o microfone simplesmente não aparece).

**Correção de bug encontrada no caminho**: o botão do chat não abria —
ver seção "Correção — botão do assistente de chat não abria" acima
(ordem de scripts com Alpine).

- 9 novos testes (total 160): `ROTEIROS_VOZ` cobre as 10 etapas dos dois
  wizards + pendência, todos os textos distintos entre si; botão "Ouvir
  esta página" aparece/some conforme o toggle; `data-instrucao-voz`
  presente na etapa 1 de cada wizard e na tela de pendência.

## Fase 8 — Customização White-Label (Admin DEV) (23/07/2026)

Boa parte já tinha sido entregue em interlúdios anteriores: Painel Dev
restrito a `ADMIN_DEV`/superuser editando toda a `ConfiguracaoInstitucional`
(cores, logos, banner, textos, distância mínima), e o `PainelInstitucionalView.post`
**já** gravava um `LogAcesso` a cada alteração (`recurso="CONFIGURACAO_INSTITUCIONAL"`,
`detalhe` com os campos alterados) — só não tinha teste cobrindo isso;
adicionado agora.

**Preview em tempo real** (`static/js/preview_institucional.js`, novo):
cores aplicadas direto nas variáveis CSS da própria página (`--tenant-cor-primaria`/
`--tenant-cor-secundaria`) assim que o Admin DEV mexe no seletor — o
efeito é visto de verdade antes de salvar, no mesmo tema usado pelo
sistema inteiro. Logo/brasão/banner ganham uma miniatura assim que o
arquivo é escolhido (`URL.createObjectURL`), sem enviar nada ao servidor
até o formulário ser de fato submetido.

- 2 novos testes (total 162): script de preview presente na página,
  edição gera `LogAcesso` com os campos alterados no detalhe.

## Fase 9 — Segurança, LGPD e Auditoria (23/07/2026)

**Criptografia em repouso** (`core/encrypted_fields.py`, Fernet/AES +
HMAC): CPF, CNS e RG nunca ficam em texto plano no banco — confirmado
lendo a coluna crua via SQL, não pelo ORM (`core/tests.py::CriptografiaEmRepousoTests`).
Como Fernet não é determinístico, CPF (usado em busca por igualdade —
login, vínculo de passageiro) ganhou um campo-espelho `cpf_hash`
(HMAC-SHA256, nunca reversível) em `Usuario` e `Paciente`; os 5 pontos do
código que faziam `.filter(cpf=...)` foram atualizados para
`.filter(cpf_hash=hash_cpf(...))`. CNS/RG (nunca buscados por igualdade)
e o CPF do `Acompanhante` usam criptografia direta, sem hash. Migração
de dados (`accounts/migrations/0003_backfill_cpf_hash.py`,
`pacientes/migrations/0005_backfill_cpf_hash.py`) recriptografa registros
já existentes. `PassageiroViagem.cpf_manual` (CPF digitado antes da
pessoa ter conta) fica de fora por ora — registrado como pendência no
checklist de segurança.

**LogAcesso agora cobre exames, não só laudo** (regra 4.5) — a mesma
tela de análise que já auditava a leitura do laudo médico passou a
auditar também a leitura de exames anexados.

**Exportação e anonimização LGPD** (`pacientes/services_lgpd.py`):
`exportar_dados_paciente` monta um retrato completo dos dados pessoais
(cadastro + solicitações + histórico), baixável pelo próprio cidadão em
"Meus dados" (JSON) — self-service, sem depender de pedido à Secretaria.
`anonimizar_paciente` embaralha nome/CPF/CNS/RG/contato e desativa a
conta, preservando as solicitações/viagens em si (guarda de registro em
saúde e estatística de gestão) sem identificar a pessoa — irreversível,
por isso só existe via comando de management
(`anonimizar_paciente <username>`), nunca como botão self-service, e
fica auditada em `LogAcesso` (`ANONIMIZACAO_LGPD`).

**Expiração de sessão por inatividade**: já existia desde o início do
projeto (`SESSION_COOKIE_AGE` configurável via ambiente +
`SESSION_SAVE_EVERY_REQUEST=True`, que renova a cada requisição em vez
de contar desde o login) — só faltava documentar no `.env.example` e
cobrir com teste.

**Checklist OWASP Top 10** (`seguranca-checklist-owasp.md`, novo):
revisão manual categoria por categoria. Encontrada e corrigida uma
**vulnerabilidade real de XSS armazenado**: `itinerarios_json` (wizard
de nova viagem) e `pendentes_json` (tela de pendentes) eram injetados
com `|safe` dentro de um atributo `x-data="..."` — como `json.dumps()`
usa aspas duplas literais, um nome de paciente ou de itinerário contendo
aspas fechava o atributo antes da hora e permitia injetar HTML/JS
executável na tela da Secretaria. Como o nome do paciente é preenchido
pelo próprio cidadão no cadastro, isso era uma escalação real de
paciente (não confiável) para atacar a sessão de um atendente/gestor
(confiável). Corrigido removendo o `|safe` — o auto-escape padrão do
Django protege sem quebrar o JSON.

- 14 novos testes (total 176): criptografia não expõe CPF num dump cru,
  ORM continua devolvendo o CPF em texto puro, busca por CPF via hash
  encontra o registro certo, hash determinístico mas irreversível, CPFs
  diferentes geram hashes diferentes, sessão renova a cada requisição,
  tempo de expiração configurável, LogAcesso cobre leitura de exame,
  exportação de dados traz o cadastro completo, paciente baixa os
  próprios dados em JSON, anonimização apaga dados identificáveis mas
  mantém o registro, comando de management anonimiza por username, e os
  2 testes de regressão do XSS armazenado (nome com aspas não quebra o
  wizard de viagem nem a tela de pendentes).

## Fase 10 — Integração e-SUS APS (23/07/2026)

**Limitação real de escopo, mantida do plano:** o "documento de
arquitetura anexo" e o "manual LEDI APS" citados pelo manual não estavam
disponíveis nesta sessão, nem credenciais/endpoint real de nenhum
município. Construída a arquitetura pedida por completo e testável,
com o payload em formato ilustrativo/placeholder — documentado dentro de
`integracao_esus/serializers.py` exatamente onde o mapeamento fino do
LEDI APS real precisa entrar assim que o documento de referência chegar.

App `integracao_esus` (já existia como esqueleto vazio desde a Fase 0,
registrado em `INSTALLED_APPS` mas sem nenhum model) ganhou:

- **`services/esus_api_client.py`** (isolado, mesmo padrão *lazy/no-op*
  de Firebase/Gemini): sem `ESUS_API_URL`/`ESUS_API_TOKEN` configurados,
  o envio nem tenta acontecer (`EsusNaoConfigurado`); erro de
  rede/timeout vira `EsusIndisponivel`, distinto de propósito para a
  tarefa Celery decidir se vale tentar de novo.
- **`LogIntegracao`** (uma linha por solicitação, atualizada a cada
  tentativa — nunca cria linha nova por retry): guarda payload enviado,
  resposta recebida, contagem de tentativas e o último erro.
- **`tasks.py`**: retry manual com backoff exponencial (1min, 2min,
  4min... até 10min, com jitter), até 5 tentativas; ao esgotar, marca
  `ESGOTADO` em vez de ficar preso em `FALHA` para sempre (uma
  armadilha real do `autoretry_for` puro do Celery, evitada de
  propósito).
- **Gatilho automático**: um `receiver` do mesmo signal
  `transicao_realizada` que já dispara notificação ao paciente
  (`solicitacoes/signals.py`) — quando o status vira `APROVADO`, o envio
  ao e-SUS é enfileirado sozinho, sem a Secretaria precisar acionar nada.
- **Painel de saúde da integração** (`/painel-dev/esus/`, exclusivo
  Admin DEV): KPIs de quantos envios estão pendentes/com sucesso/com
  falha/esgotados, e a tabela de histórico. Linkado a partir do Painel
  do Desenvolvedor.

- 12 novos testes (total 188): payload traz protocolo e CNS do paciente,
  cliente sem configuração não tenta enviar, erro de rede vira exceção
  distinta, sucesso decodifica a resposta, `processar_envio` marca
  sucesso/falha/esgotado corretamente, aprovar uma solicitação cria o
  `LogIntegracao` sozinho (via signal), reenviar não duplica o log,
  RBAC do painel de saúde (só Admin DEV), link do painel só aparece
  para Admin DEV.

## Fase 11 — DevOps: Docker, CI/CD e Observabilidade (23/07/2026)

**`docker-compose.prod.yml`** (novo — o `docker-compose.yml` original
continua sendo só o de desenvolvimento, agora com o comentário
apontando pro certo): app (Gunicorn), PostgreSQL, Redis, Celery worker,
Celery beat e Nginx (`nginx/tfd.conf` — termina TLS, serve `/media/`
direto do disco, bloqueia `/metrics` da rede pública). Imagem publicada
pelo CI, nunca buildada no servidor de produção.

**Pipeline GitHub Actions** (`.github/workflows/ci-cd.yml`): lint (ruff,
`ruff.toml` novo — regras mínimas: erros de sintaxe + pyflakes, sem
forçar reformatação de uma base de código já grande) → testes (Postgres
+ Redis de serviço, mesma suíte completa) → build da imagem Docker →
push para o GHCR, marcada com o SHA do commit e `latest`. Só a branch
`main` publica imagem; PRs só rodam lint+testes.

**Playbook Ansible** (`ansible/deploy.yml` + `inventory.example.yml`):
atualiza N servidores municipais numa execução só — cada um roda sua
própria instância isolada (Single-Tenant Físico). Falha de checagem de
saúde num servidor é reportada, mas não trava a atualização dos outros.

**Sentry** (`config/settings/prod.py`): sem `SENTRY_DSN`, é um no-op
documentado — nada é enviado. `release` usa `APP_VERSION` (o SHA do
commit) para saber exatamente qual deploy causou cada erro.
`send_default_pii=False` — nunca envia CPF/CNS/dado de saúde ao Sentry.

**Prometheus** (`django-prometheus`): `/metrics` exposto e bloqueado da
rede pública no Nginx (só a rede interna do Docker acessa). Cobre
requisições/latência/status HTTP — métricas em nível de query do banco
ficaram de fora por ora (exigiria trocar o `ENGINE` do `DATABASES`
dinamicamente entre SQLite/Postgres, risco desnecessário para o ganho
marginal frente ao que a Grafana já recebe via requisição).

**Versionamento do `sw.js`**: `VERSAO_CACHE` deixou de ser fixo
(`"tfd-v1"`) e passou a vir de `settings.APP_VERSION` — o Dockerfile
aceita `APP_VERSION` como build-arg (o CI passa o SHA do commit), então
cada deploy troca o nome do cache do Service Worker sozinho, e quem já
tem o PWA instalado recebe a versão nova na próxima abertura, sem
precisar desinstalar/reinstalar.

**Lint pego pelo ruff antes mesmo de rodar os testes:** um `override_settings`
usado sem import em `tenant_config/tests.py` (teria quebrado o teste na
hora de rodar) e duas variáveis de teste atribuídas e nunca usadas —
corrigidos.

- 2 novos testes (total 190): cache do Service Worker muda de nome
  quando `APP_VERSION` muda, endpoint `/metrics` responde.

## Fase 12 — Testes, QA e Acessibilidade (23/07/2026)

**Cobertura do módulo `solicitacoes`**: medida com `coverage.py`,
começou em 90% (rodando só os testes do próprio app) / 96% (suíte
completa). Os buracos reais encontrados eram lógica de negócio de
verdade nunca exercitada, não frescor de métricas: criar um acompanhante
com dados completos, CPF de acompanhante inválido, acompanhante sem nome
obrigatório, a caixa "não sei a cidade de destino" limpando o campo, e
upload de exame de fato criando o `DocumentoAnexo`. Depois desses 5
testes novos, cobertura subiu para **97%** — acima do critério de
aceite de 80%.

**Auditoria de acessibilidade:**
- **Contraste WCAG AA**: escrita uma verificação automática
  (`core/tests.py::ContrasteWCAGTests`, fórmula oficial de luminância
  relativa do WCAG 2.x) contra os pares cor-de-texto/cor-de-fundo do
  design system — não uma checagem manual pontual, e sim um teste que
  quebra se alguém reintroduzir uma cor sem contraste suficiente.
  **Duas falhas reais encontradas e corrigidas**: `--cor-sucesso`
  (#1E8E3E, 4.21:1) e o `#7A5700` do "atenção" usados direto como cor de
  texto em badges/alertas/rótulo do stepper de rascunho salvo e do
  rótulo abaixo dos ícones de documento (`.icone-documento__rotulo`,
  que **herdava** a cor do ícone pai — um problema de cascata, não só de
  cor errada). As cores "cruas" só passam no limiar de 3:1 de
  ícones/componentes grandes; texto normal exige 4.5:1. Criados dois
  tokens novos (`--cor-sucesso-texto: #1A7A36`, `--cor-atencao-texto`,
  formalizando um `#7A5700` que já existia solto em 3 lugares) e trocado
  todo `color:` que usava a versão crua diretamente.
- **`aria-label` e navegação por teclado**: auditoria manual + busca
  automatizada por padrões de risco (`<div>` com `@click` sem `role`,
  `<button>`/`<a>` só com ícone sem `aria-label`, `outline: none` sem
  substituto visível de foco) não encontrou nenhuma ocorrência — o
  cuidado já vinha sendo aplicado desde fases anteriores (todo botão
  só-ícone deste projeto já nasce com `aria-label`; os dois lugares que
  suprimem o outline padrão sempre substituem por um indicador de foco
  alternativo visível).

**Teste de carga básico no upload de documentos**
(`solicitacoes/tests.py::CargaBasicaUploadTests`): 20 uploads
sequenciais reais contra a view, verificando que todos são persistidos
e que o tempo total não indica um problema óbvio de performance (limite
de 15s — rodou em ~1,5s). É o alcançável num ambiente de CI sem
infraestrutura de carga dedicada (k6/locust); não substitui um teste de
carga real com concorrência de verdade antes do piloto.
Aproveitado o mesmo caminho para descobrir que **não havia teste**
cobrindo o limite de tamanho de arquivo já existente (`UPLOAD_TAMANHO_MAXIMO_MB`,
10 MB por padrão) — adicionado.

- 13 novos testes (total 203).

## Fase 13 — Homologação e Piloto (23/07/2026)

**Limitação real de escopo, registrada com transparência:** teste de
usabilidade com pessoas reais e o piloto com uma secretaria de verdade
não são produzíveis dentro desta sessão — dependem de uma prefeitura e
cidadãos reais. O que é produzível, e foi entregue, são os materiais e a
massa de dados que tornam esse piloto executável assim que houver um
município disponível.

**Comando `seed_homologacao`** (`core/management/commands/`): popula um
ambiente de homologação vazio com dados fictícios mas realistas —
3 servidores da Secretaria (atendente/auditor/gestor), frota (veículo +
motorista + itinerário), 12 pacientes com nomes/CPFs fictícios (CPF com
dígito verificador válido, gerado por um algoritmo dentro do próprio
comando — não uma lista hardcoded), e 8 solicitações espalhadas por
**todos** os estágios principais do fluxo (rascunho, aguardando análise,
em análise, documentação pendente, aprovado, agendado, concluído,
negado) mais 2 viagens já programadas com passageiros. Recusa rodar se
`DEBUG=False` (nunca em produção) e é idempotente — rodar de novo não
duplica solicitações nem viagens já existentes.

**Roteiro de teste guiado** (`docs/roteiro-teste-homologacao.md`):
passo a passo não técnico para a equipe da Secretaria validar sozinha
triagem, decisão médica, agendamento, relatórios e a experiência do
cidadão — sem precisar de suporte técnico presencial, com uma seção
final de "o que anotar" para levar feedback à equipe técnica antes do
piloto real.

**Manual do Cidadão** e **Manual da Secretaria**
(`docs/manual-do-cidadao.md`, `docs/manual-da-secretaria.md`): guias de
uso completos, em linguagem simples, cobrindo cada tela e ação
disponível por perfil — no espírito pedido pelo manual ("mesmo espírito
do Manual do SIGAL"), adaptado ao que este sistema realmente tem hoje.

- 3 novos testes (total 206): comando recusa rodar fora de `DEBUG=True`,
  cria a massa de dados completa (12 pacientes, 8 solicitações, viagens,
  cobrindo os status concluído e negado), rodar duas vezes não duplica
  solicitações.

## Todas as 13 fases do manual concluídas

Com a Fase 13, todo o roteiro de 13 fases do
`manual_desenvolvimento_TFD.md` foi percorrido — da fundação do projeto
(Fase 0) até os materiais de homologação e piloto (Fase 13). Itens que
dependem de recursos externos não disponíveis nesta sessão (documento
LEDI APS real, credenciais de produção, uma secretaria/cidadãos reais
para o piloto) foram implementados como arquitetura completa e testável
com um ponto de configuração claro para quando esses recursos
existirem — nunca deixados como pendência silenciosa.

## Material comercial (23/07/2026) — fora do escopo do sistema

Pedido explícito do cliente, à parte das 13 fases: uma página de
apresentação comercial e um PDF institucional para a KS TEC vender o
TFD.Digital a outras prefeituras — sem conexão com nenhum município
real, só para fins comerciais. Vive em `comercial/`, deliberadamente
**fora do projeto Django**: nenhum arquivo ali importa `django`, lê
`settings` ou depende do banco — só HTML/CSS/JS estático e um script
Python isolado que usa `reportlab` (já dependência do projeto).

- **`comercial/index.html` + `style.css` + `script.js`**: landing page
  standalone (paleta azul/verde/amarelo, tipografia serifada
  institucional + sans humanista, reveal ao rolar, rede animada em
  canvas no hero) cobrindo características, benefícios para a gestão,
  fundamentação legal (obrigação do TFD no SUS, LGPD, acessibilidade) e
  formas de contratação (dispensa de licitação e inexigibilidade, Lei
  14.133/2021) — com aviso explícito de que a caracterização final cabe
  à assessoria jurídica do município. O botão "Ver demonstração" fica
  propositalmente com link em branco (`data-demo-link`, comentário
  `TODO (KS TEC)`), para a equipe comercial preencher depois.
- **`comercial/gerar_pdf_institucional.py`**: gera um PDF A4 de 3
  páginas com o mesmo conteúdo e paleta, logo da KS TEC no cabeçalho e
  rodapé de cada página.
- Publicada também como Artifact para pré-visualização imediata da
  página comercial.
