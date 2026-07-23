# Plano — Agendamento de Viagens, Motoristas e Veículos (Secretaria)

Este plano substitui a modelagem simplificada de `Viagem` criada no
Interlúdio 3 (1 viagem = 1 paciente) por um modelo real de **viagem
programada com vagas**, conforme pedido do cliente: um veículo + motorista
saem numa data/horário levando **vários** pacientes, com vagas contadas a
partir da capacidade do veículo.

Também traz para agora uma fatia relevante da Fase 6 completa do manual
(tela de agendamento do atendente, conclusão automática de viagens) —
maior do que os "adiantamentos" anteriores, registrado como tal.

---

## A. Ajustes rápidos

1. **Header:** remove o nome do município abaixo da logo do sistema (fica
   só brasão | logo).
2. **`nome_programa` deixa de ser editável** — some do formulário do
   Painel do Desenvolvedor e do admin do Django. O valor continua fixo em
   "TFD Digital" (default do campo), só não pode mais ser alterado por
   ninguém pela interface.
3. **Logo do sistema alterável pelo Dev:** novo campo
   `ConfiguracaoInstitucional.logo_sistema` (ImageField, só no formulário
   completo/Admin DEV). Header usa `<img>` com esse arquivo quando
   presente; na ausência, cai no SVG inline atual (fallback).
4. **Dev acessa tudo:** `core/mixins.py::RoleRequiredMixin` ganha bypass
   automático para `request.user.is_superuser` — nenhuma tela de perfil
   nenhuma (paciente ou secretaria) fica bloqueada para o Admin DEV.

---

## B. Novo modelo de dados (app `agenda`)

Substitui o `Viagem` do Interlúdio 3 (que já não atende ao pedido: lá,
1 viagem = 1 paciente; agora precisa ser 1 viagem = N passageiros com
vagas contadas).

- **`Motorista`** (novo): nome, telefone, CNH (opcional), ativo.
- **`Veiculo`** (ajustado): remove `motorista_padrao` — motorista não é
  fixo por veículo (pode dirigir o ônibus numa viagem e um carro de
  passeio na mesma tarde, em outra).
- **`ViagemProgramada`** (novo, substitui o `Viagem` anterior): veículo,
  motorista, data, horário de saída, local de embarque, status
  (Agendada/Realizada/Cancelada), criado por, criado em.
  `vagas_disponiveis` é uma propriedade calculada:
  `veiculo.capacidade - passageiros.count()` — nunca um campo solto que
  possa dessincronizar.
- **`PassageiroViagem`** (novo, substitui a antiga ligação 1:1
  paciente↔viagem): pertence a uma `ViagemProgramada`; pode vir de uma
  `SolicitacaoTFD` aprovada (campo `solicitacao`, único — evita dois
  assentos para o mesmo pedido) **ou** ser um cadastro manual da
  Secretaria (`nome_manual` + `cpf_manual`, sem conta ainda no sistema).
  Quando existe uma `Paciente` correspondente (por CPF), o campo
  `paciente` é preenchido — na hora, se já existir conta, ou depois,
  automaticamente, quando a pessoa criar a conta.

**Migração:** o `Viagem` antigo é removido (só existiam dados de teste).
KPIs do painel do paciente (viagens realizadas / próximo TFD confirmado)
passam a consultar `PassageiroViagem` + `ViagemProgramada`.

---

## C. Vínculo automático por CPF

`agenda/services.py::vincular_passageiro_por_cpf(cpf, paciente)` — ao
criar uma conta nova (`OnboardingForm.identificar_ou_criar`, fluxo
"Começar"), verifica se existe algum `PassageiroViagem` com aquele CPF
ainda sem `paciente` vinculado, e associa. Cobre exatamente o pedido:
"quando a pessoa criar a conta no TFD Digital, o CPF já seja associado a
essa viagem."

Ao cadastrar manualmente um passageiro pelo CPF, a Secretaria também
verifica na hora se já existe uma conta com aquele CPF e vincula direto,
sem esperar um cadastro futuro.

---

## D. Telas novas (Secretaria — perfis internos)

1. **Cadastro de veículos** (`/secretaria/veiculos/`) — lista + formulário
   (criar/editar), com selo de vagas totais.
2. **Cadastro de motoristas** (`/secretaria/motoristas/`) — lista + formulário.
3. **Calendário de viagens** (`/secretaria/calendario/?mes=AAAA-MM`) —
   grade mensal server-rendered (sem biblioteca JS de calendário, mantendo
   a filosofia leve do projeto), navegação mês anterior/próximo, cada dia
   mostra as viagens já criadas (horário + veículo) e um atalho "+ Nova
   viagem" que abre o formulário já com a data preenchida.
4. **Criar/editar viagem programada** — veículo, motorista, data, horário,
   local de embarque.
5. **Detalhe da viagem programada** — vagas ocupadas/totais (visual tipo
   "6/8 vagas"), lista de passageiros, botão **"+ Adicionar passageiro"**
   com duas opções na mesma tela: escolher uma solicitação **aprovada**
   ainda sem viagem (dispara `services.agendar(...)`, notifica o paciente),
   ou cadastrar manualmente nome+CPF (alguém que foi à Secretaria
   pessoalmente). Bloqueia adicionar se não houver vaga. Botão de remover
   passageiro (libera a vaga).
6. **Manifesto em PDF** — reescrito para a `ViagemProgramada` (veículo,
   motorista, data/horário, lista de passageiros).

---

## E. Conclusão automática no dia seguinte

`agenda/services.py::concluir_viagens_vencidas()` — toda `ViagemProgramada`
com `data` anterior a hoje e status "Agendada" vira "Realizada"; toda
`SolicitacaoTFD` vinculada que ainda estava "Agendado" recebe
`solicitacoes.services.concluir(...)` (já existe desde a Fase 3).

Exposta de duas formas:
- **Comando de management** (`python manage.py concluir_viagens_vencidas`)
  — testável diretamente, e é o que os testes automatizados exercitam.
- **Tarefa Celery + Celery Beat** (`agenda/tasks.py`, agendada via
  `CELERY_BEAT_SCHEDULE` para rodar de madrugada) — é o mecanismo de
  produção de verdade, mas depende de um processo `celery beat` rodando
  (adicionado ao `docker-compose.yml`); neste ambiente de desenvolvimento
  sem Docker, não executa sozinho — por isso o comando de management
  existe como caminho testável e operável manualmente se precisar.

---

## Fora do escopo desta rodada

- Lembretes D-1 por notificação/push (esses exigem o Celery Beat rodando
  de fato em produção — a infraestrutura fica pronta aqui, mas o *conteúdo*
  do lembrete em si é Fase 6 completa).
- Edição/cancelamento de uma viagem já criada com passageiros (dá para
  fazer pelo Django Admin nesta rodada).

---

## Ordem de execução

1. Ajustes rápidos (A)
2. Modelos novos + migração (B)
3. Vínculo por CPF (C)
4. Cadastro de veículos e motoristas (D.1, D.2)
5. Calendário + criar viagem (D.3, D.4)
6. Detalhe da viagem + adicionar/remover passageiro (D.5)
7. Manifesto PDF reescrito (D.6)
8. Conclusão automática (E) + KPIs do painel do paciente atualizados
9. Testes de tudo + `DESENVOLVIMENTO.md` (continua a numeração) + commit
