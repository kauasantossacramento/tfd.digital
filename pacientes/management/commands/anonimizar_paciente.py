from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from pacientes.services_lgpd import anonimizar_paciente

Usuario = get_user_model()


class Command(BaseCommand):
    help = (
        "Anonimiza os dados pessoais de um paciente a pedido (LGPD, Fase 9). "
        "Irreversível: embaralha nome/CPF/CNS/RG/contato e desativa a conta. "
        "As solicitações e viagens em si são preservadas (guarda de registro "
        "em saúde e estatística de gestão), só deixam de identificar a pessoa."
    )

    def add_arguments(self, parser):
        parser.add_argument("username", help="username (geralmente o CPF) da conta a anonimizar")

    def handle(self, *args, **options):
        try:
            usuario = Usuario.objects.select_related("paciente").get(username=options["username"])
        except Usuario.DoesNotExist:
            raise CommandError(f"Nenhum usuário encontrado com username '{options['username']}'.")
        if not hasattr(usuario, "paciente"):
            raise CommandError("Este usuário não tem cadastro de paciente associado.")

        identificador = anonimizar_paciente(usuario.paciente)
        self.stdout.write(self.style.SUCCESS(
            f"Paciente anonimizado com sucesso. Novo identificador: {identificador}"))
