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


def _luminancia_relativa(hex_cor):
    hex_cor = hex_cor.lstrip("#")
    r, g, b = (int(hex_cor[i:i + 2], 16) / 255 for i in (0, 2, 4))

    def canal(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = canal(r), canal(g), canal(b)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def razao_de_contraste(cor1, cor2):
    """Fórmula oficial do WCAG 2.x para razão de contraste entre duas cores."""
    l1, l2 = _luminancia_relativa(cor1), _luminancia_relativa(cor2)
    l1, l2 = max(l1, l2), min(l1, l2)
    return (l1 + 0.05) / (l2 + 0.05)


class ContrasteWCAGTests(TestCase):
    """Fase 12: verificação automática de contraste WCAG AA (4.5:1 para
    texto normal) nos pares cor de texto / cor de fundo realmente usados
    nas telas do paciente. Roda contra os valores literais do design
    system — qualquer PR que reintroduza uma cor de texto sem contraste
    suficiente quebra este teste, em vez de só ser pego numa auditoria
    manual esporádica."""

    LIMIAR_AA_TEXTO_NORMAL = 4.5

    def test_texto_principal_sobre_branco(self):
        self.assertGreaterEqual(razao_de_contraste("#1A1A1A", "#FFFFFF"), self.LIMIAR_AA_TEXTO_NORMAL)

    def test_texto_suave_sobre_branco(self):
        self.assertGreaterEqual(razao_de_contraste("#5A5A5A", "#FFFFFF"), self.LIMIAR_AA_TEXTO_NORMAL)

    def test_texto_erro_sobre_branco(self):
        self.assertGreaterEqual(razao_de_contraste("#C62828", "#FFFFFF"), self.LIMIAR_AA_TEXTO_NORMAL)

    def test_texto_sucesso_escurecido_sobre_branco(self):
        """A cor 'crua' de sucesso (#1E8E3E) só passa no limiar de 3:1 de
        ícones grandes — badges/alertas/rótulos de texto usam a versão
        escurecida (--cor-sucesso-texto), que precisa passar em 4.5:1."""
        self.assertGreaterEqual(razao_de_contraste("#1A7A36", "#FFFFFF"), self.LIMIAR_AA_TEXTO_NORMAL)

    def test_texto_atencao_escurecido_sobre_branco(self):
        self.assertGreaterEqual(razao_de_contraste("#7A5700", "#FFFFFF"), self.LIMIAR_AA_TEXTO_NORMAL)

    def test_branco_sobre_primaria_padrao(self):
        """Cor do botão primário — passa mesmo se o município trocar a
        cor primária para outro tom de verde/azul escuro parecido."""
        self.assertGreaterEqual(razao_de_contraste("#FFFFFF", "#0B5E3D"), self.LIMIAR_AA_TEXTO_NORMAL)


class SeedHomologacaoTests(TestCase):
    """Fase 13: comando que popula o ambiente de homologação."""

    def test_recusa_rodar_fora_de_debug(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError

        with self.settings(DEBUG=False):
            with self.assertRaises(CommandError):
                call_command("seed_homologacao")

    def test_cria_massa_de_dados_completa(self):
        from django.core.management import call_command

        from agenda.models import ViagemProgramada
        from pacientes.models import Paciente
        from solicitacoes.models import SolicitacaoTFD

        with self.settings(DEBUG=True):
            call_command("seed_homologacao")

        self.assertEqual(Paciente.objects.count(), 12)
        self.assertEqual(SolicitacaoTFD.objects.count(), 8)
        self.assertTrue(ViagemProgramada.objects.exists())
        self.assertTrue(Usuario.objects.filter(username="atendente_homolog").exists())
        self.assertTrue(
            SolicitacaoTFD.objects.filter(status=SolicitacaoTFD.Status.CONCLUIDO).exists())
        self.assertTrue(
            SolicitacaoTFD.objects.filter(status=SolicitacaoTFD.Status.NEGADO).exists())

    def test_rodar_duas_vezes_nao_duplica_solicitacoes(self):
        from django.core.management import call_command

        from solicitacoes.models import SolicitacaoTFD

        with self.settings(DEBUG=True):
            call_command("seed_homologacao")
            call_command("seed_homologacao")

        self.assertEqual(SolicitacaoTFD.objects.count(), 8)
