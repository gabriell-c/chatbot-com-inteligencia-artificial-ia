from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import Product

@admin.register(Product)
class ProductAdmin(ModelAdmin):
    list_display = ['name', 'price', 'stock', 'active', 'created_at']
    list_filter = ['active', 'created_at']
    search_fields = ['name', 'description']
    list_editable = ['price', 'stock', 'active']
    ordering = ['name']
    date_hierarchy = 'created_at'

    fieldsets = (
        ('Informações Básicas', {
            'fields': ('name', 'description')
        }),
        ('Valores', {
            'fields': ('price', 'stock')
        }),
        ('Status', {
            'fields': ('active',)
        }),
    )