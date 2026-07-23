import datetime

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.utils import timezone

from pacientes.models import Paciente

from . import services
from .models import (
    Itinerario,
    Motorista,
    PassageiroViagem,
    RecorrenciaTransporte,
    SerieViagemRecorrente,
    Veiculo,
    ViagemProgramada,
)

Usuario = get_user_model()
SENHA = "Forte!Segura123"


def criar_paciente(cpf):
    usuario = Usuario.objects.create_user(
        username=cpf, cpf=cpf, password=SENHA, aceite_termos_lgpd_em=timezone.now())
    return Paciente.objects.create(
        usuario=usuario, nome_completo=f"Paciente {cpf[-3:]}", cpf=cpf,
        telefone_contato="75999990000", cadastro_completo=True,
    )


def proxima_data_para_dia_semana(dia_semana, a_partir_de=None):
    base = a_partir_de or timezone.localdate()
    deslocamento = (dia_semana - base.weekday()) % 7
    return base + datetime.timedelta(days=deslocamento)


class SerieViagemRecorrenteTests(TestCase):
    def setUp(self):
        self.veiculo = Veiculo.objects.create(placa="SER1A23", capacidade=3)
        self.motorista = Motorista.objects.create(nome="Motorista Série")
        self.itinerario = Itinerario.objects.create(
            nome="Itinerário 1 — Hospital Regional",
            ponto_partida_padrao="Praça Central",
            paradas_padrao="UBS Centro\nBairro Novo",
        )
        hoje = timezone.localdate()
        self.serie = SerieViagemRecorrente.objects.create(
            nome="Terças — Hospital Regional",
            itinerario=self.itinerario,
            veiculo=self.veiculo, motorista=self.motorista,
            dia_semana=SerieViagemRecorrente.DiaSemana.TERCA,
            horario_saida=datetime.time(7, 0),
            local_embarque="Praça Central",
            previsao_retorno=datetime.time(18, 0),
            data_inicio=hoje,
        )

    def test_gera_ocorrencias_nas_proximas_semanas(self):
        total = services.gerar_ocorrencias_recorrentes(semanas_a_frente=4)
        self.assertGreaterEqual(total, 3)
        ocorrencias = ViagemProgramada.objects.filter(serie=self.serie)
        for ocorrencia in ocorrencias:
            self.assertEqual(ocorrencia.data.weekday(), SerieViagemRecorrente.DiaSemana.TERCA)
            self.assertEqual(ocorrencia.itinerario, self.itinerario)
            self.assertEqual(ocorrencia.veiculo, self.veiculo)

    def test_geracao_e_idempotente(self):
        services.gerar_ocorrencias_recorrentes(semanas_a_frente=4)
        total_existente = ViagemProgramada.objects.filter(serie=self.serie).count()
        total_segunda_chamada = services.gerar_ocorrencias_recorrentes(semanas_a_frente=4)
        self.assertEqual(total_segunda_chamada, 0)
        self.assertEqual(ViagemProgramada.objects.filter(serie=self.serie).count(), total_existente)

    def test_paciente_recorrente_e_adicionado_automaticamente(self):
        paciente = criar_paciente("52998224725")
        RecorrenciaTransporte.objects.create(paciente=paciente, serie=self.serie)
        services.gerar_ocorrencias_recorrentes(semanas_a_frente=2)
        primeira_ocorrencia = ViagemProgramada.objects.filter(serie=self.serie).order_by("data").first()
        nomes = [p.nome_exibicao for p in primeira_ocorrencia.passageiros.all()]
        self.assertIn(paciente.nome_completo, nomes)

    def test_recorrencia_respeita_vagas(self):
        veiculo_pequeno = Veiculo.objects.create(placa="SER2B34", capacidade=1)
        serie_pequena = SerieViagemRecorrente.objects.create(
            nome="Série Pequena", veiculo=veiculo_pequeno, motorista=self.motorista,
            dia_semana=SerieViagemRecorrente.DiaSemana.QUARTA,
            horario_saida=datetime.time(7, 0), local_embarque="Centro",
            data_inicio=timezone.localdate(),
        )
        p1 = criar_paciente("52998224725")
        p2 = criar_paciente("11144477735")
        RecorrenciaTransporte.objects.create(paciente=p1, serie=serie_pequena)
        RecorrenciaTransporte.objects.create(paciente=p2, serie=serie_pequena)
        services.gerar_ocorrencias_recorrentes(semanas_a_frente=1)
        primeira = ViagemProgramada.objects.filter(serie=serie_pequena).order_by("data").first()
        self.assertEqual(primeira.passageiros.count(), 1)  # só coube 1 (capacidade=1)

    def test_editar_ocorrencia_marca_personalizada(self):
        services.gerar_ocorrencias_recorrentes(semanas_a_frente=2)
        ocorrencia = ViagemProgramada.objects.filter(serie=self.serie).order_by("data").first()
        outro_veiculo = Veiculo.objects.create(placa="SER3C45", capacidade=5)
        services.editar_viagem(ocorrencia, {"veiculo": outro_veiculo}, notificar=False)
        ocorrencia.refresh_from_db()
        self.assertTrue(ocorrencia.personalizada)
        self.assertEqual(ocorrencia.veiculo, outro_veiculo)

    def test_aplicar_serie_as_futuras_pula_personalizadas(self):
        services.gerar_ocorrencias_recorrentes(semanas_a_frente=4)
        ocorrencias = list(ViagemProgramada.objects.filter(serie=self.serie).order_by("data"))
        primeira, segunda = ocorrencias[0], ocorrencias[1]

        outro_veiculo_pontual = Veiculo.objects.create(placa="SER4D56", capacidade=2)
        services.editar_viagem(primeira, {"veiculo": outro_veiculo_pontual}, notificar=False)

        novo_veiculo_serie = Veiculo.objects.create(placa="SER5E67", capacidade=8)
        self.serie.veiculo = novo_veiculo_serie
        self.serie.save()
        total_atualizadas = services.aplicar_serie_as_futuras(self.serie)

        primeira.refresh_from_db()
        segunda.refresh_from_db()
        # a personalizada NÃO foi sobrescrita
        self.assertEqual(primeira.veiculo, outro_veiculo_pontual)
        # a não-personalizada recebeu o novo veículo da série
        self.assertEqual(segunda.veiculo, novo_veiculo_serie)
        self.assertGreaterEqual(total_atualizadas, 1)

    def test_serie_com_data_fim_nao_gera_alem_do_prazo(self):
        hoje = timezone.localdate()
        serie_curta = SerieViagemRecorrente.objects.create(
            nome="Série Curta", veiculo=self.veiculo, motorista=self.motorista,
            dia_semana=SerieViagemRecorrente.DiaSemana.SEXTA,
            horario_saida=datetime.time(8, 0), local_embarque="Centro",
            data_inicio=hoje, data_fim=hoje + datetime.timedelta(days=10),
        )
        services.gerar_ocorrencias_recorrentes(semanas_a_frente=8)
        ocorrencias = ViagemProgramada.objects.filter(serie=serie_curta)
        for ocorrencia in ocorrencias:
            self.assertLessEqual(ocorrencia.data, hoje + datetime.timedelta(days=10))
        self.assertLessEqual(ocorrencias.count(), 2)


