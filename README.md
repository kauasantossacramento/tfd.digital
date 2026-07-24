# TFD.Digital

Sistema white-label de Tratamento Fora de Domicílio (TFD) para secretarias
municipais de saúde, desenvolvido pela KS TEC Soluções de Tecnologia.

Cada município roda sua própria instância isolada (arquitetura
**Single-Tenant Físico**, sem banco de dados compartilhado entre
prefeituras) — identidade visual, textos e configurações vivem em
`ConfiguracaoInstitucional`, nunca no código-fonte.

## Stack

Django 5.2 · PostgreSQL 16 · Redis + Celery · HTMX + Alpine.js · PWA ·
Gemini (assistente de IA) · Docker

## Rodando localmente

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
cp .env.example .env            # preencha as chaves (veja comentários no arquivo)
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py runserver
```

Sem `DATABASE_URL` no `.env`, o projeto cai automaticamente em SQLite
local — não precisa de PostgreSQL/Redis rodando para desenvolver.

## Documentação

- [`manual_desenvolvimento_TFD.md`](manual_desenvolvimento_TFD.md) — especificação funcional completa, por fase.
- [`DESENVOLVIMENTO.md`](DESENVOLVIMENTO.md) — diário de desenvolvimento (decisões técnicas e desvios registrados por fase).
- [`seguranca-checklist-owasp.md`](seguranca-checklist-owasp.md) — checklist de segurança (OWASP Top 10) e LGPD.
- [`HOSPEDAGEM.md`](HOSPEDAGEM.md) — como hospedar uma instância nova e como funciona a atualização remota (CI/CD → registry → Ansible).
- [`ansible/README.md`](ansible/README.md) — deploy/atualização multi-município via Ansible.

## Testes e lint

```bash
python manage.py test
ruff check .
```
