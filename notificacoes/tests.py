import json

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from . import email, push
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


class EmailServiceTests(TestCase):
    def test_usuario_sem_email_e_no_op_e_nao_quebra(self):
        usuario = criar_usuario("user_sem_email")
        usuario.email = ""
        usuario.save()
        email.enviar_email_para_usuario(usuario, "Título", "Mensagem")
        self.assertEqual(len(mail.outbox), 0)

    def test_usuario_com_email_recebe_mensagem(self):
        usuario = criar_usuario("user_com_email")
        usuario.email = "paciente@example.com"
        usuario.save()
        email.enviar_email_para_usuario(usuario, "Título do aviso", "Corpo da mensagem")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["paciente@example.com"])
        self.assertEqual(mail.outbox[0].subject, "Título do aviso")


class NotificarDespachoAssincronoTests(TestCase):
    def test_notificar_envia_email_via_task_assincrona(self):
        """CELERY_TASK_ALWAYS_EAGER=True em dev/test: .delay() já roda a
        tarefa na hora, então o e-mail deve estar em mail.outbox logo após
        notificar() retornar — sem precisar de worker Celery de verdade."""
        usuario = criar_usuario("user_task")
        usuario.email = "usuario@example.com"
        usuario.save()
        from .services import notificar
        notificar(usuario, "Aviso importante", "Corpo do aviso")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["usuario@example.com"])
