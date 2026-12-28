from django.urls import path

from . import views
from .views import work_redirect_by_id, VolumeImageManageView, bookshelf_redirect_by_id
from django.conf import settings
from django.conf.urls.static import static


urlpatterns = [
    path("contributor_list/", views.ContributorListView.as_view(), name="contributor_list"),
    path("contributor_detail/<slug:slug>/", views.ContributorDetailView.as_view(),
         name="contributor_detail"),
    path("contributor_create/", views.ContributorCreateView.as_view(), name="contributor_create"),
    path("contributor_create_modal/", views.ContributorCreateModalView.as_view(),
         name="contributor_create_modal"),
    path("contributor_update/<int:pk>/", views.ContributorUpdateView.as_view(),
         name="contributor_update"),
    path('author_create/', views.ContributorCreateView.as_view(),
         name='author_create'),
    path('author_create_modal/', views.ContributorCreateModalView.as_view(),
         name='author_create_modal'),
    path('author_update/<int:pk>/', views.AuthorUpdateView.as_view(),
         name='author_update'),
    path('author_list/', views.ContributorListView.as_view(default_role="author"), name='author_list'),
    path('author_detail/<int:pk>/', views.author_redirect_by_id,
         name="author_detail_old"),
    path('author_detail/<slug:slug>/', views.AuthorDetailView.as_view(),
         name='author_detail'),

    path('work_create/', views.WorkCreateView.as_view(), name='work_create'),
    path('work_create_modal/', views.WorkCreateModalView.as_view(),
         name='work_create_modal'),
    path('work_update/<int:pk>/', views.WorkUpdateView.as_view(),
         name='work_update'),
    path('work_list/', views.WorkListView.as_view(), name='work_list'),
    path('work_detail/<int:pk>/', views.work_redirect_by_id,
         name='work_detail_old'),
    path('work_detail/<slug:slug>/', views.WorkDetailView.as_view(),
         name='work_detail'),

    path('volume_list/', views.VolumeListView.as_view(),
         name='volume_list'),
    # path('volume_grid/', views.VolumeListView.as_view(),
    #      name='volume_grid'),

    # OLD URL — keep it above the slug pattern
    path("volume_detail/<int:pk>/", views.volume_redirect_by_id,
         name="volume_detail_old"),
    path('volume_detail/<slug:slug>/', views.VolumeDetailView.as_view(),
         name='volume_detail'),
    path('volume_update/<int:pk>/', views.VolumeUpdateView.as_view(),
         name='volume_update'),
    path( "volume_detail/<slug:slug>/images/add/",
          views.VolumeImageUploadView.as_view(), name="volume_image_add"),

    path("accompanying_material_detail/<int:pk>/",
         views.AccompanyingMaterialDetailView.as_view(),
         name="accompanying_material_detail"),

    path("bookset_create/", views.BookSetCreateView.as_view(), name="bookset_create"),
    path("bookset_update/<int:pk>/", views.BookSetUpdateView.as_view(), name="bookset_update"),
    path('bookset_list/', views.BookSetListView.as_view(), name='bookset_list'),
    path('bookset_detail/<int:pk>/', views.bookset_redirect_by_id,
         name='bookset_detail_old'),
    path('bookset_detail/<slug:slug>/', views.BookSetDetailView.as_view(),
         name='bookset_detail'),
    path( "bookset_detail/<slug:slug>/images/add/",
          views.BooksetImageUploadView.as_view(), name="bookset_image_add"),

    path('catalog/', views.CatalogAllView.as_view(), name='catalog_all'),
    path('isbn_lookup/', views.isbn_lookup_view, name='isbn_lookup'),
    path('volume_create/', views.volume_create_view, name='volume_create'),

    path('bookshelf_create/', views.BookshelfCreateView.as_view(),
         name='bookshelf_create'),
    path('bookshelf_update/<int:pk>/', views.BookshelfUpdateView.as_view(),
         name='bookshelf_update'),
    path('bookshelf_list/', views.BookshelfListView.as_view(),
         name='bookshelf_list'),
    path('bookshelf_detail/<int:pk>/', bookshelf_redirect_by_id,
         name='bookshelf_detail_old'),
    path('bookshelf_detail/<slug:slug>/',
         views.BookshelfDetailView.as_view(), name='bookshelf_detail'),

path('collection_create/', views.CollectionCreateView.as_view(),
         name='collection_create'),
    path('collection_update/<int:pk>/', views.CollectionUpdateView.as_view(),
         name='collection_update'),
    path('collection_list/', views.CollectionListView.as_view(),
         name='collection_list'),
    path('collection_detail/<slug:slug>/',
         views.CollectionDetailView.as_view(), name='collection_detail'),



    path("manual-form/", views.manual_volume_form, name="manual_volume_form"),
    path("search/", views.SearchResultsView.as_view(), name="search_results"),
    path('stats/', views.StatsView.as_view(), name='stats'),
    path('pricing_calculator/', views.pricing_view, name='pricing_calculator'),
    path('dev_note_create/', views.DevNoteCreateView.as_view(), name='dev_note_create'),
    path('dev_note_list/', views.DevNoteListView.as_view(),
         name='dev_note_list'),
    path('dev_note_detail/<int:pk>/', views.DevNoteDetailView.as_view(), name='dev_note_detail'),
    path('dev_note_update/<int:pk>/', views.DevNoteUpdateView.as_view(),name='dev_note_update'),
    path("volumes/<int:pk>/images/", VolumeImageManageView.as_view(),
         name="volume_images_manage"),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
