import datetime

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from agenda.models import Motorista, PassageiroViagem, Veiculo, ViagemProgramada
from pacientes.models import Paciente
from solicitacoes import services
from solicitacoes.models import DocumentoAnexo, SolicitacaoTFD

Usuario = get_user_model()
SENHA = "Forte!Segura123"


@override_settings(MEDIA_ROOT="/tmp/tfd-test-media")
class PainelPacienteTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="52998224725", cpf="52998224725", password=SENHA,
            aceite_termos_lgpd_em=timezone.now(),
        )
        self.paciente = Paciente.objects.create(
            usuario=self.usuario, nome_completo="Maria da Silva",
            data_nascimento="1980-05-05", cadastro_completo=True,
        )
        self.atendente = Usuario.objects.create_user(
            username="atendente", password=SENHA, tipo_perfil="ATENDENTE",
            aceite_termos_lgpd_em=timezone.now(),
        )
        self.solicitacao = SolicitacaoTFD.objects.create(paciente=self.paciente)
        services.enviar(self.solicitacao)
        self.client.login(username="52998224725", password=SENHA)

    def test_painel_nunca_mostra_status_tecnico(self):
        resposta = self.client.get("/painel/")
        self.assertNotContains(resposta, "AGUARDANDO_ANALISE")
        self.assertContains(resposta, "Na fila de análise")
        self.assertContains(resposta, self.solicitacao.protocolo)

    def test_reenvio_substitui_apenas_o_documento(self):
        exame = DocumentoAnexo.objects.create(
            solicitacao=self.solicitacao,
            tipo_documento=DocumentoAnexo.Tipo.EXAME,
            arquivo=SimpleUploadedFile("exame.pdf", b"%PDF-1.4"),
        )
        outro = DocumentoAnexo.objects.create(
            solicitacao=self.solicitacao,
            tipo_documento=DocumentoAnexo.Tipo.EXAME,
            arquivo=SimpleUploadedFile("outro.pdf", b"%PDF-1.4"),
            status_validacao=DocumentoAnexo.StatusValidacao.VALIDO,
        )
        services.iniciar_analise(self.solicitacao, self.atendente)
        exame.status_validacao = DocumentoAnexo.StatusValidacao.REJEITADO
        exame.motivo_rejeicao = "Foto cortada"
        exame.save()
        services.solicitar_documentacao(self.solicitacao, self.atendente, "Reenvie o exame.")

        self.client.post(f"/documento/{exame.pk}/reenviar/", {
            "arquivo": SimpleUploadedFile("exame-novo.pdf", b"%PDF-1.4 novo"),
        })
        exame.refresh_from_db()
        outro.refresh_from_db()
        self.solicitacao.refresh_from_db()
        self.assertEqual(exame.status_validacao, DocumentoAnexo.StatusValidacao.PENDENTE)
        self.assertEqual(exame.motivo_rejeicao, "")
        # o outro documento não foi tocado
        self.assertEqual(outro.status_validacao, DocumentoAnexo.StatusValidacao.VALIDO)
        # sem mais rejeitados → volta automaticamente para análise
        self.assertEqual(self.solicitacao.status, SolicitacaoTFD.Status.EM_ANALISE)

    def test_paciente_nao_reenvia_documento_de_outro(self):
        exame = DocumentoAnexo.objects.create(
            solicitacao=self.solicitacao,
            tipo_documento=DocumentoAnexo.Tipo.EXAME,
            arquivo=SimpleUploadedFile("exame.pdf", b"%PDF-1.4"),
        )
        intruso = Usuario.objects.create_user(
            username="15350946056", cpf="15350946056", password=SENHA,
            aceite_termos_lgpd_em=timezone.now(),
        )
        Paciente.objects.create(usuario=intruso, cadastro_completo=True)
        self.client.login(username="15350946056", password=SENHA)
        resposta = self.client.post(f"/documento/{exame.pk}/reenviar/", {
            "arquivo": SimpleUploadedFile("x.pdf", b"%PDF-1.4"),
        })
        self.assertEqual(resposta.status_code, 404)

    def test_meus_dados_atualiza_endereco_sem_wizard(self):
        resposta = self.client.post("/painel/meus-dados/", {
            "cep": "45400-000", "logradouro": "Rua Nova", "numero": "5",
            "bairro": "Centro", "cidade": "Valença", "uf": "BA",
            "telefone_contato": "75 98888-7777",
        })
        self.assertRedirects(resposta, "/painel/")
        self.paciente.refresh_from_db()
        self.assertEqual(self.paciente.logradouro, "Rua Nova")
        # cadastro continua completo, wizard não foi reaberto
        self.assertTrue(self.paciente.cadastro_completo)

    def test_atendente_nao_acessa_painel_de_paciente(self):
        self.client.login(username="atendente", password=SENHA)
        resposta = self.client.get("/painel/")
        self.assertEqual(resposta.status_code, 403)

    def test_kpi_sem_viagens_mostra_estado_vazio(self):
        resposta = self.client.get("/painel/")
        self.assertContains(resposta, "Nenhum TFD confirmado para você neste momento.")
        self.assertContains(resposta, ">0<")  # 0 viagens realizadas

    _contador_placa = 0

    def _criar_viagem_programada(self, data, status=ViagemProgramada.Status.AGENDADA, horario="07:30", local="Praça Central"):
        type(self)._contador_placa += 1
        veiculo = Veiculo.objects.create(placa=f"AAA{self._contador_placa:04d}", capacidade=4)
        motorista = Motorista.objects.create(nome="Motorista Teste")
        return ViagemProgramada.objects.create(
            veiculo=veiculo, motorista=motorista, data=data,
            horario_saida=datetime.time.fromisoformat(horario), local_embarque=local, status=status,
        )

    def test_kpi_proxima_viagem_futura_aparece(self):
        amanha = timezone.localdate() + datetime.timedelta(days=1)
        viagem = self._criar_viagem_programada(amanha)
        PassageiroViagem.objects.create(
            viagem_programada=viagem, solicitacao=self.solicitacao, paciente=self.paciente)
        resposta = self.client.get("/painel/")
        self.assertContains(resposta, "Praça Central")
        self.assertNotContains(resposta, "Nenhum TFD confirmado")

    def test_kpi_conta_apenas_viagens_realizadas(self):
        ontem = timezone.localdate() - datetime.timedelta(days=1)
        outra_solicitacao = SolicitacaoTFD.objects.create(paciente=self.paciente)
        viagem_realizada = self._criar_viagem_programada(ontem, status=ViagemProgramada.Status.REALIZADA)
        PassageiroViagem.objects.create(
            viagem_programada=viagem_realizada, solicitacao=outra_solicitacao, paciente=self.paciente)
        viagem_cancelada = self._criar_viagem_programada(ontem, status=ViagemProgramada.Status.CANCELADA)
        PassageiroViagem.objects.create(
            viagem_programada=viagem_cancelada, solicitacao=self.solicitacao, paciente=self.paciente)
        resposta = self.client.get("/painel/")
        self.assertContains(resposta, ">1<")  # só a REALIZADA conta
