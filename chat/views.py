import os
import requests
import base64
import json
from dotenv import load_dotenv

from django.http import Http404, JsonResponse, StreamingHttpResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db.models import Q

from .models import LLMModel, Conversation, Message

# Load environment variables from .env file
load_dotenv()

# --- Helper Functions ---

def get_api_credentials():
    """Safely retrieves API credentials from environment variables."""
    return {
        "base_url": os.getenv("OPENAI_API_BASE_URL"),
        "api_key": os.getenv("OPENAI_API_KEY")
    }

def encode_image(image_path):
    """Encodes an image file to a base64 string."""
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

# --- Views ---

@login_required
def conversation_list(request):
    """Displays a list of all conversations for the current user."""
    conversations = Conversation.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'chat/conversation_list.html', {'conversations': conversations})

@login_required
def start_new_conversation(request):
    """Creates a new conversation and redirects to the chat view."""
    conversation = Conversation.objects.create(user=request.user)
    return redirect('chat_view', conversation_id=conversation.id)

@login_required
def chat_view(request, conversation_id):
    """
    Displays the conversation history. The logic is now much simpler.
    """
    conversation = get_object_or_404(Conversation, id=conversation_id, user=request.user)
    # We no longer need complex branching logic here, just get all messages in order.
    # The template will handle rendering.
    messages = conversation.messages.all()
    llm_models = LLMModel.objects.all()

    context = {
        'conversation': conversation,
        'messages': messages,
        'llm_models': llm_models,
    }
    return render(request, 'chat/chat_view.html', context)


@login_required
def process_message(request):
    """
    Processes the user's message.
    1. Creates ONE new message object for the turn.
    2. Sets the conversation title if it's the first message.
    3. Returns the ID of this new message for the streamer.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request method'}, status=405)

    try:
        user_content = request.POST.get('user_content').strip()
        llm_model_id = request.POST.get('llm_model_id')
        conversation_id = request.POST.get('conversation_id')
        image_file = request.FILES.get('image')

        # Check if there is any content to process
        if not user_content and not image_file:
            return JsonResponse({'error': 'No content provided'}, status=400)

        conversation = get_object_or_404(Conversation, id=conversation_id, user=request.user)
        llm_model = get_object_or_404(LLMModel, id=llm_model_id)
        
        # --- THIS IS THE NEW LOGIC ---
        # If the title is the default, update it with the start of the first message.
        # We also check that this is indeed the first message being created.
        if conversation.title == 'New Conversation' and not conversation.messages.exists():
            # Use the text content for the title, or a default if only an image is sent
            conversation.title = user_content[:60] if user_content else "Image Conversation"
            conversation.save()
        # --- END OF NEW LOGIC ---

        new_turn_message = Message.objects.create(
            conversation=conversation,
            user_content=user_content,
            image=image_file if image_file else None,
            llm_response="", # Placeholder for the stream
        )

        request.session['llm_api_name_for_stream'] = llm_model.api_name

        return JsonResponse({'assistant_message_id': new_turn_message.id})

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
    
    
def stream_llm_response(request, assistant_message_id):
    """
    Streams the response into the llm_response field of the message
    with the given ID.
    """
    current_turn_message = get_object_or_404(Message, id=assistant_message_id)
    if current_turn_message.conversation.user != request.user:
        raise Http404

    llm_model_api_name = request.session.get('llm_api_name_for_stream', 'gpt-4o')

    def event_stream_generator():
        credentials = get_api_credentials()
        headers = {"Authorization": f"Bearer {credentials['api_key']}", "Content-Type": "application/json"}
        
        # --- CORRECTED HISTORY-BUILDING LOGIC ---

        # 1. Helper function to correctly format user content (with image if it exists)
        def build_user_content_payload(message_obj):
            """Creates the correct list payload for a user message."""
            payload = [{"type": "text", "text": message_obj.user_content}]
            if message_obj.image:
                base64_image = encode_image(message_obj.image.path)
                image_url_payload = {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}
                }
                payload.append(image_url_payload)
            return payload

        history = []
        
        # 2. Get all messages in the conversation that came *before* the current one.
        previous_messages = Message.objects.filter(
            conversation=current_turn_message.conversation,
            timestamp__lt=current_turn_message.timestamp
        ).order_by('timestamp')

        # 3. Loop through all previous turns and build the history correctly.
        for msg in previous_messages:
            # Add the user prompt from the previous turn, correctly formatted.
            history.append({
                "role": "user", 
                "content": build_user_content_payload(msg)
            })
            # Add the assistant response from the previous turn.
            if msg.llm_response:
                history.append({"role": "assistant", "content": msg.llm_response})
        
        # 4. Finally, add the user's prompt for the CURRENT turn, also correctly formatted.
        history.append({
            "role": "user", 
            "content": build_user_content_payload(current_turn_message)
        })

        payload = {"model": llm_model_api_name, "messages": history, "stream": True}
        
        # The rest of the streaming logic remains the same.
        full_response_content = ""
        try:
            with requests.post(f"{credentials['base_url']}/chat/completions", headers=headers, json=payload, stream=True) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if line:
                        decoded_line = line.decode('utf-8')
                        if decoded_line.startswith('data: '):
                            json_str = decoded_line[len('data: '):]
                            if json_str.strip() == '[DONE]':
                                continue
                            try:
                                data = json.loads(json_str)
                                delta = data['choices'][0].get('delta', {})
                                chunk = delta.get('content', '')
                                if chunk:
                                    full_response_content += chunk
                                    yield f"data: {json.dumps({'chunk': chunk})}\n\n"
                            except json.JSONDecodeError:
                                continue
            yield f"data: {json.dumps({'status': 'done'})}\n\n"
        except requests.exceptions.RequestException as e:
            error_message = f"API Error: {e}"
            yield f"data: {json.dumps({'error': error_message})}\n\n"
            full_response_content = error_message
        finally:
            current_turn_message.llm_response = full_response_content
            current_turn_message.save()
            if 'llm_api_name_for_stream' in request.session:
                del request.session['llm_api_name_for_stream']

    return StreamingHttpResponse(event_stream_generator(), content_type='text/event-stream')

@require_POST
@login_required
def rename_conversation(request):
    """
    Renames a conversation via an AJAX request.
    """
    try:
        conversation_id = request.POST.get('conversation_id')
        new_title = request.POST.get('new_title', '').strip()

        if not new_title:
            return JsonResponse({'status': 'error', 'message': 'Title cannot be empty.'}, status=400)

        conversation = get_object_or_404(Conversation, id=conversation_id, user=request.user)
        conversation.title = new_title
        conversation.save()

        return JsonResponse({'status': 'success', 'new_title': new_title})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)