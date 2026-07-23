# Checklist de Segurança — OWASP Top 10 (2021)

Revisão manual aplicada ao código do TFD.Digital na Fase 9 do manual de
desenvolvimento. Não substitui um pentest profissional externo antes da
homologação com a primeira prefeitura (Fase 13) — é a varredura de base
esperada de qualquer sistema antes de chegar lá.

## A01 — Quebra de Controle de Acesso

**Mitigado.** RBAC centralizado em `core/mixins.py::RoleRequiredMixin`
(`perfis_permitidos` por view) — todas as telas da Secretaria, do Painel
Dev e do painel do paciente checam o perfil antes de renderizar, com
bypass explícito só para `is_superuser`/`ADMIN_DEV`. Testado
extensivamente: cada app tem casos "paciente não acessa X" / "atendente
não vê botão Y" (ex.: `dashboard/tests_secretaria.py`,
`dashboard/tests_dashboard_secretaria.py`). `ConfiguracaoInstitucionalForm`
restringe campos editáveis por perfil mesmo contra POST forjado
(`test_gestor_nao_altera_campos_fora_do_form_mesmo_forcando_post`).

## A02 — Falhas Criptográficas

**Mitigado nesta fase.** CPF/CNS/RG cifrados em repouso
(`core/encrypted_fields.py`, Fernet/AES-128-CBC+HMAC) — um dump direto do
banco não expõe esses campos em texto plano (testado em
`core/tests.py::CriptografiaEmRepousoTests`). Senhas via hash do Django
(PBKDF2, nunca texto plano). HTTPS forçado em produção
(`SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` em
`config/settings/prod.py`). Chave de criptografia (`FIELD_ENCRYPTION_KEY`)
e `SECRET_KEY` vêm do ambiente, nunca hardcoded em produção.

**Pendência conhecida:** `PassageiroViagem.cpf_manual` (CPF de cadastro
manual, antes de a pessoa ter conta) permanece em texto plano — é um
dado transitório, exibido no manifesto impresso da viagem, e não some no
banco. Avaliar cifrar numa fase futura se o volume de dados manuais
crescer.

## A03 — Injeção

**Mitigado.** Nenhuma consulta SQL crua no projeto (`grep` por
`.raw(`/`cursor.execute`/`extra(select` não encontrou nenhuma fora dos
próprios testes de auditoria) — 100% ORM parametrizado. Uma
vulnerabilidade de **XSS armazenado** foi encontrada e corrigida nesta
revisão: `itinerarios_json` e `pendentes_json` eram injetados com
`|safe` dentro de atributos HTML (`x-data="..."`) — como `json.dumps()`
usa aspas duplas literais, um nome de paciente ou de itinerário contendo
`"` fechava o atributo antes da hora e permitia injetar HTML/JS
executável na tela da Secretaria (ex.: `Maria" onmouseover="alert(1)`).
Corrigido removendo o `|safe` (o auto-escape padrão do Django protege
sem quebrar o JSON, já que o navegador decodifica as entidades HTML ao
ler o valor do atributo). Testes de regressão em
`dashboard/tests_dashboard_secretaria.py` e
`dashboard/tests_itinerario_series.py`.

## A04 — Design Inseguro

**Mitigado.** Máquina de estados validada para `SolicitacaoTFD`
(`TRANSICOES_VALIDAS`, nunca muda `status` diretamente) impede pular
etapas do fluxo de negócio. Consentimento LGPD obrigatório antes do
primeiro uso (`core/middleware.py::AceiteLGPDMiddleware`). Rate limiting
de tentativas de login por CPF (`core/ratelimit.py`).

## A05 — Configuração Incorreta de Segurança

**Mitigado.** `DEBUG=False` por padrão em produção
(`config/settings/prod.py`), `ALLOWED_HOSTS` vem do ambiente,
`SECURE_HSTS_SECONDS`/`SECURE_CONTENT_TYPE_NOSNIFF` configurados.
Assets JS de terceiros (Alpine, HTMX, Firebase) auto-hospedados em vez
de CDN — reduz superfície de um ataque de supply-chain via CDN
comprometido.

## A06 — Componentes Vulneráveis e Desatualizados

**Parcialmente mitigado.** Dependências fixadas com `~=` (permite patch
de segurança automático dentro da mesma minor version) em
`requirements.txt`. **Ação recomendada, não automatizável neste
ambiente:** rodar `pip list --outdated` e `pip-audit` (ou equivalente)
periodicamente — não há CI configurado ainda para isso (chega na Fase
11, pipeline de CI/CD).

## A07 — Falhas de Identificação e Autenticação

**Mitigado.** Autenticação via Django (`django.contrib.auth`), validação
de força de senha (`validate_password`), bloqueio temporário após 5
tentativas de login malsucedidas por CPF (`core/ratelimit.py`, testado em
`accounts/tests_onboarding.py::test_cpf_existente_bloqueado_apos_5_tentativas`).
Sessão expira por inatividade, período configurável via
`SESSION_COOKIE_AGE` (`SESSION_SAVE_EVERY_REQUEST=True` renova a cada
requisição — não é um tempo fixo desde o login).

## A08 — Falhas de Integridade de Software e Dados

**Mitigado.** Migrations sempre geradas e revisadas manualmente antes de
aplicar (convenção do manual, seção 7) — nunca `makemigrations` +
deploy automático sem revisão humana. Assets de terceiros
auto-hospedados (não carregados de CDN em runtime), reduzindo risco de
adulteração de arquivo externo.

## A09 — Falhas de Log e Monitoramento de Segurança

**Parcial.** `LogAcesso` (`auditoria` app) registra leitura de dado
sensível de saúde (laudo médico e exames, regra 4.5 — ambos cobertos
desde esta revisão, exames não eram logados antes) e alterações no
Painel do Desenvolvedor (`CONFIGURACAO_INSTITUCIONAL`) e anonimizações
LGPD (`ANONIMIZACAO_LGPD`). **Pendência para a Fase 11:** monitoramento
centralizado de erros de aplicação (Sentry) e infraestrutura
(Grafana/Prometheus) — hoje não há nada além do log de acesso a dado
sensível.

## A10 — Server-Side Request Forgery (SSRF)

**Não aplicável no momento.** O sistema não busca URLs fornecidas por
usuário (sem webhook de entrada, sem "buscar imagem por URL" etc.). Se a
Fase 10 (integração e-SUS) ou uma futura integração de webhook
introduzir busca de URL configurável, revisar este item de novo —
validar/whitelistar o destino antes de qualquer requisição de saída.

---

## Resumo

| Categoria | Status |
|---|---|
| A01 Quebra de controle de acesso | ✅ Mitigado |
| A02 Falhas criptográficas | ✅ Mitigado (CPF/CNS/RG cifrados nesta fase) |
| A03 Injeção | ✅ Mitigado (1 XSS armazenado encontrado e corrigido) |
| A04 Design inseguro | ✅ Mitigado |
| A05 Configuração incorreta | ✅ Mitigado |
| A06 Componentes desatualizados | ⚠️ Parcial (falta automação de CI) |
| A07 Autenticação | ✅ Mitigado |
| A08 Integridade de software/dados | ✅ Mitigado |
| A09 Log e monitoramento | ⚠️ Parcial (falta Sentry/Grafana — Fase 11) |
| A10 SSRF | ➖ Não aplicável hoje |
