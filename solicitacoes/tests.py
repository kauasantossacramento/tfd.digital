from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from notificacoes.models import Notificacao
from pacientes.models import Paciente

from . import services
from .models import DocumentoAnexo, Especialidade, LaudoMedico, SolicitacaoTFD, TipoTratamento

Usuario = get_user_model()
Status = SolicitacaoTFD.Status


def criar_paciente(cpf="52998224725", completo=True):
    usuario = Usuario.objects.create_user(
        username=cpf, cpf=cpf, password="Forte!Segura123",
        aceite_termos_lgpd_em=timezone.now(),
    )
    return Paciente.objects.create(
        usuario=usuario, nome_completo="Maria da Silva",
        data_nascimento="1980-05-05", cidade="Valença",
        cadastro_completo=completo,
    )


def criar_atendente():
    return Usuario.objects.create_user(
        username="atendente", password="Forte!Segura123",
        tipo_perfil="ATENDENTE", aceite_termos_lgpd_em=timezone.now(),
    )


class MaquinaDeEstadosTests(TestCase):
    def setUp(self):
        self.paciente = criar_paciente()
        self.atendente = criar_atendente()
        self.solicitacao = SolicitacaoTFD.objects.create(paciente=self.paciente)

    def test_protocolo_gerado_automaticamente(self):
        ano = timezone.now().year
        self.assertRegex(self.solicitacao.protocolo, rf"^TFD-{ano}-\d{{6}}$")
        outra = SolicitacaoTFD.objects.create(paciente=self.paciente)
        self.assertNotEqual(self.solicitacao.protocolo, outra.protocolo)

    def test_nao_pula_de_rascunho_para_aprovado(self):
        with self.assertRaises(services.TransicaoInvalida):
            services.aprovar(self.solicitacao, autor=self.atendente)

    def test_fluxo_feliz_completo(self):
        services.enviar(self.solicitacao)
        services.iniciar_analise(self.solicitacao, self.atendente)
        services.aprovar(self.solicitacao, self.atendente)
        services.agendar(self.solicitacao, self.atendente)
        services.concluir(self.solicitacao)
        self.assertEqual(self.solicitacao.status, Status.CONCLUIDO)
        # 5 transições → 5 eventos de timeline
        self.assertEqual(self.solicitacao.historico.count(), 5)

    def test_concluido_e_terminal(self):
        services.enviar(self.solicitacao)
        services.iniciar_analise(self.solicitacao, self.atendente)
        services.aprovar(self.solicitacao, self.atendente)
        services.agendar(self.solicitacao, self.atendente)
        services.concluir(self.solicitacao)
        with self.assertRaises(services.TransicaoInvalida):
            services.cancelar(self.solicitacao)

    def test_negar_exige_motivo(self):
        services.enviar(self.solicitacao)
        with self.assertRaises(ValueError):
            services.negar(self.solicitacao, self.atendente, "")

    def test_pendencia_e_reenvio(self):
        services.enviar(self.solicitacao)
        services.iniciar_analise(self.solicitacao, self.atendente)
        services.solicitar_documentacao(
            self.solicitacao, self.atendente, "A foto do laudo está cortada.")
        self.assertEqual(self.solicitacao.status, Status.DOCUMENTACAO_PENDENTE)
        self.assertEqual(self.solicitacao.pendencia_descricao, "A foto do laudo está cortada.")
        services.reenviar_documentacao(self.solicitacao)
        self.assertEqual(self.solicitacao.status, Status.EM_ANALISE)
        self.assertEqual(self.solicitacao.pendencia_descricao, "")

    def test_transicao_gera_notificacao_em_linguagem_simples(self):
        services.enviar(self.solicitacao)
        notificacao = Notificacao.objects.get(destinatario=self.paciente.usuario)
        self.assertIn(self.solicitacao.protocolo, notificacao.mensagem)
        # nunca o nome técnico do status
        self.assertNotIn("AGUARDANDO_ANALISE", notificacao.mensagem)

    def test_timeline_em_linguagem_simples(self):
        services.enviar(self.solicitacao)
        evento = self.solicitacao.historico.first()
        self.assertNotIn("AGUARDANDO_ANALISE", evento.descricao)
        self.assertIn("protocolo", evento.descricao.lower())

    def test_detalhe_traz_instrucao_de_voz_quando_pendente(self):
        """Fase 7 completa: a tela de acompanhamento ganha uma instrução de
        voz específica quando o status é DOCUMENTACAO_PENDENTE."""
        services.enviar(self.solicitacao)
        services.iniciar_analise(self.solicitacao, self.atendente)
        services.solicitar_documentacao(self.solicitacao, self.atendente, "Falta o laudo.")
        self.client.login(username=self.paciente.usuario.username, password="Forte!Segura123")
        resposta = self.client.get(f"/solicitacao/{self.solicitacao.pk}/")
        self.assertContains(resposta, "data-instrucao-voz=")
        self.assertContains(resposta, "volta automaticamente para análise")


