# from django.contrib.messages import get_messages

# def notification_count(request):
#     if request.user.is_authenticated:
#         storage = get_messages(request)
#         count = sum(1 for _ in storage)
#         return {'notification_count': count}
#     return {'notification_count': 0}