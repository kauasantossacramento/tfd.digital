# Deploy multi-município (Fase 11)

Um playbook, N servidores, cada um rodando sua própria instância isolada
(Single-Tenant Físico — nunca um banco compartilhado entre municípios).

## Pré-requisito (uma vez por servidor)

Cada servidor precisa já ter, em `{{ caminho_projeto }}`:
- `docker-compose.prod.yml` e `nginx/tfd.conf` (deste repositório)
- `.env` preenchido com as chaves reais daquele município
- `nginx/certs/fullchain.pem` e `privkey.pem`

Isso é provisionamento inicial, feito uma vez por município — o playbook
`deploy.yml` só *atualiza* uma instância já existente.

## Uso

```bash
cp ansible/inventory.example.yml ansible/inventory.yml
# preencha inventory.yml com os servidores reais (nunca commitar)

ansible-playbook -i ansible/inventory.yml ansible/deploy.yml \
  -e "app_version=<sha-do-commit-publicado-pelo-CI>"
```

Roda em todos os hosts do inventário numa execução só. Se um servidor
falhar a checagem de saúde ao final, o Ansible reporta qual — os demais
já foram atualizados normalmente (falha isolada não trava os outros).
