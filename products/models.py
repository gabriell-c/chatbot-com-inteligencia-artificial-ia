from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal

class Product(models.Model):
    name = models.CharField(max_length=200, verbose_name="Nome do produto", db_index=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))], verbose_name='Preço')
    stock = models.PositiveIntegerField(default=0, validators=[MinValueValidator(0)], verbose_name="Estoque")
    description = models.TextField(blank=True, verbose_name="Descrição")
    active = models.BooleanField(default=True, verbose_name="Produto ativo")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Cadastrado em")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Atualziado em")

    class Meta:
        db_table = 'products'
        verbose_name = 'Produto'
        verbose_name_plural = 'Produtos'
        ordering = ['name']
    
    def __str__(self):
        return f"{self.name} - R$ {self.price}"
    
    @property
    def in_stock(self):
        return self.stock > 0 and self.active