from django.contrib import admin
from .models import Service, Token

admin.site.register(Service)
admin.site.register(Token)