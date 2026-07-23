# Plano — Dashboard da Secretaria, Wizard de Viagem e Correções de UX

## 1. Dashboard da Secretaria (nova tela hub em `/secretaria/`)

Hoje `/secretaria/` é a própria fila de trabalho (tabela de solicitações).
Vira um **painel centralizador**: KPIs + widgets que abrem cada área de
gestão. A fila muda para `/secretaria/fila/` (mesma view, só a URL).

**KPIs (definição para este sistema):**
- Solicitações pendentes (AGUARDANDO_ANALISE + EM_ANALISE +
  DOCUMENTACAO_PENDENTE) — clicável, abre a tela de pendentes (item 5).
- Solicitações recebidas no mês.
- Cadastros de pacientes no sistema (total com cadastro completo).
- Viagens programadas no mês.

**Widgets de navegação:** Fila de Trabalho, Calendário de Viagens,
Viagens Recorrentes, Itinerários, Veículos, Motoristas — cards clicáveis,
mesmo padrão visual dos widgets do painel do paciente.

**Editar capa da home vira modal** (não mais link para `/painel-dev/`,
que é exclusivo do Admin DEV): widget no dashboard, visível só para
Gestor/superuser, abre um modal com o formulário reduzido (banner,
título, texto de ajuda) — reaproveita `PainelInstitucionalView` (mesma
validação/permissão), só muda o parâmetro de retorno (`next`) para voltar
ao dashboard da Secretaria em vez de `/painel-dev/`.

`_destino_pos_login` passa a mandar ATENDENTE/AUDITOR/GESTOR para esse
dashboard, não mais direto para a fila.

## 2. Correção visual — Veículos e Motoristas

As telas atuais usam estilo inline improvisado (`style="display:flex..."`)
que desalinha em telas menores. Reescritas com classes dedicadas
(`.formulario-linha`, grid responsivo), consistentes com o resto do
sistema.

## 3. Wizard de criação de viagem

Reconstruído como um assistente de passos (Alpine.js, tudo num formulário
só — sem round-trip de servidor por etapa, já que são poucos campos):
1. **Veículo** — escolhe existente ou "+ Cadastrar novo veículo" (campos
   inline aparecem sem sair da tela); se não houver nenhum cadastrado, o
   passo já abre no modo de cadastro.
2. **Motorista** — mesmo padrão.
3. **Itinerário e paradas** — escolher um itinerário salvo preenche
   partida/paradas automaticamente (dados já carregados na página, sem
   nova requisição); paradas continuam editáveis. Deixar "Nenhum" mantém
   os campos livres. Resolve a redundância apontada: itinerário e paradas
   não são perguntados como coisas separadas — o itinerário É a
   descrição das paradas.
4. **Data, horário, previsão de retorno.**
5. **Revisão e criar.**

Back-end: `CriarViagemProgramadaView.post` passa a aceitar, opcionalmente,
`novo_veiculo_placa`/`novo_veiculo_modelo`/`novo_veiculo_capacidade` e
`novo_motorista_nome`/`novo_motorista_telefone` — cria o cadastro antes de
criar a viagem, na mesma submissão.

## 4. Solicitações pendentes com modal de análise rápida

Nova tela (`/secretaria/pendentes/`) — lista compacta das solicitações
pendentes (mesmos status do KPI). Cada linha abre um **modal** (Alpine)
com o resumo necessário para decidir rapidamente (paciente, especialidade,
tempo em fila, link para o laudo) e um atalho para a tela de análise
completa quando for necessário agir de verdade (aprovar/negar já exigem a
tela cheia, com todos os controles — o modal é só para triagem visual
rápida, não substitui as ações).

## Fora do escopo desta rodada

- Analytics/gráficos (Chart.js) — fica para quando o dashboard gerencial
  completo (seção 3.8 do manual) for priorizado.

## Ordem de execução

1. Corrigir CSS de veículos/motoristas
2. Dashboard da Secretaria (KPIs + widgets) + mover fila para `/secretaria/fila/`
3. Modal de editar capa (reaproveitando PainelInstitucionalView)
4. Wizard de criação de viagem (com cadastro inline de veículo/motorista e itinerário auto-preenchendo paradas)
5. Tela de pendentes + modal de análise rápida
6. Testes + DESENVOLVIMENTO.md + commit
