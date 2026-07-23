from django.core.cache import cache
from django.db import models

CACHE_KEY_CONFIG = "configuracao_institucional"

# Título padrão da capa — quando o município mantém exatamente este texto
# (não customizou), a home anima uma palavra dele (ver home.html e
# core/views.py::HomeView). Título customizado pelo município sempre
# aparece como texto simples, sem a animação — ela é um tempero do
# padrão, não um comportamento imposto sobre o texto de ninguém.
TITULO_CAPA_PADRAO = (
    "Sua solicitação de Tratamento Fora do Domicílio, de forma "
    "acessível — sem precisar ir até a Secretaria."
)


class ConfiguracaoInstitucional(models.Model):
    """
    Identidade visual e institucional da instância (singleton por município).

    Todo texto/cor/imagem que muda de prefeitura para prefeitura mora aqui —
    nunca no código-fonte (modelo Single-Tenant Físico, seção 1.4 do manual).
    """

    nome_municipio = models.CharField("Nome do município", max_length=120, default="Município")
    nome_programa = models.CharField(
        "Nome do programa", max_length=120, default="TFD Digital", editable=False,
        help_text="Nome fixo do produto (igual em todos os municípios) — não é editável.",
    )
    logo = models.ImageField("Logo da gestão", upload_to="institucional/", blank=True, null=True)
    logo_sistema = models.ImageField(
        "Logo do sistema (substitui a marca padrão)", upload_to="institucional/", blank=True, null=True,
        help_text="Opcional. Sem isso, o header usa a marca padrão do TFD Digital.",
    )
    brasao = models.ImageField("Brasão da prefeitura", upload_to="institucional/", blank=True, null=True)
    banner_capa = models.ImageField(
        "Banner da home", upload_to="institucional/", blank=True, null=True,
        help_text="Foto de fundo do topo da home e das telas de login/cadastro. Opcional.",
    )
    titulo_capa = models.CharField(
        "Título da capa (home)", max_length=200,
        default=TITULO_CAPA_PADRAO,
        help_text="Título grande exibido no topo da home. Editável pela Secretaria (Gestor) e pela KS TEC.",
    )
    cor_primaria = models.CharField("Cor primária (hex)", max_length=7, default="#0B5E3D")
    cor_secundaria = models.CharField("Cor secundária (hex)", max_length=7, default="#1877F2")
    telefone_secretaria = models.CharField("Telefone da secretaria", max_length=20, blank=True)
    endereco_secretaria = models.CharField("Endereço da secretaria", max_length=255, blank=True)
    distancia_minima_km = models.PositiveIntegerField(
        "Distância mínima (km)", default=50,
        help_text="Abaixo disso o sistema exibe aviso educativo de elegibilidade (não bloqueia).",
    )
    habilitar_assistente_voz = models.BooleanField("Habilitar assistente de voz (IA)", default=False)

    class ModoVoz(models.TextChoices):
        LITERAL = "LITERAL", "Leitura literal da tela (TTS sempre ativo)"
        CONTEXTUAL = "CONTEXTUAL", "Instrução contextual dinâmica (explica o passo, não só lê)"

    modo_assistente_voz = models.CharField(
        "Modo do assistente de voz", max_length=12,
        choices=ModoVoz.choices, default=ModoVoz.LITERAL,
        help_text="Literal: lê o texto da tela palavra por palavra. Contextual: explica "
                  "ativamente o que fazer naquele passo (depende de contrato/orçamento do município).",
    )
    texto_ajuda_home = models.TextField(
        "Texto de ajuda da home", blank=True,
        default="Solicite e acompanhe seu Tratamento Fora de Domicílio sem sair de casa.",
    )

    class Meta:
        verbose_name = "Configuração Institucional"
        verbose_name_plural = "Configuração Institucional"

    def __str__(self):
        return f"{self.nome_programa} — {self.nome_municipio}"

    def save(self, *args, **kwargs):
        self.pk = 1  # singleton: qualquer save sobrescreve o registro único
        super().save(*args, **kwargs)
        cache.delete(CACHE_KEY_CONFIG)

    def delete(self, *args, **kwargs):
        cache.delete(CACHE_KEY_CONFIG)
        super().delete(*args, **kwargs)

    @classmethod
    def obter(cls):
        """Retorna a configuração da instância, criando o registro padrão se preciso."""
        config = cache.get(CACHE_KEY_CONFIG)
        if config is None:
            config, _ = cls.objects.get_or_create(pk=1)
            cache.set(CACHE_KEY_CONFIG, config, timeout=None)
        return config
