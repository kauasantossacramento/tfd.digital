from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Paciente

Usuario = get_user_model()

CPF = "52998224725"
CNS_VALIDO = "706000149999244"  # passa no algoritmo oficial (soma % 11 == 0)
SENHA = "Forte!Segura123"

DADOS_ETAPA_1 = {
    "nome_completo": "Maria da Silva",
    "cpf": "529.982.247-25",
    "data_nascimento": "1950-03-10",
    "nome_mae": "Joana da Silva",
}
DADOS_ETAPA_2 = {
    "cep": "45400-000",
    "logradouro": "Rua do Centro",
    "numero": "12",
    "bairro": "Centro",
    "cidade": "Valença",
    "uf": "BA",
    "telefone_contato": "75 99999-0000",
}


def arquivo_fake(nome="doc.pdf"):
    return SimpleUploadedFile(nome, b"%PDF-1.4 conteudo", content_type="application/pdf")


class WizardTests(TestCase):
    def setUp(self):
        from django.utils import timezone
        self.usuario = Usuario.objects.create_user(
            username=CPF, cpf=CPF, password=SENHA,
            aceite_termos_lgpd_em=timezone.now(),
        )
        self.client.login(username=CPF, password=SENHA)

    def test_rascunho_preserva_etapa_e_dados(self):
        self.client.post("/cadastro-paciente/etapa/1/", DADOS_ETAPA_1)
        self.client.post("/cadastro-paciente/etapa/2/", DADOS_ETAPA_2)
        # "fecha o navegador": nova sessão
        self.client.logout()
        self.client.login(username=CPF, password=SENHA)
        resposta = self.client.get("/cadastro-paciente/")
        self.assertContains(resposta, "cadastro iniciado")
        self.assertContains(resposta, "etapa <strong>3")
        paciente = Paciente.objects.get(usuario=self.usuario)
        self.assertEqual(paciente.rascunho_wizard_step, 3)
        self.assertEqual(paciente.rascunho_wizard_dados["nome_completo"], "Maria da Silva")

    def test_nao_pula_etapa_nao_alcancada(self):
        resposta = self.client.get("/cadastro-paciente/etapa/4/")
        self.assertRedirects(resposta, "/cadastro-paciente/etapa/1/")

    def test_etapa_traz_instrucao_de_voz_contextual(self):
        """Fase 7 completa: cada etapa expõe data-instrucao-voz para o
        botão 'Ouvir esta página' no modo contextual."""
        resposta = self.client.get("/cadastro-paciente/etapa/1/")
        self.assertContains(resposta, "data-instrucao-voz=")
        self.assertContains(resposta, "nome completo")

    def test_cpf_invalido_rejeitado_no_servidor(self):
        resposta = self.client.post(
            "/cadastro-paciente/etapa/1/", {**DADOS_ETAPA_1, "cpf": "111.111.111-11"}
        )
        self.assertContains(resposta, "CPF inválido")
        paciente = Paciente.objects.get(usuario=self.usuario)
        self.assertNotIn("nome_completo", paciente.rascunho_wizard_dados)

    def test_cns_invalido_rejeitado(self):
        self.client.post("/cadastro-paciente/etapa/1/", DADOS_ETAPA_1)
        self.client.post("/cadastro-paciente/etapa/2/", DADOS_ETAPA_2)
        resposta = self.client.post(
            "/cadastro-paciente/etapa/3/", {"cartao_sus": "123456789012345"}
        )
        self.assertContains(resposta, "inválido")

    def test_cns_em_branco_nao_trava_o_cadastro(self):
        """Quem não sabe o número do Cartão SUS agora pode deixar em
        branco e continuar — o roteiro de voz da etapa promete isso
        explicitamente (ia_assistente/prompts.py, "cadastro:3")."""
        self.client.post("/cadastro-paciente/etapa/1/", DADOS_ETAPA_1)
        self.client.post("/cadastro-paciente/etapa/2/", DADOS_ETAPA_2)
        resposta = self.client.post("/cadastro-paciente/etapa/3/", {"cartao_sus": ""})
        self.assertRedirects(resposta, "/cadastro-paciente/etapa/4/")

    def test_recomecar_zera_rascunho(self):
        self.client.post("/cadastro-paciente/etapa/1/", DADOS_ETAPA_1)
        self.client.post("/cadastro-paciente/", {"acao": "recomecar"})
        paciente = Paciente.objects.get(usuario=self.usuario)
        self.assertEqual(paciente.rascunho_wizard_step, 1)
        self.assertEqual(paciente.rascunho_wizard_dados, {})

    @override_settings(MEDIA_ROOT="/tmp/tfd-test-media")
    def test_fluxo_completo_conclui_cadastro(self):
        self.client.post("/cadastro-paciente/etapa/1/", DADOS_ETAPA_1)
        self.client.post("/cadastro-paciente/etapa/2/", DADOS_ETAPA_2)
        self.client.post("/cadastro-paciente/etapa/3/", {"cartao_sus": CNS_VALIDO})
        self.client.post("/cadastro-paciente/etapa/4/", {
            "documento_identidade": arquivo_fake("rg.pdf"),
            "comprovante_residencia": arquivo_fake("conta.pdf"),
        })
        resposta = self.client.post("/cadastro-paciente/etapa/5/")
        self.assertRedirects(resposta, "/cadastro-paciente/concluido/")
        paciente = Paciente.objects.get(usuario=self.usuario)
        self.assertTrue(paciente.cadastro_completo)
        self.assertEqual(paciente.nome_completo, "Maria da Silva")
        self.assertEqual(paciente.cartao_sus, CNS_VALIDO)
        self.assertEqual(paciente.rascunho_wizard_dados, {})
        # nascida em 1950 → idosa → acompanhante garantido por lei
        self.assertTrue(paciente.eh_idoso)
        self.assertTrue(paciente.acompanhante_obrigatorio)

    def test_tela_de_concluido_oferece_solicitar_ou_ver_painel(self):
        Paciente.objects.create(
            usuario=self.usuario, nome_completo="Maria da Silva", cadastro_completo=True,
        )
        resposta = self.client.get("/cadastro-paciente/concluido/")
        self.assertContains(resposta, "Cadastro concluído")
        self.assertContains(resposta, reverse("solicitacao_nova"))
        self.assertContains(resposta, reverse("painel_paciente"))

    def test_tela_de_concluido_exige_cadastro_completo(self):
        resposta = self.client.get("/cadastro-paciente/concluido/")
        self.assertRedirects(resposta, "/cadastro-paciente/")

    def test_concluir_sem_documentos_aponta_pendencia(self):
        self.client.post("/cadastro-paciente/etapa/1/", DADOS_ETAPA_1)
        self.client.post("/cadastro-paciente/etapa/2/", DADOS_ETAPA_2)
        self.client.post("/cadastro-paciente/etapa/3/", {"cartao_sus": CNS_VALIDO})
        resposta = self.client.post("/cadastro-paciente/etapa/5/", follow=True)
        self.assertContains(resposta, "Ainda falta completar")
        paciente = Paciente.objects.get(usuario=self.usuario)
        self.assertFalse(paciente.cadastro_completo)

    def test_revisao_permite_corrigir_sem_perder_dados(self):
        self.client.post("/cadastro-paciente/etapa/1/", DADOS_ETAPA_1)
        self.client.post("/cadastro-paciente/etapa/2/", DADOS_ETAPA_2)
        self.client.post("/cadastro-paciente/etapa/3/", {"cartao_sus": CNS_VALIDO})
        # corrige só o nome, vindo da revisão
        self.client.post("/cadastro-paciente/etapa/1/",
                         {**DADOS_ETAPA_1, "nome_completo": "Maria Souza",
                          "voltar_para_revisao": "1"})
        paciente = Paciente.objects.get(usuario=self.usuario)
        self.assertEqual(paciente.rascunho_wizard_dados["nome_completo"], "Maria Souza")
        # dados das outras etapas continuam lá
        self.assertEqual(paciente.rascunho_wizard_dados["cidade"], "Valença")
        self.assertEqual(paciente.rascunho_wizard_dados["cartao_sus"], CNS_VALIDO)


