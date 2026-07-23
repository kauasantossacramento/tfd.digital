# Plano — Fase 6 (restante): notificação por e-mail assíncrona + lembrete D-1

## O que já existe (não refazer)
- `Notificacao` (in-app) criada síncrona em `notificacoes/services.py::notificar()`.
- Push (Firebase) já enviado a partir de `notificar()`, no-op se não configurado.
- Copy de cada evento (aprovação, negativa, pendência, agendamento, itinerário)
  já existe em linguagem simples: `solicitacoes/services.py` (parâmetro
  `descricao` de cada ação nomeada) e `agenda/services.py::_descricao_itinerario`.
  Não criar um módulo de "templates" novo — seria duplicar essa copy já revisada.
- `EMAIL_HOST`/`EMAIL_PORT`/`EMAIL_HOST_USER`/`EMAIL_HOST_PASSWORD`/`EMAIL_USE_TLS`/
  `DEFAULT_FROM_EMAIL` já lidos do ambiente em `config/settings/prod.py`;
  `EMAIL_BACKEND` de dev já é console (`config/settings/dev.py`). Only
  faltando o módulo que efetivamente chama `send_mail`.

## O que falta
1. **`notificacoes/email.py`** — mesmo padrão de `push.py` (lazy, nunca
   derruba o fluxo principal, no-op se o usuário não tiver e-mail).
2. **`notificacoes/tasks.py`** — task Celery que despacha push + e-mail
   fora do ciclo de request/response (`notificar()` grava a `Notificacao`
   in-app na hora e só enfileira o resto).
3. **Lembrete de viagem D-1**: `agenda/services.py::enviar_lembretes_viagens_amanha()`
   — idempotente via novo campo `ViagemProgramada.lembrete_enviado`
   (mesmo padrão de `personalizada`/idempotência já usado em
   `gerar_ocorrencias_recorrentes`). Task Celery + comando de management +
   entrada em `CELERY_BEAT_SCHEDULE` (ex.: 18h, veiculo/motorista/paciente
   já sabem da viagem de amanhã antes do fim do expediente).
4. Testes: e-mail no-op sem endereço, e-mail enviado com endereço
   (`mail.outbox`), `notificar()` populando `mail.outbox` via Celery eager,
   lembrete D-1 idempotente (não duplica se rodar 2x) e só afeta viagens
   de amanhã com passageiro com conta vinculada.

## Fora de escopo (decisão registrada, não pergunta bloqueante)
SMS/WhatsApp real não é implementado agora — não há provedor definido pelo
município (Twilio, Zenvia etc. têm custo e contrato próprios). O canal
`Notificacao.Canal.SMS`/`WHATSAPP` já existe no enum para quando isso for
decidido; a arquitetura (`tasks.py` assíncrono) já comporta adicionar um
`sms.py` no mesmo padrão de `email.py`/`push.py` sem mudar quem chama
`notificar()`.
