import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from agenda.models import Motorista, Veiculo, ViagemProgramada
from pacientes.models import Paciente
from solicitacoes import services
from solicitacoes.models import SolicitacaoTFD
from tenant_config.models import ConfiguracaoInstitucional

Usuario = get_user_model()
SENHA = "Forte!Segura123"


def criar_perfil(username, perfil, superuser=False):
    metodo = Usuario.objects.create_superuser if superuser else Usuario.objects.create_user
    return metodo(
        username=username, password=SENHA, tipo_perfil=perfil,
        aceite_termos_lgpd_em=timezone.now(),
    )


def criar_paciente(cpf, completo=True):
    usuario = Usuario.objects.create_user(
        username=cpf, cpf=cpf, password=SENHA, aceite_termos_lgpd_em=timezone.now())
    return Paciente.objects.create(
        usuario=usuario, nome_completo=f"Paciente {cpf[-3:]}", cpf=cpf,
        cadastro_completo=completo,
    )


class SecretariaDashboardTests(TestCase):
    def setUp(self):
        self.atendente = criar_perfil("atendente_dash", "ATENDENTE")
        self.gestor = criar_perfil("gestor_dash", "GESTOR")

    def test_login_redireciona_para_dashboard(self):
        resposta = self.client.post("/entrar/", {"username": "atendente_dash", "password": SENHA})
        self.assertRedirects(resposta, "/secretaria/")

    def test_dashboard_mostra_kpis(self):
        criar_paciente("52998224725")
        self.client.login(username="atendente_dash", password=SENHA)
        resposta = self.client.get("/secretaria/")
        self.assertContains(resposta, "Solicitaç")
        self.assertContains(resposta, "cadastrado")

    def test_gestor_ve_botao_editar_capa_atendente_nao(self):
        self.client.login(username="gestor_dash", password=SENHA)
        resposta = self.client.get("/secretaria/")
        self.assertContains(resposta, "Editar capa da home")

        self.client.login(username="atendente_dash", password=SENHA)
        resposta = self.client.get("/secretaria/")
        self.assertNotContains(resposta, "Editar capa da home")

    def test_editar_capa_via_modal_redireciona_ao_dashboard(self):
        self.client.login(username="gestor_dash", password=SENHA)
        resposta = self.client.post("/painel-dev/", {
            "titulo_capa": "Novo título via modal", "texto_ajuda_home": "Ajuda",
            "next": "/secretaria/",
        })
        self.assertRedirects(resposta, "/secretaria/")
        config = ConfiguracaoInstitucional.obter()
        self.assertEqual(config.titulo_capa, "Novo título via modal")

    def test_fila_continua_acessivel_na_nova_url(self):
        self.client.login(username="atendente_dash", password=SENHA)
        resposta = self.client.get("/secretaria/fila/")
        self.assertEqual(resposta.status_code, 200)

    def test_paciente_nao_acessa_dashboard(self):
        criar_perfil("paciente_dash", "PACIENTE")
        self.client.login(username="paciente_dash", password=SENHA)
        self.assertEqual(self.client.get("/secretaria/").status_code, 403)


class PendentesAnaliseTests(TestCase):
    def setUp(self):
        self.atendente = criar_perfil("atendente_pend", "ATENDENTE")
        self.paciente = criar_paciente("52998224725")
        self.solicitacao = SolicitacaoTFD.objects.create(paciente=self.paciente)
        services.enviar(self.solicitacao)
        self.client.login(username="atendente_pend", password=SENHA)

    def test_lista_apenas_pendentes(self):
        aprovada_paciente = criar_paciente("11144477735")
        aprovada = SolicitacaoTFD.objects.create(paciente=aprovada_paciente)
        services.enviar(aprovada)
        services.iniciar_analise(aprovada, self.atendente)
        services.aprovar(aprovada, self.atendente)

        resposta = self.client.get("/secretaria/pendentes/")
        self.assertContains(resposta, self.solicitacao.protocolo)
        self.assertNotContains(resposta, aprovada.protocolo)

    def test_dados_do_modal_incluem_protocolo_e_paciente(self):
        resposta = self.client.get("/secretaria/pendentes/")
        self.assertContains(resposta, self.paciente.nome_completo)
        self.assertContains(resposta, self.solicitacao.protocolo)

    def test_nome_com_aspas_nao_quebra_o_atributo_x_data(self):
        """Fase 9: nome_completo vem do cadastro do próprio cidadão — sem
        escapar, um nome com aspas quebraria o atributo x-data e injetaria
        HTML/JS na tela da Secretaria (stored XSS)."""
        payload_paciente = criar_paciente("11122233396")
        payload_paciente.nome_completo = 'Maria" onmouseover="alert(1)'
        payload_paciente.save()
        solicitacao_payload = SolicitacaoTFD.objects.create(paciente=payload_paciente)
        services.enviar(solicitacao_payload)

        resposta = self.client.get("/secretaria/pendentes/")
        conteudo = resposta.content.decode()
        self.assertNotIn('Maria" onmouseover="alert(1)', conteudo)
        self.assertIn("&quot;", conteudo)


