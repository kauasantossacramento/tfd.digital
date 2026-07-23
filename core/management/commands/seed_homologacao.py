"""Massa de dados fictícios para o ambiente de homologação (Fase 13).

NUNCA rodar em produção — recusa se `settings.DEBUG` for False. Pensado
para popular um banco de homologação vazio antes do roteiro de teste
guiado da Secretaria (ver `docs/roteiro-teste-homologacao.md`): pacientes
com CPFs válidos (mas fictícios), solicitações espalhadas por todos os
status do fluxo, frota, itinerários e viagens já programadas.

Uso: python manage.py seed_homologacao
"""
import datetime

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

Usuario = get_user_model()
SENHA_PADRAO = "Homolog!2026"


def _cpf_valido(base9: str) -> str:
    """Gera um CPF fictício mas com dígitos verificadores válidos, a
    partir dos 9 primeiros números — mesmo algoritmo de core/validators.py."""
    def digito(numeros, peso_inicial):
        soma = sum(int(n) * peso for n, peso in zip(numeros, range(peso_inicial, 1, -1)))
        resto = (soma * 10) % 11
        return "0" if resto == 10 else str(resto)

    d1 = digito(base9, 10)
    d2 = digito(base9 + d1, 11)
    return base9 + d1 + d2


PACIENTES_FICTICIOS = [
    # (nome, dias_de_idade_aprox_em_anos, pcd, base9_do_cpf)
    ("Maria Aparecida Souza", 68, False, "111111112"),
    ("José Carlos Oliveira", 74, False, "111111113"),
    ("Ana Paula Ferreira", 35, False, "111111114"),
    ("João Batista Santos", 45, True, "111111115"),
    ("Francisca das Chagas Lima", 81, False, "111111116"),
    ("Antônio Pereira Costa", 29, False, "111111117"),
    ("Raimunda Nonata Alves", 58, False, "111111118"),
    ("Sebastião Rodrigues", 16, False, "111111119"),
    ("Luzia Helena Barbosa", 62, True, "111111121"),
    ("Manoel Messias Cardoso", 39, False, "111111122"),
    ("Cícera Regina Nascimento", 71, False, "111111123"),
    ("Pedro Henrique Almeida", 8, False, "111111124"),
]


