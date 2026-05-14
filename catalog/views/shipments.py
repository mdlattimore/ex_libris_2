from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView, CreateView, UpdateView

from catalog.forms import ShipmentForm
from catalog.models import Shipment




class ShipmentCreateView(LoginRequiredMixin, CreateView):
    model = Shipment
    context_object_name = 'shipment'
    fields = '__all__'
    template_name = "catalog/shipment_create_update.html"
    # form_class = ShipmentForm


class ShipmentDetailView(LoginRequiredMixin, DetailView):
    model = Shipment
    context_object_name = 'shipment'
    fields = '__all__'
    template_name = "catalog/shipment_detail.html"