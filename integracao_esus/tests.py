from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from pacientes.models import Paciente
from solicitacoes import services as solicitacoes_services
from solicitacoes.models import SolicitacaoTFD

from .models import LogIntegracao
from .serializers import montar_payload_ledi_aps
from .services import esus_api_client, enviar_solicitacao, processar_envio

Usuario = get_user_model()
SENHA = "Forte!Segura123"


def criar_solicitacao():
    usuario = Usuario.objects.create_user(
        username="52998224725", cpf="52998224725", password=SENHA,
        aceite_termos_lgpd_em=timezone.now())
    paciente = Paciente.objects.create(
        usuario=usuario, nome_completo="Maria da Silva", cpf="52998224725",
        cartao_sus="706000149999244", cadastro_completo=True,
    )
    atendente = Usuario.objects.create_user(
        username="atendente_esus", password=SENHA, tipo_perfil="ATENDENTE",
        aceite_termos_lgpd_em=timezone.now())
    solicitacao = SolicitacaoTFD.objects.create(paciente=paciente)
    solicitacoes_services.enviar(solicitacao)
    solicitacoes_services.iniciar_analise(solicitacao, atendente)
    return solicitacao, atendente


class SerializerTests(TestCase):
    def test_payload_inclui_protocolo_e_cns_do_paciente(self):
        solicitacao, _ = criar_solicitacao()
        payload = montar_payload_ledi_aps(solicitacao)
        self.assertEqual(payload["encaminhamento"]["protocolo"], solicitacao.protocolo)
        self.assertEqual(payload["paciente"]["cns"], "706000149999244")
        self.assertEqual(payload["paciente"]["nome"], "Maria da Silva")


class EsusApiClientTests(TestCase):
    @override_settings(ESUS_API_URL="", ESUS_API_TOKEN="")
    def test_sem_configuracao_levanta_esus_nao_configurado(self):
        with self.assertRaises(esus_api_client.EsusNaoConfigurado):
            esus_api_client.enviar_payload({"x": 1})

    @override_settings(ESUS_API_URL="https://esus.exemplo.gov.br/api", ESUS_API_TOKEN="tok-123")
    def test_erro_de_rede_levanta_esus_indisponivel(self):
        import requests
        with patch("requests.post", side_effect=requests.ConnectionError("timeout")):
            with self.assertRaises(esus_api_client.EsusIndisponivel):
                esus_api_client.enviar_payload({"x": 1})

    @override_settings(ESUS_API_URL="https://esus.exemplo.gov.br/api", ESUS_API_TOKEN="tok-123")
    def test_sucesso_devolve_resposta_decodificada(self):
        class RespostaFake:
            def raise_for_status(self):
                pass

            def json(self):
                return {"ok": True}

        with patch("requests.post", return_value=RespostaFake()):
            resultado = esus_api_client.enviar_payload({"x": 1})
        self.assertEqual(resultado, {"ok": True})


class ProcessarEnvioTests(TestCase):
    def setUp(self):
        self.solicitacao, _ = criar_solicitacao()
        self.log = LogIntegracao.objects.create(solicitacao=self.solicitacao)

    @override_settings(ESUS_API_URL="", ESUS_API_TOKEN="")
    def test_sem_configuracao_marca_esgotado_sem_levantar_excecao(self):
        resultado = processar_envio(self.log.pk)
        self.assertEqual(resultado.status, LogIntegracao.Status.ESGOTADO)
        self.assertEqual(resultado.tentativas, 1)

    @override_settings(ESUS_API_URL="https://esus.exemplo.gov.br/api", ESUS_API_TOKEN="tok-123")
    def test_falha_de_rede_marca_falha_e_relanca_para_o_retry_decidir(self):
        with patch.object(esus_api_client, "enviar_payload",
                           side_effect=esus_api_client.EsusIndisponivel("timeout")):
            with self.assertRaises(esus_api_client.EsusIndisponivel):
                processar_envio(self.log.pk)
        self.log.refresh_from_db()
        self.assertEqual(self.log.status, LogIntegracao.Status.FALHA)

    @override_settings(ESUS_API_URL="https://esus.exemplo.gov.br/api", ESUS_API_TOKEN="tok-123")
    def test_sucesso_marca_status_sucesso_e_guarda_payload(self):
        with patch.object(esus_api_client, "enviar_payload", return_value={"protocoloEsus": "abc"}):
            resultado = processar_envio(self.log.pk)
        self.assertEqual(resultado.status, LogIntegracao.Status.SUCESSO)
        self.assertIn("protocolo", resultado.payload_enviado["encaminhamento"])


class IntegracaoDeAprovacaoTests(TestCase):
    """Sem e-SUS configurado nestes testes: o fluxo completo (aprovar →
    signal → enviar_solicitacao → task eager → processar_envio) precisa
    rodar sem quebrar e sem depender de rede real."""

    def test_aprovar_solicitacao_cria_log_integracao(self):
        solicitacao, atendente_ou_auditor = criar_solicitacao()
        auditor = Usuario.objects.create_user(
            username="auditor_esus", password=SENHA, tipo_perfil="AUDITOR",
            aceite_termos_lgpd_em=timezone.now())
        solicitacoes_services.aprovar(solicitacao, auditor)
        self.assertTrue(LogIntegracao.objects.filter(solicitacao=solicitacao).exists())

    def test_enviar_solicitacao_nao_duplica_log_em_reenvios(self):
        solicitacao, _ = criar_solicitacao()
        enviar_solicitacao(solicitacao)
        enviar_solicitacao(solicitacao)
        self.assertEqual(LogIntegracao.objects.filter(solicitacao=solicitacao).count(), 1)


class PainelSaudeEsusViewTests(TestCase):
    def test_admin_dev_acessa_painel(self):
        Usuario.objects.create_user(
            username="admindev_esus", password=SENHA, tipo_perfil="ADMIN_DEV",
            aceite_termos_lgpd_em=timezone.now())
        self.client.login(username="admindev_esus", password=SENHA)
        resposta = self.client.get("/painel-dev/esus/")
        self.assertEqual(resposta.status_code, 200)

    def test_atendente_nao_acessa_painel(self):
        Usuario.objects.create_user(
            username="atendente_painel_esus", password=SENHA, tipo_perfil="ATENDENTE",
            aceite_termos_lgpd_em=timezone.now())
        self.client.login(username="atendente_painel_esus", password=SENHA)
        resposta = self.client.get("/painel-dev/esus/")
        self.assertEqual(resposta.status_code, 403)