class CriarViagemInlineTests(TestCase):
    def setUp(self):
        self.atendente = criar_perfil("atendente_wiz", "ATENDENTE")
        self.client.login(username="atendente_wiz", password=SENHA)

    def test_cria_viagem_com_veiculo_e_motorista_novos_na_mesma_submissao(self):
        amanha = (timezone.localdate() + datetime.timedelta(days=1)).isoformat()
        resposta = self.client.post("/secretaria/viagens/nova/", {
            "veiculo": "novo", "novo_veiculo_placa": "wiz1a23", "novo_veiculo_modelo": "Van", "novo_veiculo_capacidade": "6",
            "motorista": "novo", "novo_motorista_nome": "Motorista Inline", "novo_motorista_telefone": "75988887777",
            "data": amanha, "horario_saida": "07:00", "local_embarque": "Praça Central",
        })
        viagem = ViagemProgramada.objects.get()
        self.assertRedirects(resposta, f"/secretaria/viagens/{viagem.pk}/")
        self.assertEqual(viagem.veiculo.placa, "WIZ1A23")
        self.assertEqual(viagem.motorista.nome, "Motorista Inline")
        self.assertTrue(Veiculo.objects.filter(placa="WIZ1A23").exists())
        self.assertTrue(Motorista.objects.filter(nome="Motorista Inline").exists())

    def test_veiculo_novo_sem_placa_bloqueia(self):
        amanha = (timezone.localdate() + datetime.timedelta(days=1)).isoformat()
        resposta = self.client.post("/secretaria/viagens/nova/", {
            "veiculo": "novo", "novo_veiculo_placa": "",
            "motorista": "novo", "novo_motorista_nome": "Motorista X",
            "data": amanha, "horario_saida": "07:00", "local_embarque": "Centro",
        }, follow=True)
        self.assertContains(resposta, "Informe a placa")
        self.assertFalse(ViagemProgramada.objects.exists())

    def test_botoes_voltar_nunca_disparam_validacao_de_avanco(self):
        """Regressão: 'Voltar' chamava avancar(), que bloqueava sair de uma
        etapa incompleta — inclusive para trás. 'Voltar' deve sempre usar
        voltar(), que nunca valida a etapa atual."""
        resposta = self.client.get("/secretaria/viagens/nova/")
        conteudo = resposta.content.decode()
        self.assertNotIn('@click="avancar(1)">Voltar', conteudo)
        self.assertNotIn('@click="avancar(2)">Voltar', conteudo)
        self.assertNotIn('@click="avancar(3)">Voltar', conteudo)
        self.assertNotIn('@click="avancar(4)">Voltar', conteudo)
        self.assertIn('@click="voltar(1)">Voltar', conteudo)
        self.assertIn('@click="voltar(2)">Voltar', conteudo)
        self.assertIn('@click="voltar(3)">Voltar', conteudo)
        self.assertIn('@click="voltar(4)">Voltar', conteudo)

    def test_placa_duplicada_nao_crasha_e_mostra_erro(self):
        Veiculo.objects.create(placa="DUP1A23", capacidade=4)
        amanha = (timezone.localdate() + datetime.timedelta(days=1)).isoformat()
        resposta = self.client.post("/secretaria/viagens/nova/", {
            "veiculo": "novo", "novo_veiculo_placa": "dup1a23",
            "motorista": "novo", "novo_motorista_nome": "Motorista X",
            "data": amanha, "horario_saida": "07:00", "local_embarque": "Centro",
        })
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Já existe um veículo cadastrado")
        self.assertEqual(ViagemProgramada.objects.count(), 0)

    def test_capacidade_invalida_nao_crasha_e_mostra_erro(self):
        amanha = (timezone.localdate() + datetime.timedelta(days=1)).isoformat()
        resposta = self.client.post("/secretaria/viagens/nova/", {
            "veiculo": "novo", "novo_veiculo_placa": "cap9x99", "novo_veiculo_capacidade": "abc",
            "motorista": "novo", "novo_motorista_nome": "Motorista X",
            "data": amanha, "horario_saida": "07:00", "local_embarque": "Centro",
        })
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "capacidade válida")
        self.assertFalse(ViagemProgramada.objects.exists())

    def test_erro_em_etapa_posterior_preserva_dados_ja_preenchidos(self):
        resposta = self.client.post("/secretaria/viagens/nova/", {
            "veiculo": "novo", "novo_veiculo_placa": "pre1a23", "novo_veiculo_modelo": "Van",
            "motorista": "novo", "novo_motorista_nome": "",
            "data": "", "horario_saida": "07:00", "local_embarque": "Centro",
        })
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Informe o nome do novo motorista")
        self.assertContains(resposta, "novoVeiculoPlaca: 'PRE1A23'")
        self.assertContains(resposta, 'value="Van"')
        self.assertFalse(ViagemProgramada.objects.exists())


class RelatorioSecretariaViewTests(TestCase):
    def setUp(self):
        self.atendente = criar_perfil("atendente_rel", "ATENDENTE")
        self.client.login(username="atendente_rel", password=SENHA)

    def test_relatorio_viagens_gera_pdf(self):
        resposta = self.client.get("/secretaria/relatorios.pdf")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta["Content-Type"], "application/pdf")

    def test_relatorio_solicitacoes_gera_pdf(self):
        resposta = self.client.get("/secretaria/relatorios.pdf?tipo=solicitacoes")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta["Content-Type"], "application/pdf")

    def test_datas_invertidas_nao_quebram(self):
        resposta = self.client.get(
            "/secretaria/relatorios.pdf?inicio=2026-01-31&fim=2026-01-01")
        self.assertEqual(resposta.status_code, 200)

    def test_datas_invalidas_caem_no_padrao_sem_quebrar(self):
        resposta = self.client.get("/secretaria/relatorios.pdf?inicio=lixo&fim=tambem-lixo")
        self.assertEqual(resposta.status_code, 200)

    def test_paciente_nao_acessa_relatorio(self):
        criar_perfil("paciente_rel", "PACIENTE")
        self.client.login(username="paciente_rel", password=SENHA)
        self.assertEqual(self.client.get("/secretaria/relatorios.pdf").status_code, 403)

    def test_widget_relatorios_aparece_no_dashboard(self):
        resposta = self.client.get("/secretaria/")
        self.assertContains(resposta, "Relatórios")
        self.assertContains(resposta, "/secretaria/relatorios.pdf")
