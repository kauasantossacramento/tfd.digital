# Hospedagem e atualização remota

Como sair de "código no GitHub" para "sistema rodando no servidor de um
município", e como cada novo `git push` chega até lá depois. Este
documento amarra três peças que já existem no repositório:

```
git push origin main
        │
        ▼
.github/workflows/ci-cd.yml   → lint + testes + build da imagem Docker
        │                        (só builda/publica quando main muda)
        ▼
ghcr.io/kauasantossacramento/tfd-digital:<sha-do-commit>  (e :latest)
        │
        ▼
ansible/deploy.yml            → atualiza N servidores municipais de uma vez
        │                        (roda quando VOCÊ decidir publicar)
        ▼
docker-compose.prod.yml no servidor → nova imagem no ar, migrations
                                        aplicadas automaticamente
```

O build de imagem é automático a cada push em `main`. O **deploy em si
é manual e deliberado** — você escolhe quando cada servidor recebe a
versão nova, rodando um comando Ansible. Nenhum servidor de produção é
atualizado sozinho só porque alguém deu push.

## 1. Provisionamento inicial de um município (uma vez só, por servidor)

Antes do primeiro deploy, o servidor precisa ter, manualmente:

1. **Docker + Docker Compose** instalados.
2. Este repositório clonado (ou só os arquivos `docker-compose.prod.yml`
   e `nginx/tfd.conf`) em um caminho fixo, ex.: `/srv/tfd-digital`.
3. Um `.env` de verdade nesse caminho, preenchido a partir de
   `.env.example` — **nunca** o mesmo `.env` de outro município
   (`FIELD_ENCRYPTION_KEY`, `SECRET_KEY` e credenciais de banco devem
   ser únicos por instância).
4. Certificado TLS em `nginx/certs/fullchain.pem` e `privkey.pem`
   (Let's Encrypt via certbot, ou outro emissor).
5. Autenticação do servidor no GHCR, já que a imagem é privada por
   padrão:
   ```bash
   docker login ghcr.io -u <seu-usuario-github> -p <token-com-escopo-read:packages>
   ```
   Alternativa mais simples (sem exigir login em cada servidor): tornar
   o pacote público em
   `github.com/users/kauasantossacramento/packages/container/tfd-digital/settings`.
6. Subida inicial:
   ```bash
   cd /srv/tfd-digital
   docker compose -f docker-compose.prod.yml up -d
   ```

Isso é feito uma vez por município. Depois disso, atualizações passam a
ser só o passo 3 abaixo.

## 2. O que acontece a cada `git push`

`ci-cd.yml` roda em todo push/PR. Em `main`, depois de lint+testes
passarem, ele builda a imagem e publica duas tags no GHCR:
- `ghcr.io/kauasantossacramento/tfd-digital:<sha-do-commit>` — imutável, sempre aponta pra aquele commit exato.
- `ghcr.io/kauasantossacramento/tfd-digital:latest` — sempre a mais recente de `main`.

Isso **não** toca nenhum servidor — só deixa a imagem pronta pra ser
puxada quando você decidir.

## 3. Publicando a atualização nos servidores

```bash
cp ansible/inventory.example.yml ansible/inventory.yml
# preencha com os servidores reais — NUNCA commitar inventory.yml de verdade

ansible-playbook -i ansible/inventory.yml ansible/deploy.yml \
  -e "app_version=<sha-do-commit-que-passou-no-CI>"
```

O playbook (`ansible/deploy.yml`, já existente):
1. Atualiza `APP_VERSION` no `.env` do servidor.
2. Dá `pull` explícito da imagem nova.
3. Recria os serviços (`docker compose up`, com `recreate: always`) — o
   `entrypoint`/`command` do container roda `migrate` automaticamente
   antes do Gunicorn subir.
4. Espera o healthcheck (`/sw.js` retornando 200) antes de considerar
   aquele servidor atualizado e passar pro próximo.

Um host com falha de saúde é reportado isoladamente — os demais
municípios do inventário são atualizados normalmente mesmo se um
servidor específico falhar.

**Use sempre o SHA do commit, não `latest`**, para saber exatamente qual
versão está em cada servidor e poder reverter (`app_version=<sha-anterior>`)
sem precisar de um novo build.

## 4. Automatizando o passo 3 (opcional)

Hoje o deploy é manual por design — evita que um push apressado derrube
produção de vários municípios ao mesmo tempo. Se no futuro fizer sentido
automatizar (ex.: sempre publicar em um ambiente de homologação a cada
push em `main`), o caminho é:

1. Guardar a chave privada SSH usada pelo Ansible como secret do repositório
   (`Settings → Secrets and variables → Actions` → `ANSIBLE_SSH_KEY`).
2. Guardar `ansible/inventory.yml` (o de homologação, nunca o de produção
   com dados de clientes reais) como outro secret, ou gerar dinamicamente
   no job a partir de secrets individuais.
3. Adicionar um job ao final de `ci-cd.yml`, depois de `build-e-push`,
   que instala Ansible e roda o playbook contra esse inventário.

Não fizemos isso por padrão porque este projeto atende municípios reais
— cada deploy em produção deve continuar sendo uma decisão humana
deliberada, não um efeito colateral automático de um push.

## 5. Chave SSH usada para dar push neste repositório

Foi gerada uma chave dedicada só para isso (não reaproveita chaves de
acesso a servidor):

```
~/.ssh/tfd_digital_github        # privada — nunca sai desta máquina
~/.ssh/tfd_digital_github.pub    # pública — cadastrada em github.com/settings/keys
```

Configurada em `~/.ssh/config` para ser usada automaticamente em
qualquer `git push`/`git pull` contra `github.com`.
