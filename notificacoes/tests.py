import json

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from . import push
from .models import DispositivoPush, Notificacao

Usuario = get_user_model()
SENHA = "Forte!Segura123"


def criar_usuario(username):
    return Usuario.objects.create_user(
        username=username, password=SENHA, aceite_termos_lgpd_em=timezone.now())


class RegistrarDispositivoPushViewTests(TestCase):
    def setUp(self):
        self.usuario = criar_usuario("user1")

    def test_usuario_logado_registra_token(self):
        self.client.login(username="user1", password=SENHA)
        resposta = self.client.post(
            "/notificacoes/registrar-dispositivo/",
            data=json.dumps({"token": "token-fcm-abc123"}),
            content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(DispositivoPush.objects.filter(usuario=self.usuario, token="token-fcm-abc123").exists())

    def test_anonimo_nao_registra(self):
        resposta = self.client.post(
            "/notificacoes/registrar-dispositivo/",
            data=json.dumps({"token": "abc"}),
            content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 302)  # redireciona ao login

    def test_token_vazio_rejeitado(self):
        self.client.login(username="user1", password=SENHA)
        resposta = self.client.post(
            "/notificacoes/registrar-dispositivo/",
            data=json.dumps({"token": ""}),
            content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 400)

    def test_reenvio_do_mesmo_token_atualiza_dono(self):
        self.client.login(username="user1", password=SENHA)
        self.client.post("/notificacoes/registrar-dispositivo/",
                         data=json.dumps({"token": "tok-1"}), content_type="application/json")
        outro_usuario = criar_usuario("user2")
        self.client.login(username="user2", password=SENHA)
        self.client.post("/notificacoes/registrar-dispositivo/",
                         data=json.dumps({"token": "tok-1"}), content_type="application/json")
        dispositivo = DispositivoPush.objects.get(token="tok-1")
        self.assertEqual(dispositivo.usuario, outro_usuario)
        self.assertEqual(DispositivoPush.objects.filter(token="tok-1").count(), 1)


class PushServiceTests(TestCase):
    @override_settings(FIREBASE_CREDENTIALS_PATH="")
    def test_sem_credenciais_e_no_op_e_nao_quebra(self):
        usuario = criar_usuario("user3")
        DispositivoPush.objects.create(usuario=usuario, token="tok-x")
        # não deve levantar exceção, mesmo com dispositivo cadastrado
        push.enviar_push_para_usuario(usuario, "Título", "Mensagem")

    def test_notificar_cria_notificacao_mesmo_sem_firebase_configurado(self):
        usuario = criar_usuario("user4")
        from .services import notificar
        notificacao = notificar(usuario, "Oi", "Mensagem de teste")
        self.assertIsInstance(notificacao, Notificacao)
        self.assertEqual(Notificacao.objects.filter(destinatario=usuario).count(), 1)
