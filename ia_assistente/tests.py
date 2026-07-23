import json

from django.test import TestCase, override_settings

from tenant_config.models import ConfiguracaoInstitucional

from . import services
from .prompts import ROTEIROS_VOZ


class AssistenteServiceTests(TestCase):
    @override_settings(GEMINI_API_KEY="")
    def test_sem_chave_configurada_devolve_fallback_com_atendente(self):
        config = ConfiguracaoInstitucional.obter()
        resultado = services.perguntar("Como envio meu laudo?", config)
        self.assertTrue(resultado["precisa_atendente"])
        self.assertTrue(resultado["resposta"])


class AssistenteChatViewTests(TestCase):
    @override_settings(GEMINI_API_KEY="")
    def test_pergunta_sem_ia_configurada_retorna_atendente(self):
        resposta = self.client.post(
            "/assistente/perguntar/",
            data=json.dumps({"pergunta": "Onde vejo minha solicitação?"}),
            content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 200)
        dados = resposta.json()
        self.assertTrue(dados["precisa_atendente"])

    def test_pedir_atendente_direto(self):
        resposta = self.client.post(
            "/assistente/perguntar/",
            data=json.dumps({"pergunta": "-", "pedir_atendente": True}),
            content_type="application/json",
        )
        self.assertEqual(resposta.json()["precisa_atendente"], True)

    def test_pergunta_vazia_rejeitada(self):
        resposta = self.client.post(
            "/assistente/perguntar/",
            data=json.dumps({"pergunta": ""}),
            content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 400)

    def test_corpo_com_bytes_invalidos_retorna_erro_amigavel(self):
        """Endpoint aberto a anônimos: um corpo malformado (encoding
        inválido) não pode derrubar a view com um 500."""
        resposta = self.client.post(
            "/assistente/perguntar/",
            data=b'{"pergunta": "Comida \xe7om acento quebrado"}',
            content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 400)

    def test_anonimo_pode_usar_o_assistente(self):
        """O manual exige o assistente disponível em 100% das telas, logado ou não."""
        resposta = self.client.post(
            "/assistente/perguntar/",
            data=json.dumps({"pergunta": "O que é TFD?"}),
            content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 200)


class WhatsAppLinkTests(TestCase):
    def test_link_whatsapp_formatado_com_codigo_pais(self):
        config = ConfiguracaoInstitucional.obter()
        config.telefone_secretaria = "(75) 3641-2233"
        config.save()
        resposta = self.client.get("/")
        self.assertContains(resposta, "https://wa.me/557536412233")

    def test_sem_telefone_nao_gera_link(self):
        config = ConfiguracaoInstitucional.obter()
        config.telefone_secretaria = ""
        config.save()
        resposta = self.client.get("/")
        self.assertNotContains(resposta, "wa.me")


class RoteirosVozTests(TestCase):
    """Fase 7 completa: instrução por voz contextual, uma por etapa dos
    dois wizards e para a tela de documentação pendente — sempre indo além
    do texto literal da tela (critério de aceite do manual)."""

    def test_cobre_todas_as_etapas_do_cadastro(self):
        for etapa in range(1, 6):
            self.assertIn(f"cadastro:{etapa}", ROTEIROS_VOZ)
            self.assertTrue(ROTEIROS_VOZ[f"cadastro:{etapa}"].strip())

    def test_cobre_todas_as_etapas_da_solicitacao(self):
        for etapa in range(1, 6):
            self.assertIn(f"solicitacao:{etapa}", ROTEIROS_VOZ)
            self.assertTrue(ROTEIROS_VOZ[f"solicitacao:{etapa}"].strip())

    def test_cobre_documentacao_pendente(self):
        self.assertIn("documentacao_pendente", ROTEIROS_VOZ)
        self.assertTrue(ROTEIROS_VOZ["documentacao_pendente"].strip())

    def test_roteiros_sao_todos_distintos(self):
        textos = list(ROTEIROS_VOZ.values())
        self.assertEqual(len(textos), len(set(textos)))
