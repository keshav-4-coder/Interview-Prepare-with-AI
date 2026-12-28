from django.contrib.auth import views as auth
from django.urls import path

from . import views
from .forms import SignInForm

urlpatterns = [
    path('', views.landing, name='landing'),
    path('about/', views.about, name='about'),
    path('try/', views.try_it, name='try_it'),
    path('signup/', views.signup, name='signup'),
    path('login/', auth.LoginView.as_view(authentication_form=SignInForm, redirect_authenticated_user=True), name='login'),
    path('logout/', auth.LogoutView.as_view(), name='logout'),
    path('interviews/', views.history, name='history'),
    path('interviews/new/', views.setup, name='setup'),
    path('interviews/<int:pk>/', views.room, name='room'),
    path('interviews/<int:pk>/answers/<int:order>/', views.answer, name='answer'),
    path('interviews/<int:pk>/answers/<int:order>/mark/', views.mark_again, name='mark_again'),
    path('interviews/<int:pk>/finish/', views.finish, name='finish'),
    path('interviews/<int:pk>/report/', views.report, name='report'),
    path('interviews/<int:pk>/delete/', views.delete, name='delete'),
]
