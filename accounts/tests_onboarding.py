from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from core.encrypted_fields import hash_cpf
from pacientes.models import Paciente

Usuario = get_user_model()

CPF_NOVO = "11144477735"  # válido pelo algoritmo, ainda sem conta
CPF_EXISTENTE = "85321649006"  # válido, terá conta criada no setUp
SENHA = "Forte!Segura123"


class ComecarViewTests(TestCase):
    def setUp(self):
        cache.clear()

    def _dados_base(self, cpf, senha=SENHA):
        return {
            "nome": "Maria", "sobrenome": "Silva", "cpf": cpf,
            "senha": senha,
        }

    # --- Conta nova: criação inline dentro do próprio wizard ------------
    def test_cpf_novo_cria_conta_e_paciente_com_rascunho_etapa1(self):
        resposta = self.client.post("/comecar/", {
            **self._dados_base(CPF_NOVO),
            "confirmar_senha": SENHA,
            "data_nascimento": "1990-04-12",
            "nome_mae": "Joana Silva",
        })
        usuario = Usuario.objects.get(username=CPF_NOVO)
        self.assertEqual(usuario.tipo_perfil, "PACIENTE")
        self.assertEqual(usuario.first_name, "Maria")
        self.assertEqual(usuario.last_name, "Silva")
        # login automático; a próxima requisição (retomada do wizard) é que
        # o middleware de LGPD intercepta e manda para /termos/ primeiro.
        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(resposta.url, "/cadastro-paciente/")
        proxima = self.client.get("/cadastro-paciente/")
        self.assertRedirects(proxima, "/termos/")

        paciente = Paciente.objects.get(usuario=usuario)
        self.assertEqual(paciente.rascunho_wizard_step, 2)
        self.assertEqual(paciente.rascunho_wizard_dados["nome_completo"], "Maria Silva")
        self.assertEqual(paciente.rascunho_wizard_dados["nome_mae"], "Joana Silva")
        self.assertFalse(paciente.cadastro_completo)

    def test_cpf_novo_sem_confirmar_senha_bloqueia(self):
        resposta = self.client.post("/comecar/", {
            **self._dados_base(CPF_NOVO),
            "confirmar_senha": "OutraSenha!123",
            "data_nascimento": "1990-04-12",
            "nome_mae": "Joana Silva",
        })
        self.assertContains(resposta, "não são iguais")
        self.assertFalse(Usuario.objects.filter(cpf_hash=hash_cpf(CPF_NOVO)).exists())

    def test_cpf_novo_sem_data_nascimento_bloqueia(self):
        resposta = self.client.post("/comecar/", {
            **self._dados_base(CPF_NOVO),
            "confirmar_senha": SENHA,
            "nome_mae": "Joana Silva",
        })
        self.assertContains(resposta, "data de nascimento")
        self.assertFalse(Usuario.objects.filter(cpf_hash=hash_cpf(CPF_NOVO)).exists())

    def test_cpf_novo_senha_fraca_bloqueia(self):
        resposta = self.client.post("/comecar/", {
            **self._dados_base(CPF_NOVO, senha="123"),
            "confirmar_senha": "123",
            "data_nascimento": "1990-04-12",
            "nome_mae": "Joana Silva",
        })
        self.assertFalse(Usuario.objects.filter(cpf_hash=hash_cpf(CPF_NOVO)).exists())
        self.assertEqual(resposta.status_code, 200)

    # --- Conta existente: autentica na mesma tela, sem página de login --
    def test_cpf_existente_autentica_e_continua_wizard(self):
        usuario = Usuario.objects.create_user(
            username=CPF_EXISTENTE, cpf=CPF_EXISTENTE, password=SENHA,
            tipo_perfil="PACIENTE", aceite_termos_lgpd_em=timezone.now(),
        )
        Paciente.objects.create(usuario=usuario, rascunho_wizard_step=3,
                                rascunho_wizard_dados={"cpf": CPF_EXISTENTE})
        resposta = self.client.post("/comecar/", self._dados_base(CPF_EXISTENTE))
        self.assertRedirects(resposta, "/cadastro-paciente/")
        self.assertTrue(
            self.client.session.get("_auth_user_id") == str(usuario.pk)
        )

    def test_cpf_existente_senha_errada_nao_autentica(self):
        Usuario.objects.create_user(
            username=CPF_EXISTENTE, cpf=CPF_EXISTENTE, password=SENHA,
            tipo_perfil="PACIENTE", aceite_termos_lgpd_em=timezone.now(),
        )
        resposta = self.client.post(
            "/comecar/", self._dados_base(CPF_EXISTENTE, senha="SenhaErrada!1"))
        self.assertContains(resposta, "Senha incorreta")
        self.assertIsNone(self.client.session.get("_auth_user_id"))

    def test_cpf_existente_bloqueado_apos_5_tentativas(self):
        Usuario.objects.create_user(
            username=CPF_EXISTENTE, cpf=CPF_EXISTENTE, password=SENHA,
            tipo_perfil="PACIENTE", aceite_termos_lgpd_em=timezone.now(),
        )
        for _ in range(5):
            self.client.post(
                "/comecar/", self._dados_base(CPF_EXISTENTE, senha="Errada!123"))
        resposta = self.client.post("/comecar/", self._dados_base(CPF_EXISTENTE))
        self.assertContains(resposta, "Muitas tentativas")

    def test_cpf_invalido_bloqueado(self):
        resposta = self.client.post("/comecar/", self._dados_base("111.111.111-11"))
        self.assertContains(resposta, "CPF inválido")

    def test_usuario_ja_autenticado_pula_direto(self):
        usuario = Usuario.objects.create_user(
            username=CPF_EXISTENTE, cpf=CPF_EXISTENTE, password=SENHA,
            tipo_perfil="PACIENTE", aceite_termos_lgpd_em=timezone.now(),
        )
        self.client.login(username=CPF_EXISTENTE, password=SENHA)
        resposta = self.client.get("/comecar/")
        self.assertRedirects(resposta, "/cadastro-paciente/")


class VerificarCPFViewTests(TestCase):
    def test_cpf_existente_retorna_campo_senha(self):
        Usuario.objects.create_user(
            username=CPF_EXISTENTE, cpf=CPF_EXISTENTE, password=SENHA, tipo_perfil="PACIENTE",
        )
        resposta = self.client.post("/comecar/verificar-cpf/", {"cpf": CPF_EXISTENTE})
        self.assertContains(resposta, "Encontramos sua conta")
        self.assertNotContains(resposta, "Confirme a senha")

    def test_cpf_novo_retorna_campos_de_criacao(self):
        resposta = self.client.post("/comecar/verificar-cpf/", {"cpf": CPF_NOVO})
        self.assertContains(resposta, "Vamos criar a sua agora")
        self.assertContains(resposta, "Confirme a senha")

    def test_cpf_incompleto_nao_quebra(self):
        resposta = self.client.post("/comecar/verificar-cpf/", {"cpf": "123"})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.content, b"")

    def test_cpf_completo_mas_invalido_pede_redigitacao(self):
        resposta = self.client.post("/comecar/verificar-cpf/", {"cpf": "111.111.111-11"})
        self.assertContains(resposta, "não é válido")
        self.assertContains(resposta, "digite de novo")
        self.assertNotContains(resposta, "Confirme a senha")
