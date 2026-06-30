from django.contrib import admin
from .models import DataFile, QueryLog


@admin.register(DataFile)
class DataFileAdmin(admin.ModelAdmin):
    list_display = ('name', 'row_count', 'uploaded_at')
    readonly_fields = ('uploaded_at', 'row_count', 'columns')


@admin.register(QueryLog)
class QueryLogAdmin(admin.ModelAdmin):
    list_display = ('question', 'data_file', 'asked_at')
    readonly_fields = ('asked_at',)