class Command(BaseCommand):
    help = "Popula o banco com dados fictícios para homologação (Fase 13). Recusa rodar sem DEBUG=True."

    def handle(self, *args, **options):
        from django.conf import settings
        if not settings.DEBUG:
            raise CommandError(
                "Recusado: DEBUG=False. Este comando é só para ambiente de homologação/dev, "
                "nunca produção.")

        self.stdout.write("Configurando identidade institucional de homologação...")
        self._config_institucional()

        self.stdout.write("Criando servidores da Secretaria...")
        atendente, auditor, gestor = self._criar_servidores()

        self.stdout.write("Criando frota, motoristas e itinerário...")
        veiculo, motorista, itinerario = self._criar_frota()

        self.stdout.write("Criando pacientes fictícios...")
        pacientes = self._criar_pacientes()

        self.stdout.write("Criando solicitações em vários estágios do fluxo...")
        total_solicitacoes = self._criar_solicitacoes(pacientes, atendente, auditor, gestor)

        self.stdout.write("Programando viagens...")
        total_viagens = self._criar_viagens(veiculo, motorista, itinerario, pacientes)

        self.stdout.write(self.style.SUCCESS(
            f"\nPronto! {len(pacientes)} pacientes, {total_solicitacoes} solicitações, "
            f"{total_viagens} viagens programadas.\n"
            f"Login da Secretaria: atendente_homolog / auditor_homolog / gestor_homolog "
            f"— senha '{SENHA_PADRAO}' para todos.\n"
            "Veja docs/roteiro-teste-homologacao.md para o passo a passo guiado."
        ))

    def _config_institucional(self):
        from tenant_config.models import ConfiguracaoInstitucional

        config = ConfiguracaoInstitucional.obter()
        config.nome_municipio = "Valença (Homologação)"
        config.telefone_secretaria = "(75) 3641-2233"
        config.endereco_secretaria = "Praça Municipal, 100 — Centro"
        from tenant_config.models import TITULO_CAPA_PADRAO
        config.titulo_capa = TITULO_CAPA_PADRAO  # mantém a animação de palavra rotativa na home
        config.save()

    def _criar_servidores(self):
        atendente, _ = Usuario.objects.update_or_create(
            username="atendente_homolog",
            defaults={"tipo_perfil": "ATENDENTE", "first_name": "Carla",
                      "last_name": "Atendente", "aceite_termos_lgpd_em": timezone.now()},
        )
        atendente.set_password(SENHA_PADRAO)
        atendente.save()

        auditor, _ = Usuario.objects.update_or_create(
            username="auditor_homolog",
            defaults={"tipo_perfil": "AUDITOR", "first_name": "Dr. Roberto",
                      "last_name": "Auditor", "aceite_termos_lgpd_em": timezone.now()},
        )
        auditor.set_password(SENHA_PADRAO)
        auditor.save()

        gestor, _ = Usuario.objects.update_or_create(
            username="gestor_homolog",
            defaults={"tipo_perfil": "GESTOR", "first_name": "Fernanda",
                      "last_name": "Gestora", "aceite_termos_lgpd_em": timezone.now()},
        )
        gestor.set_password(SENHA_PADRAO)
        gestor.save()

        return atendente, auditor, gestor

    def _criar_frota(self):
        from agenda.models import Itinerario, Motorista, Veiculo

        veiculo, _ = Veiculo.objects.get_or_create(
            placa="HOM1A23", defaults={"modelo": "Sprinter", "capacidade": 12})
        motorista, _ = Motorista.objects.get_or_create(
            nome="Carlos Eduardo Motorista", defaults={"telefone": "75988887777"})
        itinerario, _ = Itinerario.objects.get_or_create(
            nome="Itinerário 1 — Hospital Regional de Homologação",
            defaults={
                "ponto_partida_padrao": "Praça Municipal",
                "paradas_padrao": "UBS Centro\nUBS Bairro Novo",
            },
        )
        return veiculo, motorista, itinerario

    def _criar_pacientes(self):
        from pacientes.models import Paciente

        hoje = timezone.localdate()
        pacientes = []
        for nome, idade, pcd, base9 in PACIENTES_FICTICIOS:
            cpf = _cpf_valido(base9)
            usuario, _ = Usuario.objects.update_or_create(
                username=cpf,
                defaults={"cpf": cpf, "tipo_perfil": "PACIENTE", "aceite_termos_lgpd_em": timezone.now()},
            )
            usuario.set_password(SENHA_PADRAO)
            usuario.save()
            nascimento = hoje.replace(year=hoje.year - idade)
            paciente, _ = Paciente.objects.update_or_create(
                usuario=usuario,
                defaults={
                    "nome_completo": nome, "data_nascimento": nascimento, "cpf": cpf,
                    "cartao_sus": _cns_valido(base9), "eh_pcd": pcd,
                    "cidade": "Valença", "uf": "BA", "telefone_contato": "75999990000",
                    "cadastro_completo": True,
                },
            )
            pacientes.append(paciente)
        return pacientes

    def _criar_solicitacoes(self, pacientes, atendente, auditor, gestor):
        from solicitacoes import services
        from solicitacoes.models import Especialidade, SolicitacaoTFD, TipoTratamento

        especialidade = Especialidade.objects.first()
        tipo = TipoTratamento.objects.first()
        total = 0

        # Um paciente em cada estágio principal do fluxo — cobre o
        # roteiro de teste guiado sem precisar criar dados na hora.
        estagios = [
            "AGUARDANDO_ANALISE", "EM_ANALISE", "DOCUMENTACAO_PENDENTE",
            "APROVADO", "AGENDADO", "CONCLUIDO", "NEGADO", "RASCUNHO",
        ]
        for paciente, estagio in zip(pacientes, estagios):
            if paciente.solicitacoes.exists():
                total += 1
                continue
            solicitacao = SolicitacaoTFD.objects.create(
                paciente=paciente, especialidade=especialidade, tipo_tratamento=tipo,
                cidade_destino="Salvador",
            )
            if estagio == "RASCUNHO":
                total += 1
                continue
            services.enviar(solicitacao, autor=paciente.usuario)
            if estagio == "AGUARDANDO_ANALISE":
                total += 1
                continue
            services.iniciar_analise(solicitacao, atendente)
            if estagio == "EM_ANALISE":
                total += 1
                continue
            if estagio == "DOCUMENTACAO_PENDENTE":
                services.solicitar_documentacao(
                    solicitacao, atendente, "Falta a foto legível do laudo médico.")
                total += 1
                continue
            if estagio == "NEGADO":
                services.negar(solicitacao, auditor, "Distância menor que o mínimo exigido pelo município.")
                total += 1
                continue
            services.aprovar(solicitacao, auditor)
            if estagio == "APROVADO":
                total += 1
                continue
            services.agendar(solicitacao, gestor, descricao_viagem="Viagem marcada — veja os detalhes no app.")
            if estagio == "AGENDADO":
                total += 1
                continue
            services.concluir(solicitacao)
            total += 1
        return total

    def _criar_viagens(self, veiculo, motorista, itinerario, pacientes):
        from agenda import services as agenda_services
        from agenda.models import ViagemProgramada

        total = 0
        amanha = timezone.localdate() + datetime.timedelta(days=1)
        semana_que_vem = timezone.localdate() + datetime.timedelta(days=8)

        for data in (amanha, semana_que_vem):
            viagem, criada = ViagemProgramada.objects.get_or_create(
                veiculo=veiculo, motorista=motorista, data=data,
                defaults={
                    "horario_saida": datetime.time(6, 30),
                    "local_embarque": itinerario.ponto_partida_padrao,
                    "itinerario": itinerario,
                    "paradas": itinerario.paradas_padrao,
                    "previsao_retorno": datetime.time(18, 0),
                },
            )
            if criada:
                total += 1
                for paciente in pacientes[:3]:
                    try:
                        agenda_services.adicionar_passageiro_manual(
                            viagem, paciente.nome_completo, paciente.cpf, paciente.telefone_contato)
                    except agenda_services.SemVagaDisponivel:
                        break
        return total


def _cns_valido(base9: str) -> str:
    """CNS fictício de 15 dígitos que passa no algoritmo de validação
    (soma ponderada divisível por 11) — só para preencher o campo de
    forma plausível na homologação, não é um CNS real."""
    base = (base9 + "000000")[:14]
    for ultimo in range(10):
        candidato = base + str(ultimo)
        soma = sum(int(candidato[i]) * (15 - i) for i in range(15))
        if soma % 11 == 0:
            return candidato
    return base + "0"
