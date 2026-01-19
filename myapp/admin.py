from django.contrib import admin
from django.core.mail import send_mail
from django.utils.crypto import get_random_string
from django.conf import settings
from .models import PendingRegistration, User  # import your custom User model
from django.contrib.auth import get_user_model

User = get_user_model()

@admin.register(User)
class CustomUserAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'user_type')

@admin.register(PendingRegistration)
class PendingRegistrationAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'user_type', 'submitted_at')
    actions = ['approve_users', 'disapprove_users']

    def approve_users(self, request, queryset):
        for pending in queryset:
            # Generate random password
            random_password = get_random_string(8)

            # Create the user
            user = User.objects.create_user(
                first_name=pending.first_name,
                last_name=pending.last_name,
                username=pending.username,
                email=pending.email,
                user_type=pending.user_type,
                age=pending.age,
                phone_number=pending.phone_number,
                password=random_password
            )

            # Send email
            subject = 'Your account has been approved'
            message = (
                f"Dear {pending.first_name},\n\n"
                f"Your account has been approved.\n\n"
                f"Your temporary password is: {random_password}\n"
                f"Please login and change your password.\n\n"
                f"Regards,\nLibrary Admin"
            )
            send_mail(subject, message, settings.EMAIL_HOST_USER, [pending.email])

            # Delete from pending table
            pending.delete()

        self.message_user(request, "Selected users have been approved and emails sent.")

    approve_users.short_description = "Approve selected users"

    def disapprove_users(self, request, queryset):
        queryset.delete()
        self.message_user(request, "Selected registrations have been disapproved and deleted.")

    disapprove_users.short_description = "Disapprove selected users"
