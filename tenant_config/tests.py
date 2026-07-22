from django.core.exceptions import ValidationError
from django.test import TestCase

from core.validators import validar_cns, validar_cpf
from .models import ConfiguracaoInstitucional


class ConfiguracaoInstitucionalTests(TestCase):
    def test_singleton_sempre_pk_1(self):
        a = ConfiguracaoInstitucional.obter()
        b = ConfiguracaoInstitucional(nome_municipio="Valença")
        b.save()
        self.assertEqual(b.pk, 1)
        self.assertEqual(ConfiguracaoInstitucional.objects.count(), 1)
        self.assertEqual(a.pk, b.pk)

    def test_cor_alterada_reflete_no_html(self):
        config = ConfiguracaoInstitucional.obter()
        config.cor_primaria = "#AB1234"
        config.save()
        resposta = self.client.get("/")
        self.assertContains(resposta, "--tenant-cor-primaria: #AB1234")

    def test_manifest_dinamico_reflete_configuracao(self):
        config = ConfiguracaoInstitucional.obter()
        config.nome_programa = "TFD Valença Digital"
        config.cor_primaria = "#0B5E3D"
        config.save()
        resposta = self.client.get("/manifest.json")
        dados = resposta.json()
        self.assertEqual(dados["short_name"], "TFD Valença Digital")
        self.assertEqual(dados["theme_color"], "#0B5E3D")
        self.assertEqual(dados["display"], "standalone")

    def test_home_renderiza_com_sprite_e_rodape_kstec(self):
        resposta = self.client.get("/")
        self.assertContains(resposta, "icon-cartao-sus")  # sprite inline presente
        self.assertContains(resposta, "ks-tec-logo.png")  # assinatura no rodapé
        self.assertContains(resposta, "62.501.281/0001-13")

    def test_sw_servido_na_raiz_como_javascript(self):
        resposta = self.client.get("/sw.js")
        self.assertEqual(resposta["Content-Type"], "application/javascript")
        self.assertContains(resposta, "VERSAO_CACHE")


class ValidadoresTests(TestCase):
    def test_cpf_valido(self):
        validar_cpf("529.982.247-25")  # CPF de exemplo válido pelo algoritmo

    def test_cpf_invalido(self):
        with self.assertRaises(ValidationError):
            validar_cpf("111.111.111-11")

    def test_cns_invalido(self):
        with self.assertRaises(ValidationError):
            validar_cns("123456789012345")
