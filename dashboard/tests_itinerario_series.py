import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from agenda.models import (
    Itinerario,
    Motorista,
    PassageiroViagem,
    RecorrenciaTransporte,
    SerieViagemRecorrente,
    Veiculo,
    ViagemProgramada,
)
from pacientes.models import Paciente

Usuario = get_user_model()
SENHA = "Forte!Segura123"


def criar_perfil(username, perfil):
    return Usuario.objects.create_user(
        username=username, password=SENHA, tipo_perfil=perfil,
        aceite_termos_lgpd_em=timezone.now(),
    )


def criar_paciente(cpf):
    usuario = Usuario.objects.create_user(
        username=cpf, cpf=cpf, password=SENHA, aceite_termos_lgpd_em=timezone.now())
    return Paciente.objects.create(
        usuario=usuario, nome_completo=f"Paciente {cpf[-3:]}", cpf=cpf,
        telefone_contato="75999990000", cadastro_completo=True,
    )


class ItinerarioViewTests(TestCase):
    def setUp(self):
        self.atendente = criar_perfil("atendente_it", "ATENDENTE")
        self.client.login(username="atendente_it", password=SENHA)

    def test_cadastrar_itinerario(self):
        resposta = self.client.post("/secretaria/itinerarios/", {
            "nome": "Itinerário 1 — Hospital Regional",
            "ponto_partida_padrao": "Praça Central",
            "paradas_padrao": "UBS Centro\nBairro Novo",
        })
        self.assertRedirects(resposta, "/secretaria/itinerarios/")
        itinerario = Itinerario.objects.get()
        self.assertEqual(itinerario.nome, "Itinerário 1 — Hospital Regional")

    def test_nome_com_aspas_nao_quebra_o_wizard_de_viagem(self):
        """Fase 9: itinerarios_json vai para dentro do atributo x-data do
        wizard de nova viagem — sem escapar, um nome com aspas quebraria o
        atributo e injetaria HTML/JS na tela da Secretaria (stored XSS)."""
        Itinerario.objects.create(
            nome='Rota" onmouseover="alert(1)', ponto_partida_padrao="Centro")
        resposta = self.client.get("/secretaria/viagens/nova/")
        conteudo = resposta.content.decode()
        self.assertNotIn('Rota" onmouseover="alert(1)', conteudo)
        self.assertIn("&quot;", conteudo)


class CriarViagemComItinerarioTests(TestCase):
    def setUp(self):
        self.atendente = criar_perfil("atendente_cv", "ATENDENTE")
        self.veiculo = Veiculo.objects.create(placa="ITI1A23", capacidade=4)
        self.motorista = Motorista.objects.create(nome="Motorista Itinerário")
        self.itinerario = Itinerario.objects.create(nome="Itinerário 1", ponto_partida_padrao="Praça Central")
        self.client.login(username="atendente_cv", password=SENHA)

    def test_criar_viagem_com_paradas_e_previsao_retorno(self):
        amanha = (timezone.localdate() + datetime.timedelta(days=1)).isoformat()
        resposta = self.client.post("/secretaria/viagens/nova/", {
            "veiculo": self.veiculo.pk, "motorista": self.motorista.pk,
            "data": amanha, "horario_saida": "07:00",
            "local_embarque": "Praça Central", "itinerario": self.itinerario.pk,
            "paradas": "UBS Centro\nBairro Novo", "previsao_retorno": "18:00",
        })
        viagem = ViagemProgramada.objects.get()
        self.assertRedirects(resposta, f"/secretaria/viagens/{viagem.pk}/")
        self.assertEqual(viagem.itinerario, self.itinerario)
        self.assertEqual(viagem.lista_paradas, ["UBS Centro", "Bairro Novo"])
        self.assertEqual(viagem.previsao_retorno, datetime.time(18, 0))

    def test_pdf_com_itinerario_gerado(self):
        viagem = ViagemProgramada.objects.create(
            veiculo=self.veiculo, motorista=self.motorista, data=timezone.localdate(),
            horario_saida=datetime.time(7, 0), local_embarque="Praça Central",
            itinerario=self.itinerario, paradas="UBS Centro\nBairro Novo",
            previsao_retorno=datetime.time(18, 0),
        )
        resposta = self.client.get(f"/secretaria/viagens/{viagem.pk}/manifesto.pdf")
        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(resposta.content.startswith(b"%PDF"))