@override_settings(MEDIA_ROOT="/tmp/tfd-test-media")
class WizardSolicitacaoTests(TestCase):
    def setUp(self):
        self.paciente = criar_paciente()
        self.especialidade = Especialidade.objects.create(nome="Oncologia")
        self.tipo = TipoTratamento.objects.create(nome="Consulta")
        self.client.login(username="52998224725", password="Forte!Segura123")

    def _rascunho(self):
        self.client.get("/solicitacao/nova/")
        return SolicitacaoTFD.objects.get(paciente=self.paciente)

    def test_nova_solicitacao_exige_cadastro_completo(self):
        self.paciente.cadastro_completo = False
        self.paciente.save()
        resposta = self.client.get("/solicitacao/nova/")
        self.assertRedirects(resposta, "/cadastro-paciente/", target_status_code=302)

    def test_etapa_traz_instrucao_de_voz_contextual(self):
        solicitacao = self._rascunho()
        resposta = self.client.get(f"/solicitacao/{solicitacao.pk}/etapa/1/")
        self.assertContains(resposta, "data-instrucao-voz=")
        self.assertContains(resposta, "especialidade médica")

    def test_upload_de_laudo_rejeita_extensao_invalida(self):
        solicitacao = self._rascunho()
        self.client.post(f"/solicitacao/{solicitacao.pk}/etapa/1/", {
            "especialidade": self.especialidade.pk, "tipo_tratamento": self.tipo.pk,
        })
        resposta = self.client.post(f"/solicitacao/{solicitacao.pk}/etapa/2/", {
            "arquivo_pdf": SimpleUploadedFile("laudo.exe", b"MZ..."),
            "nome_medico_assistente": "Dr. João", "crm_medico": "12345-BA",
            "unidade_saude_origem": "UBS Centro", "data_emissao": "2026-07-01",
        })
        self.assertContains(resposta, "PDF ou uma foto")

    def test_fluxo_completo_envia_e_gera_protocolo(self):
        solicitacao = self._rascunho()
        base = f"/solicitacao/{solicitacao.pk}"
        self.client.post(f"{base}/etapa/1/", {
            "especialidade": self.especialidade.pk, "tipo_tratamento": self.tipo.pk,
            "cidade_destino": "Salvador",
        })
        self.client.post(f"{base}/etapa/2/", {
            "arquivo_pdf": SimpleUploadedFile("laudo.pdf", b"%PDF-1.4"),
            "nome_medico_assistente": "Dr. João", "crm_medico": "12345-BA",
            "unidade_saude_origem": "UBS Centro", "data_emissao": "2026-07-01",
        })
        self.client.post(f"{base}/etapa/3/", {})  # exames opcionais
        self.client.post(f"{base}/etapa/4/", {"necessita_acompanhante": "False"})
        resposta = self.client.post(f"{base}/etapa/5/")
        solicitacao.refresh_from_db()
        self.assertEqual(solicitacao.status, Status.AGUARDANDO_ANALISE)
        self.assertRedirects(resposta, f"/solicitacao/{solicitacao.pk}/")
        self.assertTrue(LaudoMedico.objects.filter(solicitacao=solicitacao).exists())

    def test_enviar_sem_laudo_bloqueado(self):
        solicitacao = self._rascunho()
        self.client.post(f"/solicitacao/{solicitacao.pk}/etapa/1/", {
            "especialidade": self.especialidade.pk, "tipo_tratamento": self.tipo.pk,
        })
        resposta = self.client.post(f"/solicitacao/{solicitacao.pk}/etapa/5/", follow=True)
        self.assertContains(resposta, "complete: Laudo médico")
        solicitacao.refresh_from_db()
        self.assertEqual(solicitacao.status, Status.RASCUNHO)

    def test_acompanhante_obrigatorio_para_idoso(self):
        self.paciente.data_nascimento = "1950-01-01"
        self.paciente.save()
        solicitacao = self._rascunho()
        solicitacao.rascunho_etapa = 4
        solicitacao.save()
        resposta = self.client.post(f"/solicitacao/{solicitacao.pk}/etapa/4/", {
            "necessita_acompanhante": "False",
        })
        self.assertContains(resposta, "direito garantido")

    def test_acompanhante_criado_com_dados_completos(self):
        solicitacao = self._rascunho()
        resposta = self.client.post(f"/solicitacao/{solicitacao.pk}/etapa/4/", {
            "necessita_acompanhante": "True", "nome_completo": "João Souza",
            "cpf": "529.982.247-25", "telefone": "75999990000", "parentesco": "Filho",
        })
        self.assertRedirects(resposta, f"/solicitacao/{solicitacao.pk}/etapa/5/")
        acompanhante = solicitacao.acompanhantes.get()
        self.assertEqual(acompanhante.nome_completo, "João Souza")
        self.assertEqual(acompanhante.cpf, "52998224725")

    def test_acompanhante_cpf_invalido_bloqueia(self):
        solicitacao = self._rascunho()
        resposta = self.client.post(f"/solicitacao/{solicitacao.pk}/etapa/4/", {
            "necessita_acompanhante": "True", "nome_completo": "João Souza",
            "cpf": "111.111.111-11", "telefone": "75999990000", "parentesco": "Filho",
        })
        self.assertContains(resposta, "CPF inválido")
        self.assertFalse(solicitacao.acompanhantes.exists())

    def test_acompanhante_sem_nome_bloqueia(self):
        solicitacao = self._rascunho()
        resposta = self.client.post(f"/solicitacao/{solicitacao.pk}/etapa/4/", {
            "necessita_acompanhante": "True", "cpf": "529.982.247-25", "parentesco": "Filho",
        })
        self.assertContains(resposta, "Precisamos desta informação")
        self.assertFalse(solicitacao.acompanhantes.exists())

    def test_nao_sei_destino_limpa_cidade_destino(self):
        solicitacao = self._rascunho()
        self.client.post(f"/solicitacao/{solicitacao.pk}/etapa/1/", {
            "especialidade": self.especialidade.pk, "tipo_tratamento": self.tipo.pk,
            "cidade_destino": "Salvador", "nao_sei_destino": "on",
        })
        solicitacao.refresh_from_db()
        self.assertEqual(solicitacao.cidade_destino, "")

    def test_upload_de_exame_cria_documento_anexo(self):
        solicitacao = self._rascunho()
        self.client.post(f"/solicitacao/{solicitacao.pk}/etapa/3/", {
            "exames": SimpleUploadedFile("exame.pdf", b"%PDF-1.4"),
        })
        self.assertTrue(
            DocumentoAnexo.objects.filter(
                solicitacao=solicitacao, tipo_documento=DocumentoAnexo.Tipo.EXAME).exists()
        )

    @override_settings(UPLOAD_TAMANHO_MAXIMO_MB=1)
    def test_upload_rejeita_arquivo_maior_que_o_limite(self):
        solicitacao = self._rascunho()
        self.client.post(f"/solicitacao/{solicitacao.pk}/etapa/1/", {
            "especialidade": self.especialidade.pk, "tipo_tratamento": self.tipo.pk,
        })
        arquivo_grande = SimpleUploadedFile("laudo.pdf", b"%PDF-1.4" + b"0" * (2 * 1024 * 1024))
        resposta = self.client.post(f"/solicitacao/{solicitacao.pk}/etapa/2/", {
            "arquivo_pdf": arquivo_grande,
            "nome_medico_assistente": "Dr. João", "crm_medico": "12345-BA",
            "unidade_saude_origem": "UBS Centro", "data_emissao": "2026-07-01",
        })
        self.assertContains(resposta, "muito grande")
        self.assertFalse(LaudoMedico.objects.filter(solicitacao=solicitacao).exists())

    def test_paciente_nao_acessa_solicitacao_de_outro(self):
        solicitacao = self._rascunho()
        criar_paciente(cpf="15350946056")
        self.client.login(username="15350946056", password="Forte!Segura123")
        resposta = self.client.get(f"/solicitacao/{solicitacao.pk}/etapa/1/")
        self.assertEqual(resposta.status_code, 404)


