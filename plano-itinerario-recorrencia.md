# Plano — Itinerário, PDF Consolidado e Viagens/Passageiros Recorrentes

## A. Itinerário

**Novo modelo `Itinerario`** (app `agenda`) — rota nomeada e reaproveitável:
- `nome` (ex.: "Itinerário 1 — Hospital Regional")
- `ponto_partida_padrao`
- `paradas_padrao` (texto, uma parada por linha)
- `ativo`

**`ViagemProgramada` ganha:**
- `itinerario` (FK opcional — ao escolher um, pré-preenche partida/paradas,
  mas continuam **editáveis nesta viagem específica**, "preenchidos no ato");
- `paradas` (texto, uma por linha — específico desta viagem);
- `previsao_retorno` (horário).

`local_embarque` (já existe) segue sendo o ponto de partida da viagem.

**PDF consolidado:** `agenda/relatorio.py::gerar_manifesto_pdf` ganha uma
seção "Itinerário" (partida, paradas, horário de início, previsão de
retorno) antes da lista de passageiros — motorista, veículo, vagas
totais/preenchidas e passageiros já estão no PDF atual.

**Compartilhado com o cidadão:** o bloco "próxima viagem" do painel do
paciente passa a mostrar paradas e previsão de retorno, não só
data/horário/local. Toda vez que uma viagem ganha ou tem o itinerário
alterado, os passageiros vinculados a uma `Paciente` recebem notificação
(in-app + push, via `notificacoes.services.notificar`, já existente).

---

## B. Paciente recorrente (recorrência ligada a uma série)

Cidadãos que viajam toda semana para tratamento são vinculados a uma
**série de viagem recorrente** (seção C), não a um dia da semana solto —
evita ambiguidade quando há mais de uma viagem no mesmo dia da semana
para destinos diferentes.

**Novo modelo `RecorrenciaTransporte`:**
- `paciente` (FK)
- `serie` (FK para `SerieViagemRecorrente`)
- `ativo`
- `criado_em`, `criado_por`

Toda vez que uma nova ocorrência da série é gerada, todo paciente com
recorrência ativa naquela série é automaticamente adicionado como
passageiro (respeitando vagas — se lotado, fica de fora e a Secretaria é
avisada na tela da viagem).

---

## C. Série de viagem recorrente ("itinerário 1, 2, 3...")

**Novo modelo `SerieViagemRecorrente`:**
- `nome` (rótulo definido pela Secretaria, ex.: "Terças — Hospital Regional")
- `itinerario` (FK opcional)
- `veiculo`, `motorista` (padrões da série — não engessados, ver adiante)
- `dia_semana`, `horario_saida`, `local_embarque`, `previsao_retorno`
- `data_inicio`, `data_fim` (opcional — sem fim, repete indefinidamente)
- `ativo`

**Geração de ocorrências:** `agenda/services.py::gerar_ocorrencias_recorrentes()`
— para cada série ativa, garante que exista uma `ViagemProgramada` (com
`serie` apontando para ela) nas próximas semanas (janela de 8 semanas),
uma por data correspondente ao dia da semana da série. Idempotente: nunca
duplica uma ocorrência que já existe para aquela data. Ao criar cada
ocorrência nova, adiciona automaticamente os pacientes com recorrência
ativa naquela série (item B). Exposta como comando de management
(testável) e tarefa Celery Beat (mesmo padrão de `concluir_viagens_vencidas`).

**`ViagemProgramada` ganha:**
- `serie` (FK opcional — nula para viagens avulsas, criadas como hoje);
- `personalizada` (booleano, default falso) — marcado automaticamente
  quando alguém edita uma ocorrência individual diretamente (fora do
  fluxo "aplicar a todas"), sinalizando que aquele dia não deve ser
  sobrescrito por uma propagação futura da série.

**Semântica de edição ("não engessado"):**
- Editar uma ocorrência específica (uma `ViagemProgramada` já gerada) —
  trocar veículo/motorista/horário só daquele dia — é uma edição comum
  nessa linha; pela própria natureza do modelo, isso **nunca** afeta as
  demais ocorrências (cada uma é uma linha independente). Ao salvar por
  esse caminho, `personalizada` vira `True`.
- Editar a **série** (`SerieViagemRecorrente`) atualiza os valores-padrão
  usados para gerar ocorrências **futuras ainda não criadas** — não mexe
  em nada já existente, automaticamente.
- Ação explícita **"Aplicar a todas as viagens futuras desta série"** —
  disponível na tela de edição da série — sobrescreve veículo, motorista,
  horário e local de **todas as ocorrências futuras já geradas** (`data
  >= hoje`) que **não** estejam marcadas `personalizada=True` (respeita
  trocas pontuais já feitas de propósito). É a via explícita de
  "propagar e afetar as outras".

---

## Fora do escopo desta rodada

- Edição em massa por intervalo de datas arbitrário (só "todas as futuras").
- Geração de PDF por série inteira (histórico consolidado) — o manifesto
  continua por viagem individual.

---

## Ordem de execução

1. Modelo `Itinerario` + campos de itinerário em `ViagemProgramada` + migração
2. PDF consolidado com seção de itinerário
3. Painel do paciente exibindo itinerário + notificação ao definir/editar
4. Modelo `SerieViagemRecorrente` + `RecorrenciaTransporte` + `ViagemProgramada.serie`/`personalizada` + migração
5. Geração de ocorrências (serviço + comando + Celery Beat) com auto-adição de recorrentes
6. Telas: criar/editar série, listar séries, "aplicar a todas as futuras", cadastrar recorrência de paciente numa série
7. Testes de tudo + `DESENVOLVIMENTO.md` (Interlúdio 5) + commit