class EditarViagemViewTests(TestCase):
    def setUp(self):
        self.atendente = criar_perfil("atendente_ev", "ATENDENTE")
        self.veiculo = Veiculo.objects.create(placa="EDT1A23", capacidade=4)
        self.outro_veiculo = Veiculo.objects.create(placa="EDT2B34", capacidade=6)
        self.motorista = Motorista.objects.create(nome="Motorista Original")
        self.viagem = ViagemProgramada.objects.create(
            veiculo=self.veiculo, motorista=self.motorista, data=timezone.localdate(),
            horario_saida=datetime.time(7, 0), local_embarque="Praça Central",
        )
        self.client.login(username="atendente_ev", password=SENHA)

    def test_editar_viagem_atualiza_dados(self):
        resposta = self.client.post(f"/secretaria/viagens/{self.viagem.pk}/editar/", {
            "veiculo": self.outro_veiculo.pk, "motorista": self.motorista.pk,
            "horario_saida": "08:30", "local_embarque": "Terminal Novo",
            "paradas": "Parada A", "previsao_retorno": "17:00",
        })
        self.assertRedirects(resposta, f"/secretaria/viagens/{self.viagem.pk}/")
        self.viagem.refresh_from_db()
        self.assertEqual(self.viagem.veiculo, self.outro_veiculo)
        self.assertEqual(self.viagem.local_embarque, "Terminal Novo")
        self.assertEqual(self.viagem.lista_paradas, ["Parada A"])

    def test_editar_notifica_passageiro_com_conta(self):
        paciente = criar_paciente("52998224725")
        PassageiroViagem.objects.create(viagem_programada=self.viagem, paciente=paciente)
        self.client.post(f"/secretaria/viagens/{self.viagem.pk}/editar/", {
            "veiculo": self.veiculo.pk, "motorista": self.motorista.pk,
            "horario_saida": "09:00", "local_embarque": "Novo Local",
        })
        from notificacoes.models import Notificacao
        self.assertTrue(
            Notificacao.objects.filter(destinatario=paciente.usuario, titulo__icontains="itinerário").exists()
            or Notificacao.objects.filter(destinatario=paciente.usuario).exists()
        )


class SerieRecorrenteViewTests(TestCase):
    def setUp(self):
        self.atendente = criar_perfil("atendente_serie", "ATENDENTE")
        self.veiculo = Veiculo.objects.create(placa="SRV1A23", capacidade=4)
        self.motorista = Motorista.objects.create(nome="Motorista Série View")
        self.client.login(username="atendente_serie", password=SENHA)

    def test_criar_serie_gera_ocorrencias(self):
        hoje = timezone.localdate().isoformat()
        resposta = self.client.post("/secretaria/series/", {
            "nome": "Terças — Regional", "dia_semana": "1",
            "veiculo": self.veiculo.pk, "motorista": self.motorista.pk,
            "itinerario": "", "horario_saida": "07:00", "previsao_retorno": "18:00",
            "local_embarque": "Praça Central", "data_inicio": hoje,
        })
        serie = SerieViagemRecorrente.objects.get()
        self.assertRedirects(resposta, f"/secretaria/series/{serie.pk}/")
        self.assertTrue(ViagemProgramada.objects.filter(serie=serie).exists())

    def test_adicionar_e_remover_recorrencia_de_paciente(self):
        serie = SerieViagemRecorrente.objects.create(
            nome="Série X", veiculo=self.veiculo, motorista=self.motorista,
            dia_semana=SerieViagemRecorrente.DiaSemana.QUARTA,
            horario_saida=datetime.time(7, 0), local_embarque="Centro",
            data_inicio=timezone.localdate(),
        )
        paciente = criar_paciente("52998224725")
        resposta = self.client.post(f"/secretaria/series/{serie.pk}/recorrencia/adicionar/", {
            "cpf": "529.982.247-25",
        })
        self.assertRedirects(resposta, f"/secretaria/series/{serie.pk}/")
        recorrencia = RecorrenciaTransporte.objects.get()
        self.assertEqual(recorrencia.paciente, paciente)

        resposta = self.client.post(
            f"/secretaria/series/{serie.pk}/recorrencia/{recorrencia.pk}/remover/")
        self.assertRedirects(resposta, f"/secretaria/series/{serie.pk}/")
        self.assertFalse(RecorrenciaTransporte.objects.exists())

    def test_aplicar_serie_futuras_via_view(self):
        serie = SerieViagemRecorrente.objects.create(
            nome="Série Y", veiculo=self.veiculo, motorista=self.motorista,
            dia_semana=SerieViagemRecorrente.DiaSemana.QUINTA,
            horario_saida=datetime.time(7, 0), local_embarque="Centro",
            data_inicio=timezone.localdate(),
        )
        from agenda import services as agenda_services
        agenda_services.gerar_ocorrencias_recorrentes(semanas_a_frente=2)

        novo_veiculo = Veiculo.objects.create(placa="SRV2B34", capacidade=8)
        self.client.post(f"/secretaria/series/{serie.pk}/", {
            "veiculo": novo_veiculo.pk, "motorista": self.motorista.pk,
            "horario_saida": "07:00", "local_embarque": "Centro", "itinerario": "",
        })
        resposta = self.client.post(f"/secretaria/series/{serie.pk}/aplicar-futuras/")
        self.assertRedirects(resposta, f"/secretaria/series/{serie.pk}/")
        ocorrencia = ViagemProgramada.objects.filter(serie=serie).first()
        self.assertEqual(ocorrencia.veiculo, novo_veiculo)

    def test_paciente_nao_acessa_series(self):
        criar_perfil("paciente_serie", "PACIENTE")
        self.client.login(username="paciente_serie", password=SENHA)
        self.assertEqual(self.client.get("/secretaria/series/").status_code, 403)
        self.assertEqual(self.client.get("/secretaria/itinerarios/").status_code, 403)
