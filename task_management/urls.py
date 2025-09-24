from django.contrib import admin
from django.urls import path, include
from django.shortcuts import redirect

def redirect_to_login(request):
    return redirect('/login/')

urlpatterns = [
    path('django-admin/', admin.site.urls),
    path('', redirect_to_login),
    path('', include('tasks.urls')),
]
