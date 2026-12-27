# from django.views.generic import TemplateView
# from catalog.models import BookSpotlight
#
# class HomePageView(TemplateView):
#     template_name = "pages/home.html"
#
#     def get_context_data(self, **kwargs):
#         context = super(HomePageView, self).get_context_data(**kwargs)
#         context['works'] = BookSpotlight.objects.all()
#         return context
#
#
#
# class AboutPageView(TemplateView):
#     template_name = "pages/about.html"

from django.views.generic import TemplateView
from .models import SiteContent
import random

class SiteContentMixin:
    """Provides the single SiteContent instance to templates."""
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["content"] = SiteContent.objects.first()
        return context


from django.views.generic import TemplateView
from catalog.models import Volume, Work, Contributor, BookSet, VolumeImage


class DashboardView(TemplateView):
    template_name = "pages/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        volumes = Volume.objects.all()
        count = volumes.count()
        context.update(
            volume_count=count,
            work_count=Work.objects.count(),
            author_count=Contributor.objects.filter(workcontribution__role="author").distinct().count(),
            set_count=BookSet.objects.count(),
        )
        if self.request.user.is_staff:
            context["acquisitions"] = volumes.filter(
                acquisition_date__isnull=False
            ).order_by("-acquisition_date", "-pk")[:5]
        elif count:
            context["rand_vol"] = volumes.select_related(
                "cover_image", "primary_work__author"
            ).prefetch_related("primary_work__contributions__contributor")[random.randrange(count)]
        return context


class HomePageView(SiteContentMixin, TemplateView):
    template_name = "pages/home.html"

    # def get_context_data(self, **kwargs):
    #     context = super().get_context_data(**kwargs)
    #     # Keep your existing spotlight functionality
    #     context["works"] = BookSpotlight.objects.all()
    #     return context


class AboutPageView(SiteContentMixin, TemplateView):
    template_name = "pages/about.html"

