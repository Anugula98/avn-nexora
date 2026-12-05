from django.urls import path

from cms.views import (
    AdminBannerListCreateView,
    AdminBlogListCreateView,
    AdminBlogPublishView,
    AdminNavigationListCreateView,
    AdminPageDetailView,
    AdminPageListCreateView,
    AdminPagePublishView,
    AdminRedirectListCreateView,
    AdminSeedLegalPagesView,
    PublicBannerListView,
    PublicBlogDetailView,
    PublicBlogListView,
    PublicLegalListView,
    PublicNavigationListView,
    PublicPageDetailView,
    PublicRedirectResolveView,
    PublicSitemapView,
)

urlpatterns = [
    path("cms/banners/", PublicBannerListView.as_view(), name="cms-banners"),
    path("cms/navigation/", PublicNavigationListView.as_view(), name="cms-navigation"),
    path("cms/pages/<slug:slug>/", PublicPageDetailView.as_view(), name="cms-page-detail"),
    path("cms/legal/", PublicLegalListView.as_view(), name="cms-legal-list"),
    path("cms/blog/", PublicBlogListView.as_view(), name="cms-blog-list"),
    path("cms/blog/<slug:slug>/", PublicBlogDetailView.as_view(), name="cms-blog-detail"),
    path("cms/sitemap/", PublicSitemapView.as_view(), name="cms-sitemap"),
    path(
        "cms/redirects/resolve/",
        PublicRedirectResolveView.as_view(),
        name="cms-redirect-resolve",
    ),
    path("cms/admin/pages/", AdminPageListCreateView.as_view(), name="cms-admin-pages"),
    path(
        "cms/admin/pages/<uuid:page_id>/",
        AdminPageDetailView.as_view(),
        name="cms-admin-page-detail",
    ),
    path(
        "cms/admin/pages/<uuid:page_id>/publish/",
        AdminPagePublishView.as_view(),
        name="cms-admin-page-publish",
    ),
    path("cms/admin/blog/", AdminBlogListCreateView.as_view(), name="cms-admin-blog"),
    path(
        "cms/admin/blog/<uuid:post_id>/publish/",
        AdminBlogPublishView.as_view(),
        name="cms-admin-blog-publish",
    ),
    path("cms/admin/banners/", AdminBannerListCreateView.as_view(), name="cms-admin-banners"),
    path(
        "cms/admin/navigation/",
        AdminNavigationListCreateView.as_view(),
        name="cms-admin-navigation",
    ),
    path("cms/admin/redirects/", AdminRedirectListCreateView.as_view(), name="cms-admin-redirects"),
    path("cms/admin/legal/seed/", AdminSeedLegalPagesView.as_view(), name="cms-admin-legal-seed"),
]
