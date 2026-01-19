from django.db import models
from django.contrib.auth.models import AbstractUser

class PendingRegistration(models.Model):
    USER_TYPE_CHOICES = (
        (1, 'Admin'),
        (2, 'Customer'),
    )

    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    username = models.CharField(max_length=100, unique=True)
    email = models.EmailField(unique=True)
    age = models.IntegerField()
    phone_number = models.CharField(max_length=15)
    address=models.TextField(null=True,blank=True)
    user_type = models.IntegerField(choices=USER_TYPE_CHOICES, default=1)
    submitted_at = models.DateTimeField(auto_now_add=True)
    is_approved = models.BooleanField(default=False)

    def __str__(self):
        return self.username

class User(AbstractUser):
    USER_TYPES = (
        (1, 'Admin'),
        (2, 'Customer'),
    )
    user_type = models.PositiveSmallIntegerField(choices=USER_TYPES, default=2)
    age = models.PositiveIntegerField(null=True, blank=True)
    phone_number = models.CharField(max_length=15, null=True)
    address = models.CharField(max_length=200,null=True)
    is_approved = models.BooleanField(default=False)  

class Book(models.Model):
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=100)
    publisher_id = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=6, decimal_places=2)
    image=models.ImageField(upload_to='image/',null=True)
    stock = models.IntegerField(default=0)

class Cart(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)

class Rental(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    rent_date = models.DateField(auto_now_add=True)
    due_date = models.DateField()
    return_date = models.DateTimeField(null=True, blank=True)
    returned = models.BooleanField(default=False)
    is_lost = models.BooleanField(default=False)
    fine_amount = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    email_sent = models.BooleanField(default=False)

class Purchase(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    date = models.DateTimeField(auto_now_add=True)

class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)

class DeletedNotification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.TextField()
    deleted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Deleted: {self.message[:40]} by {self.user.username}"



