from django.contrib import admin
from django import forms
from .models import LLMModel, Conversation, Message, Server

class ServerAdminForm(forms.ModelForm):
    api_key = forms.CharField(widget=forms.PasswordInput, required=False)
    class Meta:
        model = Server
        fields = '__all__'

@admin.register(Server)
class ServerAdmin(admin.ModelAdmin):
    form = ServerAdminForm
    list_display = ('name', 'base_url', 'description')
    search_fields = ('name', 'base_url')

@admin.register(LLMModel)
class LLMModelAdmin(admin.ModelAdmin):
    list_display = ('name', 'api_name')
    search_fields = ('name',)

@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'created_at')
    list_filter = ('user',)
    search_fields = ('title',)

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'conversation', 'parent_message', 'timestamp')
    list_filter = ('conversation__user',)
    raw_id_fields = ('parent_message',) # Makes selecting parent easier