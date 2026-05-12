from django.urls import path
from . import views
from django.contrib.auth import views as auth_views


urlpatterns = [

    path('', views.login_page, name='login'),
    path('register/', views.register, name='register'),

    path('home/', views.home, name='home'),

    path('dashboard/', views.queue_dashboard, name='dashboard'),

    path('call-next/', views.call_next_token, name='call_next'),

    path('display/', views.queue_display, name='display'),
    path("queue-status/", views.queue_status, name="queue_status"),
    path('history/', views.queue_history, name='history'),
    path('logout/', views.logout_view, name='logout'),

]