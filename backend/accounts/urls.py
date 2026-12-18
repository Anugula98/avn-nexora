from django.urls import path

from accounts import views

urlpatterns = [
    path("auth/csrf/", views.CsrfCookieView.as_view(), name="auth-csrf"),
    path("auth/register/", views.RegisterView.as_view(), name="auth-register"),
    path("auth/verify-email/", views.VerifyEmailView.as_view(), name="auth-verify-email"),
    path(
        "auth/verify-email/resend/",
        views.ResendVerificationView.as_view(),
        name="auth-verify-email-resend",
    ),
    path("auth/login/", views.LoginView.as_view(), name="auth-login"),
    path("auth/logout/", views.LogoutView.as_view(), name="auth-logout"),
    path(
        "auth/password-reset/",
        views.PasswordResetRequestView.as_view(),
        name="auth-password-reset",
    ),
    path(
        "auth/password-reset/confirm/",
        views.PasswordResetConfirmView.as_view(),
        name="auth-password-reset-confirm",
    ),
    path("auth/me/", views.MeView.as_view(), name="auth-me"),
    path("auth/me/export/", views.MyDataExportView.as_view(), name="auth-me-export"),
    path("auth/me/delete/", views.MyAccountDeleteView.as_view(), name="auth-me-delete"),
    path("auth/addresses/", views.AddressListCreateView.as_view(), name="auth-addresses"),
    path(
        "auth/addresses/<int:address_id>/",
        views.AddressDetailView.as_view(),
        name="auth-address-detail",
    ),
    path("auth/mfa/setup/", views.MFASetupView.as_view(), name="auth-mfa-setup"),
    path("auth/mfa/enable/", views.MFAEnableView.as_view(), name="auth-mfa-enable"),
    path("auth/mfa/disable/", views.MFADisableView.as_view(), name="auth-mfa-disable"),
    path("admin/users/", views.AdminUserListCreateView.as_view(), name="admin-users"),
    path(
        "admin/users/<int:user_id>/",
        views.AdminUserDetailView.as_view(),
        name="admin-user-detail",
    ),
    path("admin/audit-logs/", views.AdminAuditLogListView.as_view(), name="admin-audit-logs"),
    path("admin/flags/", views.AdminFeatureFlagView.as_view(), name="admin-flags"),
]
