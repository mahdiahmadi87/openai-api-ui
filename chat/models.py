# chat/models.py (Updated)

from django.db import models
from django.contrib.auth.models import User

# LLMModel and Conversation models remain unchanged.
class Server(models.Model):
    name = models.CharField(max_length=100)
    base_url = models.URLField()
    api_key = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name

class LLMModel(models.Model):
    name = models.CharField(max_length=100, help_text="User-friendly display name for the model (e.g., 'GPT-4 Turbo')")
    api_name = models.CharField(max_length=100, help_text="The actual model name required by the API (e.g., 'gpt-4-turbo')")
    def __str__(self): return self.name

class Conversation(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='conversations')
    title = models.CharField(max_length=200, default='New Conversation')
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return f"'{self.title}' by {self.user.username}"


# --- THIS IS THE NEW, SIMPLIFIED MESSAGE MODEL ---
class Message(models.Model):
    """
    Represents a single TURN in a conversation.
    It contains the user's prompt AND the LLM's response.
    """
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    
    # The user's prompt for this turn.
    user_content = models.TextField(help_text="The text content of the user's message.")
    
    # The response from the LLM for this turn. Can be empty while streaming.
    llm_response = models.TextField(blank=True, null=True, help_text="The response from the LLM.")
    
    image = models.ImageField(upload_to='message_images/', blank=True, null=True)
    
    # The parent_message is now used ONLY for branching/editing.
    # For a normal linear conversation, this will be NULL.
    parent_message = models.ForeignKey(
        'self', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='children',
        help_text="Used for branching. Points to the message this turn branched from."
    )
    
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        # The default ordering is now by timestamp, which is perfect for conversations.
        ordering = ['timestamp']

    def __str__(self):
        return f"Turn in '{self.conversation.title}' at {self.timestamp}"