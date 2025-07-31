from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    # Include the built-in auth URLs for login/logout
    path('accounts/', include('django.contrib.auth.urls')),
    # Include our chat app's URLs
    path('', include('chat.urls')),
]

# This is necessary to serve media files during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)