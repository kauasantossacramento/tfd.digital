# Manual da Secretaria — TFD.Digital

Guia de uso do sistema para a equipe da Secretaria Municipal de Saúde:
atendentes, auditores médicos, gestores e o administrador técnico
(Admin DEV, da KS TEC).

## Perfis e o que cada um pode fazer

| Perfil | Pode fazer |
|---|---|
| **Atendente** | Triar solicitações, pedir documentação, agendar viagens, cadastrar veículos/motoristas/itinerários |
| **Auditor** (médico) | Tudo do Atendente + aprovar ou negar solicitações |
| **Gestor** | Tudo do Auditor + editar a capa da home, ver relatórios |
| **Admin DEV** (KS TEC) | Acesso total, inclusive identidade visual completa e integrações técnicas |

## 1. Painel central

Ao entrar, você cai direto no **Painel da Secretaria**: um resumo com
os números do momento (solicitações pendentes, cadastros, viagens do
mês) e atalhos para cada área — não precisa decorar URLs nem menus
escondidos.

## 2. Fila de Trabalho (triagem e decisão)

1. Abra pela KPI de "pendentes" ou pelo widget "Fila de Trabalho".
2. Cada solicitação mostra protocolo, paciente, status e tempo na fila.
3. Abra uma solicitação para ver o laudo, exames e dados do paciente.
4. Ações possíveis, dependendo do seu perfil:
   - **Iniciar Análise** (tira da fila de espera);
   - **Solicitar Documentação** (pede algo faltando, com motivo obrigatório);
   - **Aprovar** / **Negar** (só Auditor e Gestor; negar exige motivo).
5. A tela de **"Pendentes de Análise"** é um atalho mais rápido: lista
   compacta com um resumo em modal, para decidir se vale abrir a
   análise completa.

## 3. Agendamento de viagens

### Veículos e motoristas
Cadastre em **Veículos** (placa, modelo, capacidade) e **Motoristas**
(nome, telefone, CNH). Motorista não é fixo por veículo — você escolhe
qual motorista vai em qual viagem, na hora de criar.

### Itinerários
Rotas salvas e reaproveitáveis (**Itinerários**): ponto de partida,
paradas, nome. Ao criar uma viagem, escolher um itinerário já preenche
partida e paradas — você ainda pode ajustar.

### Criando uma viagem
No **Calendário de Viagens**, clique em "Nova Viagem" e siga o
assistente: veículo → motorista → itinerário → data/horário → revisão.
Se não houver veículo ou motorista ainda, o próprio formulário deixa
cadastrar ali mesmo.

### Adicionando passageiros
Na tela da viagem, adicione passageiros de duas formas:
- A partir de uma **solicitação já aprovada** (mais comum);
- **Manualmente**, digitando CPF/nome de alguém que veio direto ao
  balcão — se essa pessoa já tiver conta no sistema, ela é avisada na
  hora; se ainda não tiver, o vínculo acontece sozinho quando ela criar
  a conta.

O número de vagas é sempre calculado pela capacidade do veículo — o
sistema nunca deixa passar do limite.

### Viagens recorrentes
Para pacientes que precisam viajar toda semana (ex.: hemodiálise),
cadastre uma **Série Recorrente** (dia da semana, veículo, motorista,
horário) em vez de criar viagem por viagem. Vincule o paciente à série
em "Viagens Recorrentes" — ele entra automaticamente em cada nova
ocorrência gerada, respeitando as vagas.

Editar uma ocorrência específica não afeta as outras da série. Para
mudar todas as futuras de uma vez (ex.: trocar o veículo da série
inteira), use "Aplicar às futuras" — isso não sobrescreve ocorrências
que já foram editadas individualmente.

### Manifesto em PDF
Em qualquer viagem, gere o manifesto: lista de passageiros, veículo,
motorista, itinerário completo. Pronto para imprimir ou levar no
celular do motorista.

## 4. Relatórios

No widget "Relatórios" do painel central, gere em PDF:
- **Viagens programadas** num período (data, veículo, motorista, status,
  ocupação);
- **Solicitações de TFD** num período (protocolo, paciente,
  especialidade, status).

## 5. Painel do Desenvolvedor (Admin DEV)

Exclusivo do administrador técnico (KS TEC):
- Identidade visual completa: cores, logos, banner da home, textos,
  telefone da secretaria, distância mínima para elegibilidade;
- Prévia em tempo real das cores/logos antes de salvar;
- Toda alteração fica registrada (quem mudou o quê e quando);
- Painel de saúde da integração com o e-SUS (quantos envios tiveram
  sucesso, estão pendentes ou falharam).

Gestores editam só a **capa da home** (banner, título, texto de ajuda),
a partir de um widget no próprio painel da Secretaria — não precisam
acessar a área exclusiva do Admin DEV para isso.

## 6. LGPD — dados de um paciente

- O próprio paciente pode baixar todos os seus dados a qualquer
  momento, em "Meus Dados" — não precisa passar pela Secretaria.
- Se um paciente pedir para apagar/anonimizar seus dados (direito
  garantido pela LGPD), isso é feito pela equipe técnica com o comando
  `anonimizar_paciente <usuário>` — embaralha nome, CPF, CNS, RG e
  contato, mas preserva o histórico de solicitações (sem identificar a
  pessoa), para manter as obrigações de guarda de registro em saúde e
  as estatísticas de gestão. É irreversível.

## 7. Dúvidas do dia a dia

Use o assistente de chat (ícone flutuante) — ele responde perguntas
sobre como usar o sistema. Para dúvidas que fogem do escopo do sistema
(mérito de um caso específico, por exemplo), ele direciona para um
colega humano, nunca inventa uma resposta.
