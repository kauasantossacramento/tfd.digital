from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

Usuario = get_user_model()

CPF_VALIDO = "52998224725"  # válido pelo algoritmo, uso exclusivo em testes
SENHA = "Forte!Segura123"


def criar_usuario(perfil="PACIENTE", cpf=CPF_VALIDO, aceitou_lgpd=True, **extra):
    usuario = Usuario.objects.create_user(
        username=cpf, cpf=cpf, password=SENHA, tipo_perfil=perfil,
        aceite_termos_lgpd_em=timezone.now() if aceitou_lgpd else None,
        **extra,
    )
    return usuario


class LoginTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_login_por_cpf_com_mascara(self):
        criar_usuario()
        resposta = self.client.post(
            "/entrar/", {"username": "529.982.247-25", "password": SENHA}
        )
        self.assertRedirects(resposta, "/cadastro-paciente/")

    def test_bloqueio_apos_5_tentativas(self):
        criar_usuario()
        for _ in range(5):
            self.client.post("/entrar/", {"username": CPF_VALIDO, "password": "errada"})
        # 6ª tentativa: mesmo com a senha certa, está bloqueado
        resposta = self.client.post("/entrar/", {"username": CPF_VALIDO, "password": SENHA})
        self.assertContains(resposta, "Muitas tentativas")

    def test_login_zera_contador_de_falhas(self):
        criar_usuario()
        for _ in range(3):
            self.client.post("/entrar/", {"username": CPF_VALIDO, "password": "errada"})
        resposta = self.client.post("/entrar/", {"username": CPF_VALIDO, "password": SENHA})
        self.assertRedirects(resposta, "/cadastro-paciente/")


class AceiteLGPDTests(TestCase):
    def test_sem_aceite_qualquer_tela_redireciona_para_termos(self):
        criar_usuario(aceitou_lgpd=False)
        self.client.login(username=CPF_VALIDO, password=SENHA)
        resposta = self.client.get("/")
        self.assertRedirects(resposta, "/termos/")

    def test_aceite_registra_data_hora(self):
        usuario = criar_usuario(aceitou_lgpd=False)
        self.client.login(username=CPF_VALIDO, password=SENHA)
        antes = timezone.now()
        self.client.post("/termos/", {"aceito": "sim"})
        usuario.refresh_from_db()
        self.assertIsNotNone(usuario.aceite_termos_lgpd_em)
        self.assertGreaterEqual(usuario.aceite_termos_lgpd_em, antes)
        self.assertFalse(usuario.primeiro_acesso)

    def test_post_sem_marcar_checkbox_nao_aceita(self):
        usuario = criar_usuario(aceitou_lgpd=False)
        self.client.login(username=CPF_VALIDO, password=SENHA)
        self.client.post("/termos/", {})
        usuario.refresh_from_db()
        self.assertIsNone(usuario.aceite_termos_lgpd_em)


class RBACTests(TestCase):
    def test_paciente_recebe_403_no_backoffice(self):
        criar_usuario(perfil="PACIENTE")
        self.client.login(username=CPF_VALIDO, password=SENHA)
        resposta = self.client.get("/secretaria/")
        self.assertEqual(resposta.status_code, 403)

    def test_atendente_acessa_backoffice(self):
        criar_usuario(perfil="ATENDENTE", cpf="15350946056")
        self.client.login(username="15350946056", password=SENHA)
        resposta = self.client.get("/secretaria/")
        self.assertEqual(resposta.status_code, 200)

    def test_anonimo_e_redirecionado_ao_login(self):
        resposta = self.client.get("/secretaria/")
        self.assertEqual(resposta.status_code, 302)
        self.assertIn("/entrar/", resposta.url)


class CadastroTests(TestCase):
    def test_cadastro_cria_paciente_e_exige_lgpd(self):
        resposta = self.client.post("/cadastro/", {
            "first_name": "Maria",
            "last_name": "Silva",
            "cpf": "529.982.247-25",
            "telefone": "75 99999-0000",
            "email": "",
            "password1": SENHA,
            "password2": SENHA,
        })
        self.assertRedirects(resposta, "/termos/")
        usuario = Usuario.objects.get(username=CPF_VALIDO)
        self.assertEqual(usuario.tipo_perfil, "PACIENTE")
        self.assertIsNone(usuario.aceite_termos_lgpd_em)

    def test_cadastro_rejeita_cpf_invalido(self):
        resposta = self.client.post("/cadastro/", {
            "first_name": "Maria", "last_name": "Silva",
            "cpf": "111.111.111-11", "telefone": "75 99999-0000",
            "password1": SENHA, "password2": SENHA,
        })
        self.assertContains(resposta, "CPF inválido")
