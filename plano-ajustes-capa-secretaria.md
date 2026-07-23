# Plano de Ajustes — Capa, Identidade, Painel Dev e Veículos/Viagens

Documento de planejamento desta rodada de mudanças, conforme pedido do
cliente em 22/07/2026. Depois de aprovado (execução segue este arquivo),
cada item concluído é registrado no `DESENVOLVIMENTO.md`, continuando a
numeração de onde parou ("Interlúdio 3").

---

## 1. Botão "Acessar minha conta" → tela de login tradicional

**Hoje:** o card "Consultar minha solicitação" (rótulo "Acessar minha conta")
na home aponta para `/comecar/` (fluxo unificado de identificação).

**Mudança:** esse botão específico passa a apontar direto para `/entrar/`
(tela de login CPF+senha). Continua fazendo sentido: quem já tem conta e
só quer entrar não precisa passar pela etapa de identificação por CPF de
novo — isso é para quem ainda não sabe se tem conta. O card "Solicitar
Tratamento Fora de Domicílio" continua indo para `/comecar/` (é o ponto de
entrada para quem talvez ainda não tenha conta).

**Arquivos:** `templates/home.html`.

---

## 2. Fundo com foto (login/cadastro) + capa institucional editável

**Mudança de modelo:** `ConfiguracaoInstitucional` ganha um campo novo
`titulo_capa` (CharField, texto do H1 da home — hoje é fixo no template).
O campo `banner_capa` (ImageField) já existe desde a Fase 0 mas nunca foi
de fato usado — passa a ser renderizado como imagem de fundo:
- no hero da home (atrás do gradiente atual, com overlay escuro para
  manter contraste do texto branco);
- nas telas de login (`entrar.html`) e do fluxo "Começar"/cadastro
  (`comecar.html`), como pano de fundo da seção, com o cartão central
  continuando sólido/legível por cima.

Sem `banner_capa` configurado, tudo continua exatamente como está hoje
(gradiente sólido) — zero regressão para quem não configurar nada.

**Arquivos:** `tenant_config/models.py` (migration), `static/css/base.css`
(classe `.tela-com-fundo`), `templates/home.html`, `templates/accounts/entrar.html`,
`templates/accounts/comecar.html`.

---

## 3. Painel do Desenvolvedor (Admin DEV) + edição de capa pela Secretaria

**Novo:** `tenant_config/views.py::PainelInstitucionalView` — formulário de
edição de `ConfiguracaoInstitucional`.
- **ADMIN_DEV / superuser:** veem e editam tudo (cores, logos, brasão,
  banner, textos, telefone, distância mínima, assistente de voz).
- **GESTOR:** vê e edita só o conjunto "capa" (banner_capa, titulo_capa,
  texto_ajuda_home) — é quem, na prática, cuida do conteúdo institucional
  no dia a dia da Secretaria. Isso é uma extensão pontual da RBAC da seção
  5 do manual (lá, só Admin DEV edita identidade visual) — registrada como
  desvio deliberado a pedido do cliente.
- Toda alteração fica auditada (`auditoria.LogAcesso`), conforme já previsto
  para a Fase 8.

**Redirecionamento:** `_destino_pos_login` passa a mandar todo usuário com
`is_superuser=True` ou `tipo_perfil=ADMIN_DEV` direto para esse painel ao
entrar no sistema — nunca cai na home pública.

**Arquivos:** `tenant_config/views.py`, `tenant_config/forms.py` (novo),
`tenant_config/urls.py` (novo), `templates/tenant_config/painel_institucional.html`
(novo), `accounts/views.py` (`_destino_pos_login`), link de acesso na fila
da Secretaria para o Gestor.

---

## 4. Aviso de rascunho salvo — visual mais moderno

**Hoje:** `.stepper__rascunho` é um parágrafo de texto solto, verde, sem
nenhum contorno.

**Mudança:** vira um banner (retângulo arredondado, fundo suave na cor de
sucesso, ícone de check à esquerda), consistente com o restante do sistema
de alertas (`.alerta`) mas com identidade própria de "confirmação discreta".

**Arquivos:** `static/css/base.css`, `templates/components/stepper.html`.

---

## 5. Logo do sistema no header (em vez do nome em texto)

**Hoje:** o header mostra `{{ config.nome_programa }}` como texto puro.

