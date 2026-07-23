from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from auditoria.models import LogAcesso
from pacientes.models import Paciente
from solicitacoes import services
from solicitacoes.models import DocumentoAnexo, Especialidade, LaudoMedico, SolicitacaoTFD

Usuario = get_user_model()
SENHA = "Forte!Segura123"


def criar_perfil(username, perfil, cpf=None):
    return Usuario.objects.create_user(
        username=username, cpf=cpf, password=SENHA, tipo_perfil=perfil,
        aceite_termos_lgpd_em=timezone.now(),
    )


@override_settings(MEDIA_ROOT="/tmp/tfd-test-media")
class BackofficeTests(TestCase):
    def setUp(self):
        paciente_usuario = criar_perfil("52998224725", "PACIENTE", cpf="52998224725")
        self.paciente = Paciente.objects.create(
            usuario=paciente_usuario, nome_completo="Maria da Silva",
            data_nascimento="1980-05-05", cadastro_completo=True,
        )
        self.atendente = criar_perfil("atendente", "ATENDENTE")
        self.auditor = criar_perfil("auditor", "AUDITOR")
        self.especialidade = Especialidade.objects.create(nome="Oncologia")
        self.solicitacao = SolicitacaoTFD.objects.create(
            paciente=self.paciente, especialidade=self.especialidade)
        LaudoMedico.objects.create(
            solicitacao=self.solicitacao,
            arquivo_pdf=SimpleUploadedFile("laudo.pdf", b"%PDF-1.4"),
            nome_medico_assistente="Dr. João", crm_medico="123-BA",
            unidade_saude_origem="UBS Centro", data_emissao="2026-01-01",
        )
        services.enviar(self.solicitacao)

    # --- Fila -----------------------------------------------------------
    def test_fila_lista_solicitacoes_nao_rascunho(self):
        self.client.login(username="atendente", password=SENHA)
        resposta = self.client.get("/secretaria/fila/")
        self.assertContains(resposta, self.solicitacao.protocolo)

    def test_filtro_por_status(self):
        self.client.login(username="atendente", password=SENHA)
        resposta = self.client.get("/secretaria/fila/?status=APROVADO")
        self.assertNotContains(resposta, self.solicitacao.protocolo)

    # --- Triagem e restrição de perfil -----------------------------------
    def test_atendente_pode_triar_mas_nao_ve_botao_aprovar(self):
        self.client.login(username="atendente", password=SENHA)
        resposta = self.client.get(f"/secretaria/solicitacao/{self.solicitacao.pk}/")
        self.assertContains(resposta, "Iniciar Análise")
        self.assertNotContains(resposta, ">Aprovar<")

        self.client.post(f"/secretaria/solicitacao/{self.solicitacao.pk}/acao/triar/")
        self.solicitacao.refresh_from_db()
        self.assertEqual(self.solicitacao.status, SolicitacaoTFD.Status.EM_ANALISE)

    def test_atendente_nao_consegue_aprovar_via_post_direto(self):
        services.iniciar_analise(self.solicitacao, self.atendente)
        self.client.login(username="atendente", password=SENHA)
        resposta = self.client.post(f"/secretaria/solicitacao/{self.solicitacao.pk}/acao/aprovar/")
        self.assertEqual(resposta.status_code, 403)
        self.solicitacao.refresh_from_db()
        self.assertEqual(self.solicitacao.status, SolicitacaoTFD.Status.EM_ANALISE)

    def test_auditor_aprova(self):
        services.iniciar_analise(self.solicitacao, self.atendente)
        self.client.login(username="auditor", password=SENHA)
        self.client.post(f"/secretaria/solicitacao/{self.solicitacao.pk}/acao/aprovar/")
        self.solicitacao.refresh_from_db()
        self.assertEqual(self.solicitacao.status, SolicitacaoTFD.Status.APROVADO)

    def test_negar_sem_motivo_bloqueado(self):
        services.iniciar_analise(self.solicitacao, self.atendente)
        self.client.login(username="auditor", password=SENHA)
        self.client.post(f"/secretaria/solicitacao/{self.solicitacao.pk}/acao/negar/", {
            "justificativa": "",
        })
        self.solicitacao.refresh_from_db()
        self.assertEqual(self.solicitacao.status, SolicitacaoTFD.Status.EM_ANALISE)

    def test_negar_com_motivo_registra_e_notifica(self):
        services.iniciar_analise(self.solicitacao, self.atendente)
        self.client.login(username="auditor", password=SENHA)
        self.client.post(f"/secretaria/solicitacao/{self.solicitacao.pk}/acao/negar/", {
            "justificativa": "Distância menor que o mínimo exigido.",
        })
        self.solicitacao.refresh_from_db()
        self.assertEqual(self.solicitacao.status, SolicitacaoTFD.Status.NEGADO)
        self.assertEqual(self.solicitacao.motivo_negativa, "Distância menor que o mínimo exigido.")

    def test_solicitar_documentacao_exige_descricao(self):
        services.iniciar_analise(self.solicitacao, self.atendente)
        self.client.login(username="atendente", password=SENHA)
        resposta = self.client.post(
            f"/secretaria/solicitacao/{self.solicitacao.pk}/acao/pendencia/",
            {"justificativa": ""}, follow=True,
        )
        self.assertContains(resposta, "Descreva exatamente")
        self.solicitacao.refresh_from_db()
        self.assertEqual(self.solicitacao.status, SolicitacaoTFD.Status.EM_ANALISE)

    def test_transicao_invalida_nao_quebra_a_tela(self):
        # ainda em AGUARDANDO_ANALISE — aprovar direto é inválido
        self.client.login(username="auditor", password=SENHA)
        resposta = self.client.post(
            f"/secretaria/solicitacao/{self.solicitacao.pk}/acao/aprovar/", follow=True)
        self.assertContains(resposta, "não é possível")
        self.solicitacao.refresh_from_db()
        self.assertEqual(self.solicitacao.status, SolicitacaoTFD.Status.AGUARDANDO_ANALISE)

    # --- Documentos -------------------------------------------------------
    def test_rejeitar_documento_exige_motivo(self):
        exame = DocumentoAnexo.objects.create(
            solicitacao=self.solicitacao, tipo_documento=DocumentoAnexo.Tipo.EXAME,
            arquivo=SimpleUploadedFile("exame.pdf", b"%PDF-1.4"),
        )
        self.client.login(username="atendente", password=SENHA)
        self.client.post(f"/secretaria/documento/{exame.pk}/validar/", {"decisao": "rejeitado", "motivo": ""})
        exame.refresh_from_db()
        self.assertEqual(exame.status_validacao, DocumentoAnexo.StatusValidacao.PENDENTE)

        self.client.post(f"/secretaria/documento/{exame.pk}/validar/", {
            "decisao": "rejeitado", "motivo": "Foto ilegível",
        })
        exame.refresh_from_db()
        self.assertEqual(exame.status_validacao, DocumentoAnexo.StatusValidacao.REJEITADO)
        self.assertEqual(exame.motivo_rejeicao, "Foto ilegível")

    # --- Auditoria (regra 4.5) --------------------------------------------
    def test_abrir_analise_com_laudo_gera_log_de_acesso(self):
        self.client.login(username="atendente", password=SENHA)
        self.client.get(f"/secretaria/solicitacao/{self.solicitacao.pk}/")
        self.assertTrue(
            LogAcesso.objects.filter(
                usuario=self.atendente, solicitacao=self.solicitacao, recurso="LAUDO_MEDICO",
            ).exists()
        )

    def test_abrir_analise_com_exame_gera_log_de_acesso(self):
        """Fase 9: LogAcesso cobre leitura de laudo E de exames (regra 4.5)."""
        DocumentoAnexo.objects.create(
            solicitacao=self.solicitacao, tipo_documento=DocumentoAnexo.Tipo.EXAME,
            arquivo=SimpleUploadedFile("exame.pdf", b"%PDF-1.4"),
        )
        self.client.login(username="atendente", password=SENHA)
        self.client.get(f"/secretaria/solicitacao/{self.solicitacao.pk}/")
        self.assertTrue(
            LogAcesso.objects.filter(
                usuario=self.atendente, solicitacao=self.solicitacao, recurso="EXAME",
            ).exists()
        )

    # --- RBAC geral --------------------------------------------------------
    def test_paciente_nao_acessa_analise(self):
        self.client.login(username="52998224725", password=SENHA)
        resposta = self.client.get(f"/secretaria/solicitacao/{self.solicitacao.pk}/")
        self.assertEqual(resposta.status_code, 403)
