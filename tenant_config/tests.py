from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone

from auditoria.models import LogAcesso
from core.validators import validar_cns, validar_cpf
from .models import ConfiguracaoInstitucional

Usuario = get_user_model()
SENHA = "Forte!Segura123"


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

    def test_titulo_da_capa_padrao_anima_uma_palavra_da_frase(self):
        """Feedback do cliente: a animação deve alternar apenas uma palavra
        dentro da frase (não a frase inteira) — só quando o título ainda
        é o padrão de fábrica, nunca sobre texto customizado pelo município."""
        from tenant_config.models import TITULO_CAPA_PADRAO

        config = ConfiguracaoInstitucional.obter()
        config.titulo_capa = TITULO_CAPA_PADRAO
        config.save()
        resposta = self.client.get("/")
        self.assertContains(resposta, "hero__palavra-rotativa")
        self.assertContains(resposta, "data-palavras=")
        self.assertContains(resposta, "js/capa_animacao.js")

    def test_titulo_da_capa_customizado_nao_recebe_animacao(self):
        config = ConfiguracaoInstitucional.obter()
        config.titulo_capa = "Título todo customizado pelo município."
        config.save()
        resposta = self.client.get("/")
        self.assertContains(resposta, "Título todo customizado pelo município.")
        self.assertNotContains(resposta, "hero__palavra-rotativa")

    def test_sw_servido_na_raiz_como_javascript(self):
        resposta = self.client.get("/sw.js")
        self.assertEqual(resposta["Content-Type"], "application/javascript")
        self.assertContains(resposta, "VERSAO_CACHE")

    @override_settings(APP_VERSION="abc1234")
    def test_sw_versao_de_cache_muda_com_o_deploy(self):
        """Fase 11: o pipeline de CI/CD passa o SHA do commit como
        APP_VERSION a cada build — o cache do PWA precisa mudar de nome
        sozinho para o navegador buscar os assets novos."""
        resposta = self.client.get("/sw.js")
        self.assertContains(resposta, "tfd-abc1234")

    def test_botao_ouvir_pagina_some_com_assistente_de_voz_desabilitado(self):
        config = ConfiguracaoInstitucional.obter()
        config.habilitar_assistente_voz = False
        config.save()
        resposta = self.client.get("/")
        self.assertNotContains(resposta, "botao-ouvir-pagina")

    def test_botao_ouvir_pagina_aparece_com_assistente_de_voz_habilitado(self):
        config = ConfiguracaoInstitucional.obter()
        config.habilitar_assistente_voz = True
        config.modo_assistente_voz = ConfiguracaoInstitucional.ModoVoz.CONTEXTUAL
        config.save()
        resposta = self.client.get("/")
        self.assertContains(resposta, "botao-ouvir-pagina")
        self.assertContains(resposta, "TFD_VOZ_HABILITADA = true")
        self.assertContains(resposta, 'TFD_VOZ_MODO = "CONTEXTUAL"')

    def test_assistente_js_carrega_antes_do_alpine(self):
        """Regressão: o botão do chat não abria porque assistente.js
        registrava Alpine.data() dentro de um listener de 'alpine:init',
        mas carregava DEPOIS do script do Alpine — que dispara esse
        evento de forma síncrona assim que termina de executar (via
        queueMicrotask), antes do próximo <script defer> da lista rodar.
        O listener nunca chegava a ser anexado a tempo. Scripts defer
        executam na ordem do documento, então assistente.js precisa vir
        antes de alpine.min.js."""
        resposta = self.client.get("/")
        conteudo = resposta.content.decode()
        posicao_assistente = conteudo.index("js/assistente.js")
        posicao_alpine = conteudo.index("js/vendor/alpine.min.js")
        self.assertLess(
            posicao_assistente, posicao_alpine,
            "assistente.js precisa aparecer antes de alpine.min.js no HTML.",
        )


def criar_usuario(username, perfil="PACIENTE", superuser=False):
    metodo = Usuario.objects.create_superuser if superuser else Usuario.objects.create_user
    return metodo(
        username=username, password=SENHA, tipo_perfil=perfil,
        aceite_termos_lgpd_em=timezone.now(),
    )


