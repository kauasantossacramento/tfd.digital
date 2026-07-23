import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from agenda import services as agenda_services
from agenda.models import Motorista, PassageiroViagem, Veiculo, ViagemProgramada
from pacientes.models import Paciente
from solicitacoes.models import SolicitacaoTFD

Usuario = get_user_model()
SENHA = "Forte!Segura123"


def criar_perfil(username, perfil):
    return Usuario.objects.create_user(
        username=username, password=SENHA, tipo_perfil=perfil,
        aceite_termos_lgpd_em=timezone.now(),
    )


def criar_paciente(cpf, completo=True):
    usuario = Usuario.objects.create_user(
        username=cpf, cpf=cpf, password=SENHA, aceite_termos_lgpd_em=timezone.now())
    return Paciente.objects.create(
        usuario=usuario, nome_completo=f"Paciente {cpf[-3:]}", cpf=cpf,
        telefone_contato="75999990000", cadastro_completo=completo,
    )


class ModeloAgendaTests(TestCase):
    def setUp(self):
        self.veiculo = Veiculo.objects.create(placa="ABC1D23", modelo="Van", capacidade=2)
        self.motorista = Motorista.objects.create(nome="João Motorista")
        self.viagem = ViagemProgramada.objects.create(
            veiculo=self.veiculo, motorista=self.motorista,
            data=timezone.localdate() + datetime.timedelta(days=3),
            horario_saida=datetime.time.fromisoformat("07:00"), local_embarque="Praça Central",
        )

    def test_vagas_disponiveis_calculada_da_capacidade(self):
        self.assertEqual(self.viagem.vagas_disponiveis, 2)
        paciente = criar_paciente("52998224725")
        PassageiroViagem.objects.create(viagem_programada=self.viagem, paciente=paciente)
        self.assertEqual(self.viagem.vagas_disponiveis, 1)
        self.assertFalse(self.viagem.lotada)

    def test_viagem_fica_lotada_no_limite_da_capacidade(self):
        criar_paciente("52998224725")
        for cpf in ("52998224725", "11144477735"):
            PassageiroViagem.objects.create(viagem_programada=self.viagem, cpf_manual=cpf, nome_manual="X")
        self.assertTrue(self.viagem.lotada)
        self.assertEqual(self.viagem.vagas_disponiveis, 0)


class AdicionarPassageiroServiceTests(TestCase):
    def setUp(self):
        self.veiculo = Veiculo.objects.create(placa="XYZ9A87", capacidade=1)
        self.motorista = Motorista.objects.create(nome="Motorista")
        self.viagem = ViagemProgramada.objects.create(
            veiculo=self.veiculo, motorista=self.motorista,
            data=timezone.localdate() + datetime.timedelta(days=2),
            horario_saida=datetime.time.fromisoformat("08:00"), local_embarque="Terminal",
        )
        self.atendente = criar_perfil("atendente", "ATENDENTE")

    def test_adicionar_de_solicitacao_aprovada_agenda_e_notifica(self):
        paciente = criar_paciente("52998224725")
        solicitacao = SolicitacaoTFD.objects.create(paciente=paciente)
        solicitacao.status = SolicitacaoTFD.Status.APROVADO
        solicitacao.save()
        from solicitacoes import services
        # força o estado aprovado corretamente pela máquina de estados
        solicitacao.status = SolicitacaoTFD.Status.RASCUNHO
        solicitacao.save()
        services.enviar(solicitacao)
        services.iniciar_analise(solicitacao, self.atendente)
        services.aprovar(solicitacao, self.atendente)

        agenda_services.adicionar_passageiro_de_solicitacao(self.viagem, solicitacao, self.atendente)
        solicitacao.refresh_from_db()
        self.assertEqual(solicitacao.status, SolicitacaoTFD.Status.AGENDADO)
        self.assertEqual(self.viagem.passageiros.count(), 1)

    def test_nao_adiciona_sem_vaga(self):
        criar_paciente("52998224725")
        agenda_services.adicionar_passageiro_manual(self.viagem, "Fulano", "52998224725")
        with self.assertRaises(agenda_services.SemVagaDisponivel):
            agenda_services.adicionar_passageiro_manual(self.viagem, "Ciclano", "11144477735")

    def test_manual_vincula_paciente_existente_na_hora(self):
        paciente = criar_paciente("52998224725")
        passageiro = agenda_services.adicionar_passageiro_manual(self.viagem, "Nome Digitado", "52998224725")
        self.assertEqual(passageiro.paciente, paciente)

    def test_manual_sem_conta_fica_pendente_e_depois_vincula(self):
        passageiro = agenda_services.adicionar_passageiro_manual(self.viagem, "Maria Sem Conta", "11144477735")
        self.assertIsNone(passageiro.paciente)

        # a pessoa cria a conta depois, no fluxo "Começar"
        resposta = self.client.post("/comecar/", {
            "nome": "Maria", "sobrenome": "Silva", "cpf": "11144477735",
            "senha": SENHA, "confirmar_senha": SENHA,
            "data_nascimento": "1990-01-01", "nome_mae": "Joana",
        })
        self.assertEqual(resposta.status_code, 302)
        passageiro.refresh_from_db()
        self.assertIsNotNone(passageiro.paciente)
        self.assertEqual(passageiro.paciente.cpf, "11144477735")


