from django.db import models


class UnidadeReferencia(models.Model):
    """Unidade de saúde de destino do TFD (hospital/clínica de referência)."""

    nome = models.CharField("Nome", max_length=200)
    cidade = models.CharField("Cidade", max_length=120)
    endereco = models.CharField("Endereço", max_length=255, blank=True)
    telefone = models.CharField("Telefone", max_length=20, blank=True)

    class Meta:
        verbose_name = "Unidade de Referência"
        verbose_name_plural = "Unidades de Referência"

    def __str__(self):
        return f"{self.nome} — {self.cidade}"