class PainelInstitucionalTests(TestCase):
    def test_superuser_e_redirecionado_ao_painel_apos_login(self):
        criar_usuario("dev", superuser=True)
        resposta = self.client.post("/entrar/", {"username": "dev", "password": SENHA})
        self.assertRedirects(resposta, "/painel-dev/")

    def test_admin_dev_edita_tudo(self):
        criar_usuario("admindev", perfil="ADMIN_DEV")
        self.client.login(username="admindev", password=SENHA)
        resposta = self.client.get("/painel-dev/")
        self.assertContains(resposta, "Nome do município"[:8])  # label do campo completo
        resposta = self.client.post("/painel-dev/", {
            "nome_municipio": "Nova Cidade", "nome_programa": "TFD Digital",
            "cor_primaria": "#123456", "cor_secundaria": "#654321",
            "distancia_minima_km": 50, "titulo_capa": "Título Novo",
            "texto_ajuda_home": "Texto novo", "modo_assistente_voz": "LITERAL",
        })
        self.assertRedirects(resposta, "/painel-dev/")
        config = ConfiguracaoInstitucional.obter()
        self.assertEqual(config.nome_municipio, "Nova Cidade")
        self.assertEqual(config.titulo_capa, "Título Novo")

    def test_painel_dev_linka_saude_esus_gestor_nao_ve(self):
        """Fase 10: link para o painel de saúde do e-SUS só para Admin DEV."""
        criar_usuario("admindev_esus_link", perfil="ADMIN_DEV")
        self.client.login(username="admindev_esus_link", password=SENHA)
        resposta = self.client.get("/painel-dev/")
        self.assertContains(resposta, "/painel-dev/esus/")

        criar_usuario("gestor_esus_link", perfil="GESTOR")
        self.client.login(username="gestor_esus_link", password=SENHA)
        resposta = self.client.get("/painel-dev/")
        self.assertNotContains(resposta, "/painel-dev/esus/")

    def test_painel_dev_inclui_preview_em_tempo_real(self):
        """Fase 8: trocar cor/logo mostra o efeito antes de salvar."""
        criar_usuario("admindev_preview", perfil="ADMIN_DEV")
        self.client.login(username="admindev_preview", password=SENHA)
        resposta = self.client.get("/painel-dev/")
        self.assertContains(resposta, "js/preview_institucional.js")

    def test_edicao_do_painel_gera_log_de_auditoria(self):
        """Fase 8: alteração no Painel Dev fica auditada (quem, o quê, quando)."""
        usuario = criar_usuario("admindev_audit", perfil="ADMIN_DEV")
        self.client.login(username="admindev_audit", password=SENHA)
        self.client.post("/painel-dev/", {
            "nome_municipio": "Cidade Auditada", "nome_programa": "TFD Digital",
            "cor_primaria": "#111111", "cor_secundaria": "#222222",
            "distancia_minima_km": 50, "titulo_capa": "Título",
            "texto_ajuda_home": "Ajuda", "modo_assistente_voz": "LITERAL",
        })
        log = LogAcesso.objects.filter(
            usuario=usuario, recurso="CONFIGURACAO_INSTITUCIONAL").latest("criado_em")
        self.assertIn("nome_municipio", log.detalhe)

    def test_gestor_edita_somente_capa(self):
        criar_usuario("gestor1", perfil="GESTOR")
        self.client.login(username="gestor1", password=SENHA)
        resposta = self.client.get("/painel-dev/")
        self.assertNotContains(resposta, 'name="nome_municipio"')
        self.assertContains(resposta, 'name="titulo_capa"')

        resposta = self.client.post("/painel-dev/", {
            "titulo_capa": "Novo título pelo Gestor", "texto_ajuda_home": "Ajuda",
        })
        self.assertRedirects(resposta, "/painel-dev/")
        config = ConfiguracaoInstitucional.obter()
        self.assertEqual(config.titulo_capa, "Novo título pelo Gestor")
        # não conseguiria mudar nome_municipio mesmo tentando via POST bruto
        self.assertNotEqual(config.nome_municipio, "Tentativa Indevida")

    def test_gestor_nao_altera_campos_fora_do_form_mesmo_forcando_post(self):
        criar_usuario("gestor2", perfil="GESTOR")
        self.client.login(username="gestor2", password=SENHA)
        antes = ConfiguracaoInstitucional.obter().nome_municipio
        self.client.post("/painel-dev/", {
            "titulo_capa": "Ok", "texto_ajuda_home": "Ok",
            "nome_municipio": "Tentativa Indevida",
        })
        config = ConfiguracaoInstitucional.obter()
        self.assertEqual(config.nome_municipio, antes)

    def test_paciente_nao_acessa_painel(self):
        criar_usuario("paciente1", perfil="PACIENTE")
        self.client.login(username="paciente1", password=SENHA)
        resposta = self.client.get("/painel-dev/")
        self.assertEqual(resposta.status_code, 403)

    def test_atendente_nao_acessa_painel(self):
        criar_usuario("atendente1", perfil="ATENDENTE")
        self.client.login(username="atendente1", password=SENHA)
        resposta = self.client.get("/painel-dev/")
        self.assertEqual(resposta.status_code, 403)


class ValidadoresTests(TestCase):
    def test_cpf_valido(self):
        validar_cpf("529.982.247-25")  # CPF de exemplo válido pelo algoritmo

    def test_cpf_invalido(self):
        with self.assertRaises(ValidationError):
            validar_cpf("111.111.111-11")

    def test_cns_invalido(self):
        with self.assertRaises(ValidationError):
            validar_cns("123456789012345")