class ViewsAgendaTests(TestCase):
    def setUp(self):
        self.atendente = criar_perfil("atendente2", "ATENDENTE")
        self.paciente_usuario_perfil = criar_perfil("52998224725x", "PACIENTE")
        self.client.login(username="atendente2", password=SENHA)

    def test_cadastrar_veiculo(self):
        resposta = self.client.post("/secretaria/veiculos/", {
            "placa": "aaa1b23", "modelo": "Ônibus", "capacidade": "20",
        })
        self.assertRedirects(resposta, "/secretaria/veiculos/")
        self.assertTrue(Veiculo.objects.filter(placa="AAA1B23").exists())

    def test_cadastrar_motorista(self):
        resposta = self.client.post("/secretaria/motoristas/", {
            "nome": "Carlos Silva", "telefone": "75988887777",
        })
        self.assertRedirects(resposta, "/secretaria/motoristas/")
        self.assertTrue(Motorista.objects.filter(nome="Carlos Silva").exists())

    def test_criar_viagem_programada(self):
        veiculo = Veiculo.objects.create(placa="CCC3D45", capacidade=4)
        motorista = Motorista.objects.create(nome="Motorista X")
        amanha = (timezone.localdate() + datetime.timedelta(days=1)).isoformat()
        resposta = self.client.post("/secretaria/viagens/nova/", {
            "veiculo": veiculo.pk, "motorista": motorista.pk,
            "data": amanha, "horario_saida": "07:00",
            "local_embarque": "Praça Central",
        })
        viagem = ViagemProgramada.objects.get()
        self.assertRedirects(resposta, f"/secretaria/viagens/{viagem.pk}/")

    def test_calendario_mostra_viagem_do_mes(self):
        veiculo = Veiculo.objects.create(placa="DDD4E56", capacidade=4)
        motorista = Motorista.objects.create(nome="Motorista Y")
        hoje = timezone.localdate()
        ViagemProgramada.objects.create(
            veiculo=veiculo, motorista=motorista, data=hoje,
            horario_saida=datetime.time.fromisoformat("09:00"), local_embarque="Terminal",
        )
        resposta = self.client.get(f"/secretaria/calendario/?mes={hoje.year}-{hoje.month:02d}")
        self.assertContains(resposta, "DDD4E56")

    def test_manifesto_pdf_gerado(self):
        veiculo = Veiculo.objects.create(placa="EEE5F67", capacidade=4)
        motorista = Motorista.objects.create(nome="Motorista Z")
        viagem = ViagemProgramada.objects.create(
            veiculo=veiculo, motorista=motorista, data=timezone.localdate(),
            horario_saida=datetime.time.fromisoformat("10:00"), local_embarque="Terminal",
        )
        resposta = self.client.get(f"/secretaria/viagens/{viagem.pk}/manifesto.pdf")
        self.assertEqual(resposta["Content-Type"], "application/pdf")
        self.assertTrue(resposta.content.startswith(b"%PDF"))

    def test_paciente_nao_acessa_telas_da_secretaria(self):
        self.client.login(username="52998224725x", password=SENHA)
        for url in ("/secretaria/veiculos/", "/secretaria/motoristas/", "/secretaria/calendario/"):
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_superuser_acessa_tela_de_secretaria(self):
        Usuario.objects.create_superuser(
            username="devuser", password=SENHA, aceite_termos_lgpd_em=timezone.now())
        self.client.login(username="devuser", password=SENHA)
        resposta = self.client.get("/secretaria/veiculos/")
        self.assertEqual(resposta.status_code, 200)


class ConcluirViagensVencidasTests(TestCase):
    def test_viagem_de_ontem_vira_realizada_e_solicitacao_concluida(self):
        from solicitacoes import services

        paciente = criar_paciente("52998224725")
        solicitacao = SolicitacaoTFD.objects.create(paciente=paciente)
        atendente = criar_perfil("atendente3", "ATENDENTE")
        services.enviar(solicitacao)
        services.iniciar_analise(solicitacao, atendente)
        services.aprovar(solicitacao, atendente)

        veiculo = Veiculo.objects.create(placa="FFF6G78", capacidade=4)
        motorista = Motorista.objects.create(nome="Motorista W")
        ontem = timezone.localdate() - datetime.timedelta(days=1)
        viagem = ViagemProgramada.objects.create(
            veiculo=veiculo, motorista=motorista, data=ontem,
            horario_saida=datetime.time.fromisoformat("07:00"), local_embarque="Terminal",
        )
        agenda_services.adicionar_passageiro_de_solicitacao(viagem, solicitacao, atendente)

        total = agenda_services.concluir_viagens_vencidas()

        viagem.refresh_from_db()
        solicitacao.refresh_from_db()
        self.assertEqual(total, 1)
        self.assertEqual(viagem.status, ViagemProgramada.Status.REALIZADA)
        self.assertEqual(solicitacao.status, SolicitacaoTFD.Status.CONCLUIDO)

    def test_viagem_futura_nao_e_afetada(self):
        veiculo = Veiculo.objects.create(placa="GGG7H89", capacidade=4)
        motorista = Motorista.objects.create(nome="Motorista V")
        amanha = timezone.localdate() + datetime.timedelta(days=1)
        viagem = ViagemProgramada.objects.create(
            veiculo=veiculo, motorista=motorista, data=amanha,
            horario_saida=datetime.time.fromisoformat("07:00"), local_embarque="Terminal",
        )
        agenda_services.concluir_viagens_vencidas()
        viagem.refresh_from_db()
        self.assertEqual(viagem.status, ViagemProgramada.Status.AGENDADA)
