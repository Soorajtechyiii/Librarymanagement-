from django.apps import AppConfig


class MyappConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'myapp'

    def ready(self):
     from .views import start_overdue_email_scheduler
     start_overdue_email_scheduler()
