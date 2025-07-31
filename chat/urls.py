# chat/urls.py (Updated)

from django.urls import path
from . import views
from django.contrib.auth.views import LoginView, LogoutView

urlpatterns = [
    path('', views.conversation_list, name='conversation_list'),
    path('new/', views.start_new_conversation, name='start_new_conversation'),
    path('conversation/<int:conversation_id>/', views.chat_view, name='chat_view'),
    path('message/process/', views.process_message, name='process_message'),

    path('stream/<int:assistant_message_id>/', views.stream_llm_response, name='stream_llm_response'),

    path('conversation/rename/', views.rename_conversation, name='rename_conversation'),

    path('login/', LoginView.as_view(template_name='chat/login.html'), name='login'),
    path('logout/', LogoutView.as_view(next_page='login'), name='logout'),
]