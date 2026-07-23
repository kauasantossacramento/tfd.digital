from django import forms

from .models import ConfiguracaoInstitucional

CAMPOS_CAPA = ("banner_capa", "titulo_capa", "texto_ajuda_home")

CAMPOS_COMPLETOS = (
    "nome_municipio", "logo", "logo_sistema", "brasao",
    "cor_primaria", "cor_secundaria",
    "telefone_secretaria", "endereco_secretaria",
    "distancia_minima_km", "habilitar_assistente_voz", "modo_assistente_voz",
) + CAMPOS_CAPA


class ConfiguracaoInstitucionalForm(forms.ModelForm):
    """Formulário do Painel do Desenvolvedor (seção Fase 8 do manual).

    Restrito a `CAMPOS_CAPA` para o Gestor (edita só o conteúdo da capa da
    home) e a `CAMPOS_COMPLETOS` para Admin DEV/superuser (identidade
    visual inteira) — desvio pontual da RBAC da seção 5, pedido pelo
    cliente, registrado no DESENVOLVIMENTO.md.
    """

    class Meta:
        model = ConfiguracaoInstitucional
        fields = CAMPOS_COMPLETOS
        widgets = {
            "cor_primaria": forms.TextInput(attrs={"type": "color"}),
            "cor_secundaria": forms.TextInput(attrs={"type": "color"}),
        }

    def __init__(self, *args, somente_capa=False, **kwargs):
        super().__init__(*args, **kwargs)
        if somente_capa:
            for nome in list(self.fields):
                if nome not in CAMPOS_CAPA:
                    del self.fields[nome]
