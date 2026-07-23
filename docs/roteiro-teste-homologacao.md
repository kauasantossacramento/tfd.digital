# Roteiro de teste guiado — Homologação do TFD.Digital

Para servidores da Secretaria testarem o sistema sozinhos, sem suporte
técnico presencial, antes do piloto real (Fase 13 do manual de
desenvolvimento). Não exige conhecimento técnico — só seguir os passos.

## Antes de começar

1. Peça para a equipe técnica rodar, uma única vez, num ambiente de
   homologação (nunca em produção):
   ```
   python manage.py seed_homologacao
   ```
2. Isso cria usuários de teste prontos:

   | Perfil | Usuário | Senha |
   |---|---|---|
   | Atendente | `atendente_homolog` | `Homolog!2026` |
   | Auditor (médico) | `auditor_homolog` | `Homolog!2026` |
   | Gestor | `gestor_homolog` | `Homolog!2026` |

3. Também cria 12 pacientes fictícios com solicitações já em vários
   pontos do processo (aguardando análise, em análise, documentação
   pendente, aprovado, agendado, concluído, negado, e um rascunho) —
   assim dá para testar cada etapa sem precisar criar tudo do zero.

## Parte 1 — Triagem (perfil Atendente)

1. Entre com `atendente_homolog`.
2. Você deve cair direto no **Painel da Secretaria**, com números nos
   quadros do topo (KPIs). Confira se os números batem com o que você
   espera (solicitações pendentes, cadastros no sistema).
3. Abra **Fila de Trabalho**. Deve aparecer uma lista de solicitações.
4. Clique numa solicitação "Aguardando análise". Leia o laudo anexado.
   Clique em **Iniciar Análise** — o status muda para "Em análise".
5. Numa solicitação "Em análise", teste **Solicitar Documentação**:
   escreva um motivo e confirme. O paciente (se você entrar com a conta
   dele) deve ver esse recado explicado em português simples, não em
   código técnico.
6. **Ponto de atenção:** como Atendente, você **não deve conseguir**
   aprovar nem negar um pedido — esses botões não devem aparecer para
   você. Se aparecerem, avise a equipe técnica.

## Parte 2 — Decisão médica (perfil Auditor)

1. Saia e entre com `auditor_homolog`.
2. Abra uma solicitação "Em análise" (o auditor já pode decidir aqui,
   não precisa passar de novo pelo atendente).
3. Teste **Aprovar** numa solicitação — o status vira "Aprovado".
4. Teste **Negar** noutra, com um motivo obrigatório. Tente negar sem
   escrever o motivo — o sistema deve bloquear e pedir para preencher.

## Parte 3 — Agendamento de viagem (perfil Gestor ou Atendente)

1. Entre com `gestor_homolog` (ou `atendente_homolog` — ambos agendam).
2. Abra **Calendário de Viagens** — deve aparecer pelo menos uma viagem
   já programada (do seed) num dia próximo.
3. Clique em **Nova Viagem** e siga o assistente passo a passo (veículo
   → motorista → itinerário → data/horário → revisão). Se não houver
   veículo ou motorista cadastrado, o próprio formulário deixa cadastrar
   ali mesmo, sem precisar sair da tela.
4. Depois de criar, adicione um passageiro à viagem — pode ser por uma
   solicitação já aprovada, ou digitando o CPF de alguém que ainda não
   tem solicitação no sistema.
5. Gere o **manifesto em PDF** da viagem — confira se aparece a lista de
   passageiros, o itinerário (partida, paradas, previsão de retorno) e
   os dados do veículo/motorista.

## Parte 4 — Widget de Relatórios (perfil Gestor)

1. No Painel da Secretaria, clique no widget **Relatórios**.
2. Gere um relatório de "Viagens programadas" do mês atual — deve abrir
   um PDF numa nova aba.
3. Gere um relatório de "Solicitações de TFD" do mês atual.

## Parte 5 — Experiência do cidadão (perfil Paciente)

1. Saia de todas as contas. Acesse a tela inicial do sistema.
2. Clique em "Começar" e crie uma conta nova com um CPF fictício válido
   (ex.: gerado pela equipe técnica, ou use `52998224725` se ainda não
   tiver conta associada).
3. Complete o cadastro (dados pessoais, endereço, Cartão SUS, documentos).
4. Solicite um TFD: escolha a especialidade, envie um laudo (qualquer
   PDF ou foto de teste), veja se as etapas seguintes (exames,
   acompanhante) fazem sentido.
5. Acompanhe o status do pedido no painel — confira se o texto explica a
   situação em linguagem simples, sem termos técnicos.
6. Se o assistente de voz estiver ativado, teste o botão "Ouvir esta
   página" e o microfone do chat.

## O que anotar durante o teste

Para cada parte, anote:
- **Funcionou como esperado?** (sim/não)
- **Alguma tela confusa ou com termo difícil de entender?**
- **Algum botão no lugar errado, ou faltando?**
- **Quanto tempo levou** para completar a tarefa (ajuda a calibrar o
  treinamento da equipe real).

Leve essas anotações para a equipe técnica antes do piloto com
cidadãos de verdade — pequenos ajustes de texto e fluxo, encontrados
aqui, custam muito menos para corrigir do que depois do piloto.
