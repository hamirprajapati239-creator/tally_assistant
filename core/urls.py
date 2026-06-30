from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('upload/', views.upload, name='upload'),
    path('data/<int:pk>/', views.data_view, name='data_view'),
    path('ask/<int:pk>/', views.ask, name='ask'),
    path('delete/<int:pk>/', views.delete_file, name='delete_file'),
]