class CargaBasicaUploadTests(TestCase):
    """Fase 12: teste de carga básico no módulo de upload de documentos —
    o alcançável num ambiente de CI sem infraestrutura de carga dedicada
    (k6/locust): uma rajada de uploads sequenciais reais contra a view,
    verificando que todos são aceitos e persistidos, e num tempo total
    que não indica um problema de performance óbvio (ex.: uma query N+1
    por upload, ou travamento)."""

    QUANTIDADE_UPLOADS = 20
    TEMPO_MAXIMO_ACEITAVEL_SEGUNDOS = 15

    def setUp(self):
        self.paciente = criar_paciente()
        self.especialidade = Especialidade.objects.create(nome="Oncologia")
        self.tipo = TipoTratamento.objects.create(nome="Consulta")
        self.client.login(username="52998224725", password="Forte!Segura123")

    def test_rajada_de_uploads_de_exame_sem_degradacao_perceptivel(self):
        import time

        self.client.get("/solicitacao/nova/")
        solicitacao = SolicitacaoTFD.objects.get(paciente=self.paciente)

        inicio = time.perf_counter()
        for indice in range(self.QUANTIDADE_UPLOADS):
            resposta = self.client.post(f"/solicitacao/{solicitacao.pk}/etapa/3/", {
                "exames": SimpleUploadedFile(f"exame-{indice}.pdf", b"%PDF-1.4" + b"x" * 1024),
            })
            self.assertEqual(resposta.status_code, 302)
        duracao = time.perf_counter() - inicio

        self.assertEqual(
            DocumentoAnexo.objects.filter(
                solicitacao=solicitacao, tipo_documento=DocumentoAnexo.Tipo.EXAME).count(),
            self.QUANTIDADE_UPLOADS,
        )
        self.assertLess(
            duracao, self.TEMPO_MAXIMO_ACEITAVEL_SEGUNDOS,
            f"{self.QUANTIDADE_UPLOADS} uploads levaram {duracao:.1f}s — "
            "investigar possível N+1 de query ou outro gargalo.",
        )