class LGPDTests(TestCase):
    """Fase 9: rotina de exportação/anonimização de dados de um paciente."""

    def setUp(self):
        from django.utils import timezone
        self.usuario = Usuario.objects.create_user(
            username=CPF, cpf=CPF, password=SENHA, first_name="Maria", last_name="Silva",
            aceite_termos_lgpd_em=timezone.now(),
        )
        self.paciente = Paciente.objects.create(
            usuario=self.usuario, nome_completo="Maria da Silva", cpf=CPF,
            cartao_sus=CNS_VALIDO, cidade="Valença", cadastro_completo=True,
        )

    def test_exportar_dados_traz_cadastro_completo(self):
        from .services_lgpd import exportar_dados_paciente
        dados = exportar_dados_paciente(self.paciente)
        self.assertEqual(dados["conta"]["cpf"], CPF)
        self.assertEqual(dados["cadastro_paciente"]["nome_completo"], "Maria da Silva")
        self.assertEqual(dados["cadastro_paciente"]["cartao_sus"], CNS_VALIDO)
        self.assertEqual(dados["solicitacoes"], [])

    def test_paciente_baixa_os_proprios_dados_em_json(self):
        self.client.login(username=CPF, password=SENHA)
        resposta = self.client.get("/painel/meus-dados/exportar.json")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta["Content-Type"], "application/json")
        conteudo = resposta.json()
        self.assertEqual(conteudo["cadastro_paciente"]["nome_completo"], "Maria da Silva")

    def test_anonimizar_apaga_dados_identificaveis_mas_mantem_o_registro(self):
        from .services_lgpd import anonimizar_paciente
        paciente_pk = self.paciente.pk
        anonimizar_paciente(self.paciente)

        self.paciente.refresh_from_db()
        self.usuario.refresh_from_db()
        self.assertEqual(self.paciente.pk, paciente_pk)  # registro preservado, só anonimizado
        self.assertNotEqual(self.paciente.nome_completo, "Maria da Silva")
        self.assertEqual(self.paciente.cpf, "")
        self.assertEqual(self.paciente.cartao_sus, "")
        self.assertFalse(self.usuario.is_active)
        self.assertNotEqual(self.usuario.username, CPF)

    def test_comando_de_management_anonimiza_por_username(self):
        from django.core.management import call_command
        call_command("anonimizar_paciente", CPF)
        self.paciente.refresh_from_db()
        self.assertEqual(self.paciente.cpf, "")
