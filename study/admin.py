from django.contrib import admin
from .models import Card, Lesson, Source

admin.site.register([Source, Card, Lesson])