class LembreteViagemD1Tests(TestCase):
    def setUp(self):
        self.veiculo = Veiculo.objects.create(placa="LEM1A23", capacidade=4)
        self.motorista = Motorista.objects.create(nome="Motorista Lembrete")
        self.paciente = criar_paciente("52998224725")
        self.paciente.usuario.email = "paciente@example.com"
        self.paciente.usuario.save()

    def _criar_viagem(self, data, status=ViagemProgramada.Status.AGENDADA):
        return ViagemProgramada.objects.create(
            veiculo=self.veiculo, motorista=self.motorista, data=data,
            horario_saida=datetime.time(7, 0), local_embarque="Praça Central", status=status,
        )

    def test_notifica_apenas_passageiros_da_viagem_de_amanha(self):
        amanha = timezone.localdate() + datetime.timedelta(days=1)
        depois_de_amanha = amanha + datetime.timedelta(days=1)
        viagem_amanha = self._criar_viagem(amanha)
        viagem_depois = self._criar_viagem(depois_de_amanha)
        PassageiroViagem.objects.create(viagem_programada=viagem_amanha, paciente=self.paciente)
        PassageiroViagem.objects.create(viagem_programada=viagem_depois, paciente=self.paciente)

        total = services.enviar_lembretes_viagens_amanha()

        self.assertEqual(total, 1)
        self.assertEqual(len(mail.outbox), 1)
        viagem_amanha.refresh_from_db()
        viagem_depois.refresh_from_db()
        self.assertTrue(viagem_amanha.lembrete_enviado)
        self.assertFalse(viagem_depois.lembrete_enviado)

    def test_e_idempotente_nao_duplica_lembrete(self):
        amanha = timezone.localdate() + datetime.timedelta(days=1)
        viagem = self._criar_viagem(amanha)
        PassageiroViagem.objects.create(viagem_programada=viagem, paciente=self.paciente)

        services.enviar_lembretes_viagens_amanha()
        total_segunda_chamada = services.enviar_lembretes_viagens_amanha()

        self.assertEqual(total_segunda_chamada, 0)
        self.assertEqual(len(mail.outbox), 1)

    def test_ignora_viagem_cancelada(self):
        amanha = timezone.localdate() + datetime.timedelta(days=1)
        viagem = self._criar_viagem(amanha, status=ViagemProgramada.Status.CANCELADA)
        PassageiroViagem.objects.create(viagem_programada=viagem, paciente=self.paciente)

        total = services.enviar_lembretes_viagens_amanha()

        self.assertEqual(total, 0)
        self.assertEqual(len(mail.outbox), 0)
