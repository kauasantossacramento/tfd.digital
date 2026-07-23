from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from agenda.models import Veiculo, Viagem
from pacientes.models import Paciente
from solicitacoes.models import SolicitacaoTFD

Usuario = get_user_model()
SENHA = "Forte!Segura123"


def criar_perfil(username, perfil):
    return Usuario.objects.create_user(
        username=username, password=SENHA, tipo_perfil=perfil,
        aceite_termos_lgpd_em=timezone.now(),
    )


def criar_viagem(veiculo, cpf, hora="07:00"):
    usuario = Usuario.objects.create_user(
        username=cpf, cpf=cpf, password=SENHA, aceite_termos_lgpd_em=timezone.now())
    paciente = Paciente.objects.create(
        usuario=usuario, nome_completo=f"Paciente {cpf[-3:]}",
        telefone_contato="75999990000", cadastro_completo=True,
    )
    solicitacao = SolicitacaoTFD.objects.create(paciente=paciente)
    return Viagem.objects.create(
        solicitacao=solicitacao, data_viagem=timezone.localdate(),
        horario_saida=hora, local_embarque="Praça Central",
        veiculo=veiculo, status_viagem=Viagem.StatusViagem.AGENDADA,
    )


class ViagensPorVeiculoTests(TestCase):
    def setUp(self):
        self.atendente = criar_perfil("atendente", "ATENDENTE")
        self.paciente_usuario = criar_perfil("52998224725", "PACIENTE")
        self.veiculo = Veiculo.objects.create(placa="ABC1D23", modelo="Van", capacidade=8)
        self.client.login(username="atendente", password=SENHA)

    def test_lista_passageiros_do_veiculo_na_data(self):
        viagem = criar_viagem(self.veiculo, "11144477735")
        hoje = timezone.localdate().isoformat()
        resposta = self.client.get(f"/secretaria/viagens-por-veiculo/?veiculo={self.veiculo.pk}&data={hoje}")
        self.assertContains(resposta, viagem.solicitacao.protocolo)
        self.assertContains(resposta, "Paciente 735")

    def test_veiculo_sem_passageiros_mostra_vazio(self):
        hoje = timezone.localdate().isoformat()
        resposta = self.client.get(f"/secretaria/viagens-por-veiculo/?veiculo={self.veiculo.pk}&data={hoje}")
        self.assertContains(resposta, "Nenhum passageiro alocado")

    def test_manifesto_pdf_gerado_com_sucesso(self):
        criar_viagem(self.veiculo, "85321649006")
        hoje = timezone.localdate().isoformat()
        resposta = self.client.get(f"/secretaria/viagens-por-veiculo/{self.veiculo.pk}/manifesto.pdf?data={hoje}")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta["Content-Type"], "application/pdf")
        self.assertTrue(resposta.content.startswith(b"%PDF"))

    def test_paciente_nao_acessa_viagens_por_veiculo(self):
        self.client.login(username="52998224725", password=SENHA)
        resposta = self.client.get("/secretaria/viagens-por-veiculo/")
        self.assertEqual(resposta.status_code, 403)


class HistoricoViagensTests(TestCase):
    def setUp(self):
        self.atendente = criar_perfil("atendente2", "ATENDENTE")
        self.veiculo_a = Veiculo.objects.create(placa="AAA1111", capacidade=4)
        self.veiculo_b = Veiculo.objects.create(placa="BBB2222", capacidade=4)
        self.client.login(username="atendente2", password=SENHA)

    def test_lista_viagens_de_todos_os_veiculos(self):
        v1 = criar_viagem(self.veiculo_a, "11144477735")
        v2 = criar_viagem(self.veiculo_b, "85321649006")
        resposta = self.client.get("/secretaria/historico-viagens/")
        self.assertContains(resposta, v1.solicitacao.protocolo)
        self.assertContains(resposta, v2.solicitacao.protocolo)

    def test_filtro_por_veiculo(self):
        v1 = criar_viagem(self.veiculo_a, "11144477735")
        v2 = criar_viagem(self.veiculo_b, "85321649006")
        resposta = self.client.get(f"/secretaria/historico-viagens/?veiculo={self.veiculo_a.pk}")
        self.assertContains(resposta, v1.solicitacao.protocolo)
        self.assertNotContains(resposta, v2.solicitacao.protocolo)

    def test_filtro_por_nome_paciente(self):
        criar_viagem(self.veiculo_a, "11144477735")
        v2 = criar_viagem(self.veiculo_b, "85321649006")
        resposta = self.client.get(f"/secretaria/historico-viagens/?paciente={v2.solicitacao.paciente.nome_completo}")
        self.assertContains(resposta, v2.solicitacao.protocolo)
