from .models import ConfiguracaoInstitucional


def configuracao_institucional(request):
    """Disponibiliza a identidade do município em todos os templates como `config`."""
    return {"config": ConfiguracaoInstitucional.obter()}
