from django.contrib.auth import views as auth_views
from django.urls import path

from .seguranca import LoginComLimiteForm
from . import views_auditoria
from . import views, views_dhcp, views_dns, views_iscsi, views_lab, views_ntp

urlpatterns = [
    path("login/", auth_views.LoginView.as_view(
        template_name="painel/login.html", authentication_form=LoginComLimiteForm,
        redirect_authenticated_user=True), name="login"),
    path("sair/", auth_views.LogoutView.as_view(), name="sair"),
    path("", views.visao_geral, name="visao_geral"),
    path("servicos/", views.servicos, name="servicos"),
    path("arquivos/", views.arquivos, name="arquivos"),
    path("email/", views.email, name="email"),
    path("ssh/", views.ssh, name="ssh"),
    path("logs/", views.logs, name="logs"),
    path("api/metricas/", views.api_metricas, name="api_metricas"),
    path("ssh/alterar/", views.ssh_alterar, name="ssh_alterar"),
    path("ssh/restaurar/", views.ssh_restaurar, name="ssh_restaurar"),
    path("email/nova/", views.email_nova, name="email_nova"),
    path("email/salvar-copia/", views.email_salvar_copia, name="email_salvar_copia"),
    path("arquivos/enviar/", views.arquivos_enviar, name="arquivos_enviar"),
    path("arquivos/baixar/", views.arquivos_baixar, name="arquivos_baixar"),
    path("arquivos/verificar/", views.arquivos_verificar, name="arquivos_verificar"),
    path("dns/", views_dns.dns, name="dns"),
    path("dns/salvar/", views_dns.dns_salvar, name="dns_salvar"),
    path("dns/<int:pk>/remover/", views_dns.dns_remover, name="dns_remover"),
    path("dns/versao/<int:pk>/restaurar/", views_dns.dns_restaurar, name="dns_restaurar"),
    path("auditoria/", views_auditoria.auditoria, name="auditoria"),
    path("iscsi/", views_iscsi.iscsi, name="iscsi"),
    path("iscsi/salvar/", views_iscsi.iscsi_salvar, name="iscsi_salvar"),
    path("iscsi/<int:pk>/remover/", views_iscsi.iscsi_remover, name="iscsi_remover"),
    path("iscsi/versao/<int:pk>/restaurar/", views_iscsi.iscsi_restaurar, name="iscsi_restaurar"),
    path("dhcp/", views_dhcp.dhcp, name="dhcp"),
    path("dhcp/reserva/salvar/", views_dhcp.dhcp_reserva_salvar, name="dhcp_reserva_salvar"),
    path("dhcp/reserva/<int:pk>/remover/", views_dhcp.dhcp_reserva_remover, name="dhcp_reserva_remover"),
    path("dhcp/config/", views_dhcp.dhcp_config_salvar, name="dhcp_config_salvar"),
    path("dhcp/versao/<int:pk>/restaurar/", views_dhcp.dhcp_restaurar, name="dhcp_restaurar"),
    path("laboratorio/", views_lab.lab, name="lab"),
    path("laboratorio/solicitar/", views_lab.lab_solicitar, name="lab_solicitar"),
    path("laboratorio/<int:pk>/<str:acao>/", views_lab.lab_acao, name="lab_acao"),
    path("laboratorio/reconciliar/", views_lab.lab_reconciliar, name="lab_reconciliar"),
    path("ntp/", views_ntp.ntp, name="ntp"),
    path("ntp/teste/", views_ntp.ntp_teste, name="ntp_teste"),
    path("servicos/<str:unidade>/<str:acao>/", views.servicos_acao, name="servicos_acao"),
]