**Mudança:** um logotipo próprio do produto TFD.Digital (fixo, igual em
todos os municípios — não é o brasão da prefeitura, que continua vindo de
`config.brasao`) substitui o texto. Como ainda não existe uma peça de
marca definitiva (seção 3.13 do manual planeja isso com mais calma), este
plano cria um logotipo simples e limpo (ícone + "TFD Digital") como
`static/img/logo-tfd-digital.svg`, herdando `currentColor`/cor primária,
para ser substituído por uma peça definitiva de design no futuro sem
precisar mexer em código (só trocar o arquivo).

**Arquivos:** `static/img/logo-tfd-digital.svg` (novo), `templates/base.html`.

---

## 6. Espaçamento e divisor entre brasão do município e logo do sistema

**Mudança:** aumenta o espaçamento entre o brasão (`config.brasao`) e o
logo do sistema no header, com um separador visual "|" entre os dois.

**Arquivos:** `templates/base.html`, `static/css/base.css`.

---

## 7. Botão "Instalar" some do header

**Hoje:** o botão de instalar aparece tanto no hero da home quanto,
discretamente, no header global (`base.html`) em toda tela.

**Mudança:** remove o botão do header global — a home já tem a chamada
principal, e isso evita duplicar o mesmo CTA em todas as páginas. O botão
discreto dentro do **painel do paciente** (`painel_paciente.html`) continua
existindo (é um contexto diferente: usuário já logado, pode não ter visto
a home recentemente). A regra de "não aparecer se já instalado" já existe
e não muda.

**Arquivos:** `templates/base.html`.

---

## 8. Texto do KPI "próximo TFD"

**Hoje:** mostra um traço "—" solto e o texto "Nenhum TFD confirmado no
momento".

**Mudança:** remove o "—"; texto passa a ser "Nenhum TFD confirmado para
você neste momento."

**Arquivos:** `templates/dashboard/painel_paciente.html`.

---

## 9. Secretaria: veículos, alocação de passageiros, relatório em PDF e histórico

Extensão do que já foi adiantado da Fase 6 (model `Viagem`). Pedido do
cliente: organizar quem vai em cada veículo cadastrado, emitir PDF da lista
de passageiros de uma viagem, e ver o histórico de viagens.

**Modelo novo — `Veiculo` (app `agenda`):** placa, modelo, capacidade,
motorista padrão (opcional), ativo.

**Mudança de modelo — `Viagem.veiculo`:** hoje é texto livre; passa a ser
uma ForeignKey para `Veiculo` (nullable, `on_delete=SET_NULL`). Isso é o
que permite agrupar várias `Viagem` (uma por paciente) sob o mesmo veículo
e data — não precisa de um modelo novo de "corrida", a própria combinação
`veiculo + data_viagem` já identifica "quem vai em qual carro, em que dia".

**Telas novas (Secretaria, perfis internos):**
- **Viagens por veículo:** escolhe veículo + data, vê a lista de pacientes
  alocados naquele veículo naquele dia (nome, protocolo, telefone,
  necessita acompanhante).
- **Emitir PDF:** nessa mesma tela, botão que gera um manifesto de
  passageiros em PDF (via `reportlab`, dependência nova) — veículo, placa,
  motorista, data/horário, e a lista de passageiros.
- **Histórico de viagens:** lista de viagens passadas/realizadas,
  filtrável por veículo ou por paciente.

**Fora do escopo desta rodada (fica para a Fase 6 completa):** tela de
"criar/agendar uma viagem" para o atendente (associar solicitação aprovada
a um veículo/data pela primeira vez) — por ora isso é feito pelo Django
Admin (já registrado), que é suficiente para operar o recurso pedido aqui.
Lembretes automáticos (D-1) continuam dependendo do Celery Beat, também
Fase 6.

**Arquivos:** `agenda/models.py` (Veiculo + FK), `agenda/migrations/`,
`agenda/admin.py`, `agenda/relatorio.py` (novo, geração de PDF),
`dashboard/views_secretaria.py` (novas views), `dashboard/urls.py`,
templates novos em `templates/dashboard/`, `requirements.txt` (+reportlab).

---

## Ordem de execução

1. Modelo `ConfiguracaoInstitucional` (titulo_capa) + fundo com foto (itens 2)
2. Painel do Desenvolvedor + redirecionamento (item 3)
3. Ajustes visuais rápidos: rascunho (4), logo do sistema (5), espaçamento (6),
   botão instalar (7), texto do KPI (8), botão "acessar minha conta" (1)
4. Veículos, alocação, PDF e histórico (item 9)
5. Testes de tudo + atualização do `DESENVOLVIMENTO.md` (Interlúdio 3) + commit
