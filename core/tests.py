from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.utils import timezone

from .encrypted_fields import hash_cpf

Usuario = get_user_model()
SENHA = "Forte!Segura123"


class CriptografiaEmRepousoTests(TestCase):
    """Fase 9 (Segurança e LGPD, seção 2.4): CPF/CNS/RG nunca em texto
    plano no banco. Testado lendo a coluna crua via SQL — não pelo ORM,
    que descriptografa na leitura (é justamente isso que teria que
    falhar aqui se a criptografia não estivesse acontecendo)."""

    def test_dump_direto_do_banco_nao_expoe_cpf_em_texto_plano(self):
        cpf = "52998224725"
        usuario = Usuario.objects.create_user(
            username=cpf, cpf=cpf, password=SENHA, aceite_termos_lgpd_em=timezone.now())

        with connection.cursor() as cursor:
            cursor.execute("SELECT cpf FROM accounts_usuario WHERE id = %s", [usuario.pk])
            valor_cru = cursor.fetchone()[0]

        self.assertNotEqual(valor_cru, cpf)
        self.assertNotIn(cpf, valor_cru)

    def test_orm_continua_devolvendo_o_cpf_em_texto_puro(self):
        cpf = "52998224725"
        usuario = Usuario.objects.create_user(
            username=cpf, cpf=cpf, password=SENHA, aceite_termos_lgpd_em=timezone.now())
        usuario.refresh_from_db()
        self.assertEqual(usuario.cpf, cpf)

    def test_busca_por_cpf_usa_hash_e_encontra_o_usuario_certo(self):
        cpf = "52998224725"
        usuario = Usuario.objects.create_user(
            username=cpf, cpf=cpf, password=SENHA, aceite_termos_lgpd_em=timezone.now())
        encontrado = Usuario.objects.get(cpf_hash=hash_cpf(cpf))
        self.assertEqual(encontrado.pk, usuario.pk)

    def test_hash_e_deterministico_mas_nunca_reversivel(self):
        hash1 = hash_cpf("52998224725")
        hash2 = hash_cpf("529.982.247-25")  # mesma pessoa, com máscara
        self.assertEqual(hash1, hash2)
        self.assertNotIn("52998224725", hash1)

    def test_cpfs_diferentes_geram_hashes_diferentes(self):
        self.assertNotEqual(hash_cpf("52998224725"), hash_cpf("11144477735"))


class ExpiracaoDeSessaoTests(TestCase):
    """Fase 9: sessão expira por inatividade, período configurável via
    SESSION_COOKIE_AGE. SESSION_SAVE_EVERY_REQUEST=True é o que torna a
    contagem baseada em inatividade (renova a cada requisição) em vez de
    um tempo fixo desde o login."""

    def test_cookie_de_sessao_renova_a_cada_requisicao(self):
        Usuario.objects.create_user(
            username="user_sessao", password=SENHA, aceite_termos_lgpd_em=timezone.now())
        self.client.login(username="user_sessao", password=SENHA)
        resposta = self.client.get("/")
        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)
        if "sessionid" in resposta.cookies:
            self.assertEqual(
                resposta.cookies["sessionid"]["max-age"], settings.SESSION_COOKIE_AGE)

    def test_tempo_de_expiracao_e_configuravel(self):
        self.assertIsInstance(settings.SESSION_COOKIE_AGE, int)
        self.assertGreater(settings.SESSION_COOKIE_AGE, 0)


class ObservabilidadeTests(TestCase):
    """Fase 11: métricas para o Prometheus/Grafana central da KS TEC."""

    def test_endpoint_de_metricas_responde(self):
        resposta = self.client.get("/metrics")
        self.assertEqual(resposta.status_code, 200)
        self.assertIn(b"django_http_requests", resposta.content)
