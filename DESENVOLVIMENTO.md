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

## Próxima fase: Fase 2 — Cadastro do Paciente (Wizard)
