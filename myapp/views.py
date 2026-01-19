from django.shortcuts import render, redirect, get_object_or_404
from .models import User, Book, Rental, Purchase,PendingRegistration,Cart,Notification,DeletedNotification
from django.contrib import messages
from django.contrib.auth import authenticate, login, get_user_model
from django.core.mail import send_mail
from django.contrib.auth.models import auth
from django.conf import settings
from django.utils.crypto import get_random_string
from django.contrib.auth.hashers import make_password
from django.contrib.auth.decorators import login_required
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import user_passes_test
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Q
from datetime import timedelta, date
from django.utils import timezone
from django.db import transaction
from django.contrib.admin.views.decorators import staff_member_required
from decimal import Decimal
import re
import threading
import time

User = get_user_model()

# Home page
def home(request):
    return render(request, 'home.html')

def aboutus(request):
    return  render(request,'aboutus.html')

# Book page (possibly add book form page)
@login_required(login_url='login_page')
def book(request):
    # Admin approval count
    approval_count = PendingRegistration.objects.filter(is_approved=False).count()

    # Notifications only for the current admin user (superuser)
    notifications = Notification.objects.filter(user=request.user, is_read=False)
    notification_count = notifications.count()

    return render(request, 'book.html', {
        'approve': approval_count,
        'notifications': notifications,  # for looping or showing messages
        'notification_count': notification_count,  # for navbar badge
    })


# Add book function
def add_book(request):
    if request.method == 'POST':
        title = request.POST['title']
        author = request.POST['author']
        publisher = request.POST['publish']
        price = request.POST['price']
        stock = request.POST['stock']
        image = request.FILES.get('image') if 'image' in request.FILES else None

        if Book.objects.filter(title__iexact=title).exists():
           messages.error(request, f"❌ Book with title '{title}' already exists.")
           return redirect('book')

        book = Book(
            title=title,
            author=author,
            publisher_id=publisher,
            price=price,
            stock=stock,
            image=image
        )
        book.save()
        messages.success(request, f"✅ Book '{title}' was added successfully!")
        return redirect('book')
    return render(request, 'addbook.html')

# Show all books
def showbook(request):
    notifications = Notification.objects.filter(user=request.user, is_read=False)
    notification_count = notifications.count()
    approval_count = PendingRegistration.objects.filter(is_approved=False).count()
    books = Book.objects.all()

    return render(request, 'showbook.html', {
        'books': books,
        'approve': approval_count,
        'notification_count': notification_count
    })

# Edit book page load
def edit(request, p):
    book = get_object_or_404(Book, id=p)
    return render(request, 'edit.html', {'book': book})

# Edit book details submission
def edit_details(request, p):
    book = get_object_or_404(Book, id=p)
    if request.method == 'POST':
        book.title = request.POST['title']
        book.author = request.POST['author']
        book.publisher_id = request.POST['publish']
        book.price = request.POST['price']
        book.stock = request.POST['stock']
        if request.FILES.get('image'):
            book.image = request.FILES['image']
        book.save()
        return redirect('showbook')
    return render(request, 'edit.html', {'book': book})

# Delete book
def delete(request, p):
    book = get_object_or_404(Book, id=p)
    book.delete()
    return redirect('showbook')

# Login page
def login_page(request):
    return render(request, 'login_page.html')

# Login authentication function
def login_fun(request):
    if request.method == 'POST':
        usname = request.POST['uname']
        passw = request.POST['pass']

        user = authenticate(username=usname, password=passw)

        if user is not None:
            login(request, user)

            if int(user.user_type) == 1:
                return redirect('userhome')
            elif int(user.user_type) == 2:
                return redirect('adminhome')
            else:
                messages.error(request, "Unknown user type. Contact admin.")
                return redirect('login_page')
        else:
            messages.error(request, "Invalid username or password.")
            return redirect('login_page')

    return render(request, 'login_page.html')

@login_required(login_url='login_page')
def adminhome(request):
    generate_due_notifications()
    auto_send_overdue_emails()

    approval_count = PendingRegistration.objects.filter(is_approved=False).count()
    rentals_with_due_dates = Rental.objects.filter(returned=False).exclude(due_date__isnull=True)

    # Exclude deleted notifications from count
    deleted_messages = DeletedNotification.objects.filter(user=request.user).values_list('message', flat=True)
    
    notifications = Notification.objects.filter(
        user=request.user,
        is_read=False
    ).exclude(message__in=deleted_messages)

    notif_count = notifications.count()

    return render(request, 'adminhome.html', {
        'approve': approval_count,
        'rental_with_due_dates': rentals_with_due_dates,
        'notifications': notifications,
        'notification_count': notif_count,  # Use this in navbar
    })

def adminuser(request):
    notifications = Notification.objects.filter(user=request.user, is_read=False)
    notification_count = notifications.count()
    approval_count=PendingRegistration.objects.filter(is_approved=False).count()
    us=User.objects.all()
    return render(request,'adminuser.html',{'user':us,'approve':approval_count,'notification_count':notification_count})

def admin_delete(request,p):
    us=User.objects.get(id=p)
    us.delete()
    return redirect('adminuser')


# Signup page
def signuppage(request):
    return render(request, 'signuppage.html')

def is_valid_phone(phone):
    phone = phone.strip().replace(" ", "").replace("-", "")
    pattern = r'^\d{10}$'
    return re.fullmatch(pattern, phone) is not None

def is_valid_email(email):
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.com$'
    return re.fullmatch(pattern, email) is not None

# User registration function
def user_register_fun(request):
    if request.method == 'POST':
        fname = request.POST.get('fname', '').strip()
        lname = request.POST.get('lname', '').strip()
        uname = request.POST.get('uname', '').strip()
        age = request.POST.get('age', '').strip()
        phone = request.POST.get('phone', '').strip()
        mail = request.POST.get('email', '').strip()
        us = request.POST.get('teach', '').strip()
        address = request.POST.get('add', '').strip()

        if not all([fname, lname, uname, age, phone, mail, us]):
            messages.error(request, 'All fields are required.')
            return render(request, 'signuppage.html')

        # Check both pending and existing users
        if User.objects.filter(username=uname).exists() or PendingRegistration.objects.filter(username=uname).exists():
            messages.error(request, 'Username already exists.')
            return render(request, 'signuppage.html')
        
        if User.objects.filter(phone_number=phone).exists() or PendingRegistration.objects.filter(phone_number=phone).exists():
            messages.error(request,'phoenumber already exists')
            return render(request,'signuppage.html')
        
        if User.objects.filter(email=mail).exists() or PendingRegistration.objects.filter(email=mail).exists():
            messages.error(request, 'Email already exists.')
            return render(request, 'signuppage.html')
        if not is_valid_email(mail):
            messages.error(request, 'Invalid email format. Only .com domains allowed.')
            return render(request, 'signuppage.html')

        if not is_valid_phone(phone):
            messages.error(request, 'Invalid phone number. It must start with 6-9 and be 10 digits.')
            return render(request, 'signuppage.html')

        # Save to pending table
        PendingRegistration.objects.create(
            first_name=fname,
            last_name=lname,
            username=uname,
            email=mail,
            age=age,
            phone_number=phone,
            user_type=us,
            address=address
        )

        messages.success(request, 'Registration request submitted. Waiting for admin approval.')
        return redirect('signuppage')
    else:
        return render(request, 'signuppage.html')

def adminapproval(request):
    # if not request.user.is_authenticated or request.user.user_type != 2:
    #     return redirect('adminapproval')  # Only admin can access
    notifications = Notification.objects.filter(user=request.user, is_read=False)
    notification_count = notifications.count()
    pending_users = PendingRegistration.objects.all()
    return render(request, 'adminapproval.html', {'pending_users': pending_users,'notification_count':notification_count})

def approve_user(request, id):
    pending = get_object_or_404(PendingRegistration, id=id)
    random_password = get_random_string(8)

    user = User.objects.create_user(
        first_name=pending.first_name,
        last_name=pending.last_name,
        username=pending.username,
        email=pending.email,
        user_type=pending.user_type,
        age=pending.age,
        phone_number=pending.phone_number,
        address=pending.address,
        password=random_password
    )

    subject = 'Your account has been approved'
    message = (
        f"Hello {pending.first_name},\n\n"
        f"Your registration has been approved.\n"
        f"Your temporary password is: {random_password}\n"
        f"Please login and reset your password.\n\n"
        f"Regards,\nLibrary Admin"
    )
    send_mail(subject, message, settings.EMAIL_HOST_USER, [pending.email])

    pending.delete()
    messages.success(request, 'User approved and email sent.')
    return redirect('adminapproval')

def disapprove_user(request, id):
    pending = get_object_or_404(PendingRegistration, id=id)
    pending.delete()
    messages.success(request, 'User disapproved and deleted.')
    return redirect('adminapproval')

def logout_admin(request):
    auth.logout(request)
    return redirect('login_page')

@login_required(login_url='login_page')
def userhome(request):
    generate_due_notifications()
    book = Book.objects.all()

    # Calculate cart count
    cart = request.session.get('cart', {})
    cart_count = sum(cart.values())
    overdue_rentals = Rental.objects.filter(user=request.user, returned=False, due_date__lt=date.today())
    deleted_messages=DeletedNotification.objects.filter(user=request.user).values_list('message',flat=True)
    notifications = Notification.objects.filter(user=request.user).exclude(id__in=deleted_messages)
    notification_count=notifications.count()

    return render(request, 'userhome.html', {
        'user': request.user,
        'book': book,
        'cart_count': cart_count,
        'overdue_rentals': overdue_rentals,
        'notification_count':notification_count,
            # passing cart count to template
    })

@login_required(login_url='login_page')
def edituser(request, p):
    # Fetch the user object by ID
    user = get_object_or_404(User, id=p)
    deleted_messages=DeletedNotification.objects.filter(user=request.user).values_list('message',flat=True)
    notification=Notification.objects.filter(user=request.user).exclude(id__in=deleted_messages)

    notification_count=notification.count()
    # Get cart count from session
    cart = request.session.get('cart', {})
    cart_count = sum(cart.values())

    return render(request, 'edituser.html', {
        'user': user,
        'cart_count': cart_count,
        'notification_count':notification_count,
    })

def edituserdetails(request, p):
    if request.method == 'POST':
        user = User.objects.get(id=p)
        user.username = request.POST.get('username')
        user.first_name = request.POST.get('first_name')
        user.last_name = request.POST.get('last_name')
        user.email = request.POST.get('email')
        user.age = request.POST.get('age')
        user.address=request.POST.get('add')
        user.phone_number = request.POST.get('phone_number')
        user.save()
        messages.success(request, "Profile updated successfully.")
        return redirect('userhome')

@csrf_exempt
def check_user_exists(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone_number', '').strip()
        current_user_id = request.POST.get('current_user_id')

        try:
            current_user_id = int(current_user_id)
        except (TypeError, ValueError):
            current_user_id = None

        username_exists = User.objects.filter(username=username).exclude(id=current_user_id).exists()
        email_exists = User.objects.filter(email=email).exclude(id=current_user_id).exists()

        # Check only if 'phone_number' is in your custom User model
        phone_exists = False
        if hasattr(User, 'phone_number'):
            phone_exists = User.objects.filter(phone_number=phone).exclude(id=current_user_id).exists()

        return JsonResponse({
            'username_exists': username_exists,
            'email_exists': email_exists,
            'phone_exists': phone_exists,
        })


def reset_password(request,p):
    deleted_messages=DeletedNotification.objects.filter(user=request.user).values_list('message',flat=True)
    notification=Notification.objects.filter(user=request.user).exclude(id__in=deleted_messages)

    notification_count=notification.count()

    cart = request.session.get('cart', {})
    cart_count = sum(cart.values())
    user=User.objects.get(id=p)
    
    if request.method == "POST":
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')

        if new_password != confirm_password:
            messages.error(request, "Passwords do not match.")
        elif not new_password:
            messages.error(request, "Password cannot be empty.")
        else:
            user.set_password(new_password)
            user.save()
            messages.success(request, "Password successfully updated.")
            return redirect('login_page')

    return render(request,'reset_password.html',{'user':user,'cart_count':cart_count,'notification_count':notification_count}) 

@csrf_exempt
def check_current_password(request):
    if request.method == "POST":
        user_id = request.POST.get("user_id")
        current_password = request.POST.get("current_password")
        
        user = User.objects.get(id=user_id)
        is_valid = user.check_password(current_password)

        return JsonResponse({'valid': is_valid})

@login_required(login_url='login_page')
def user_purchase_history(request):
    # ✅ Exclude deleted notifications
    deleted_messages = DeletedNotification.objects.filter(user=request.user).values_list('message', flat=True)
    notifications = Notification.objects.filter(user=request.user).exclude(id__in=deleted_messages)
    notification_count = notifications.count()

    # 🛒 Cart count
    cart = request.session.get('cart', {})
    cart_count = sum(cart.values())

    user = request.user
    purchases = Purchase.objects.filter(user=user).select_related('book')

    purchase_data = []
    total_amount = 0

    for purchase in purchases:
        amount = purchase.book.price * purchase.quantity
        total_amount += amount
        purchase_data.append({
            'title': purchase.book.title,
            'quantity': purchase.quantity,
            'amount': amount,
            'purchase_date': purchase.date,
        })

    return render(request, 'user_purchase_history.html', {
        'purchases': purchase_data,
        'total_amount': total_amount,
        'cart_count': cart_count,
        'user': user,
        'notifications': notifications,
        'notification_count': notification_count  # ✅ pass to template
    })

@csrf_exempt
def check_user_exists(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        phone_number = request.POST.get('phone_number')
        current_user_id = request.POST.get('current_user_id')

        username_exists = User.objects.filter(username=username).exclude(id=current_user_id).exists()
        email_exists = User.objects.filter(email=email).exclude(id=current_user_id).exists()
        phone_exists = User.objects.filter(phone_number=phone_number).exclude(id=current_user_id).exists()

        return JsonResponse({
            'username_exists': username_exists,
            'email_exists': email_exists,
            'phone_exists': phone_exists
        })

@login_required(login_url='login_page')
def search_books(request):
    cart = request.session.get('cart', {})
    cart_count = sum(cart.values())

    # 🔔 Notification count logic
    deleted_messages = DeletedNotification.objects.filter(user=request.user).values_list('message', flat=True)
    notifications = Notification.objects.filter(user=request.user).exclude(id__in=deleted_messages)
    notification_count = notifications.count()

    # 🔍 Search logic
    query = request.GET.get('query', '')
    books = Book.objects.all()

    if query:
        books = books.filter(
            Q(title__icontains=query) | Q(author__icontains=query)
        )

    return render(request, 'search_books.html', {
        'books': books,
        'query': query,
        'cart_count': cart_count,
        'notification_count': notification_count  # 👈 pass to template
    })

@login_required(login_url='login_page')
def search_books1(request):
    query = request.GET.get('query', '')
    if query:
        books = Book.objects.filter(
            Q(title__icontains=query) | Q(author__icontains=query)
        )
    else:
        books = Book.objects.all()

    return render(request, 'userhome.html', {
        'book': books,
        'query': query
    })

@login_required(login_url='login_page')
def search_rental(request):
    query = request.GET.get('query', '')
    
    # Filter only current user's rentals
    rent = Rental.objects.filter(user=request.user)

    if query:
        rent = rent.filter(
            Q(book__title__icontains=query) | Q(book__author__icontains=query)
        )

    # Optional: add cart and notification context if used in template
    cart = request.session.get('cart', {})
    cart_count = sum(cart.values())
    notifications = Notification.objects.filter(user=request.user, is_read=False)

    return render(request, 'rental_history.html', {
        'rentals': rent,
        'query': query,
        'cart_count': cart_count,
        'notifications': notifications,
    })

def purchase_history(request):
    approval_count=PendingRegistration.objects.filter(is_approved=False).count()
    notifications = Notification.objects.filter(user=request.user, is_read=False)
    notification_count = notifications.count()
    cart = request.session.get('cart', {})
    cart_count = sum(cart.values())

    purchases = Purchase.objects.select_related('user', 'book')

    purchase_data = []
    total_amount = 0

    for purchase in purchases:
        amount = purchase.book.price * purchase.quantity
        total_amount += amount
        purchase_data.append({
            'user_name':purchase.user.username,
            'full_name':f"{purchase.user.first_name} {purchase.user.last_name}",
            'title': purchase.book.title,
            'quantity': purchase.quantity,
            'amount': amount,
            'purchase_date': purchase.date
        })

    return render(request, 'purchase_history.html', {
        'purchases': purchase_data,
        'total_amount': total_amount,
        'cart_count': cart_count,
        'notification_count': notification_count,
        'approve':approval_count,
    })

@login_required(login_url='login_page')
def rent_book(request, book_id):
    book = get_object_or_404(Book, id=book_id)

    if book.stock <= 0:
        messages.error(request, 'Book is not available for rent.')
        return redirect('search_books')

    if request.method == 'POST':
        rental_period = int(request.POST.get('rental_period', 7))
        due_date = date.today() + timedelta(days=rental_period)

        Rental.objects.create(
            user=request.user,
            book=book,
            rent_date=date.today(),
            due_date=due_date
        )
        book.stock -= 1
        book.save()

        messages.success(request, f'Book {book.title} rented successfully! Due date: {due_date}')
        return redirect('userhome')

    return render(request, 'rent_book.html', {'book': book})

@login_required(login_url='login_page')
def rental_history(request):
    cart = request.session.get('cart', {})
    cart_count = sum(cart.values())

    deleted_messages = DeletedNotification.objects.filter(user=request.user).values_list('message', flat=True)
    notifications = Notification.objects.filter(user=request.user).exclude(id__in=deleted_messages)
    notification_count = notifications.count()

    rentals = Rental.objects.filter(user=request.user)

    return render(request, 'rental_history.html', {
        'rentals': rentals,
        'cart_count': cart_count,
        'notifications': notifications,
        'notification_count': notification_count  
    })

@login_required(login_url='login_page')
def report_lost(request, rental_id):
    rental = get_object_or_404(Rental, id=rental_id, user=request.user)

    if not rental.is_lost and not rental.returned:
        rental.is_lost = True
        rental.fine_amount = rental.book.price + 50  # Extra fine
        rental.save()

        # 🔥 Delete only the notification related to this rental
        Notification.objects.filter(user=request.user).update(is_deleted=True)

        messages.success(request, f'Book reported as lost. Fine applied: ₹{rental.fine_amount}')
    else:
        messages.warning(request, "Book is already returned or marked as lost.")

    return redirect('rental_history')

@login_required(login_url='login_page')
def return_book(request, rental_id):
    rental = get_object_or_404(Rental, id=rental_id, user=request.user)

    if not rental.returned and not rental.is_lost:
        rental.returned = True
        rental.return_date = timezone.now()

        rental.book.stock += 1
        rental.book.save()
        rental.save()

        # 🔥 Delete notification tied to this rental
        Notification.objects.filter(user=request.user).update(is_deleted=True)

        messages.success(request, f'Book \"{rental.book.title}\" returned successfully. Stock updated.')
    else:
        messages.warning(request, 'Book has already been returned or reported lost.')

    return redirect('rental_history')


def calculate_overdue_fines():
    today = date.today()
    rentals = Rental.objects.filter(returned=False, is_lost=False, due_date__lt=today)

    for rental in rentals:
        # 1. Calculate fine
        overdue_days = (today - rental.due_date).days
        rental.fine_amount = overdue_days * 10  # ₹10 per day fine
        rental.save()

        # 2. Create overdue notification if it doesn't already exist
        if not Notification.objects.filter(user=rental.user, rental=rental).exists():
            Notification.objects.create(
                user=rental.user,
                rental=rental,  # ✅ This is the key
                message=f"Reminder: Book '{rental.book.title}' was due on {rental.due_date.strftime('%b %d, %Y')}."
            )

def rental_display(request):
    notifications = Notification.objects.filter(user=request.user, is_read=False)
    notification_count = notifications.count()
    rent = Rental.objects.all()
    return render(request, 'rental_display.html', {
        'rent': rent,
        'notification_count': notification_count
    })

# Helper function for cart management
def add_to_cart_session(request, book_id, quantity):
    cart = request.session.get('cart', {})
    book_id = str(book_id)
    if book_id in cart:
        cart[book_id] += quantity
    else:
        cart[book_id] = quantity
    request.session['cart'] = cart

# View to add to cart
@login_required(login_url='login_page')
def add_to_cart(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    quantity = int(request.POST.get('quantity', 1))
    if quantity > book.stock:
        messages.error(request, "Not enough stock available.")
        return redirect('userhome')
    add_to_cart_session(request, book.id, quantity)
    messages.success(request, "Book added to cart!")
    return redirect('view_cart')

@login_required(login_url='login_page')
def view_cart(request):
    # ✅ Exclude deleted notifications
    deleted_messages = DeletedNotification.objects.filter(user=request.user).values_list('message', flat=True)
    notifications = Notification.objects.filter(user=request.user).exclude(id__in=deleted_messages)
    notification_count = notifications.count()

    cart = request.session.get('cart', {})
    cart_items = []
    total = Decimal('0.00')

    for book_id, quantity in cart.items():
        book = get_object_or_404(Book, id=book_id)
        item_total = book.price * quantity
        cart_items.append({
            'book': book,
            'quantity': quantity,
            'item_total': item_total,
        })
        total += item_total

    return render(request, 'cart.html', {
        'cart_items': cart_items,
        'total': total,
        'notifications': notifications,
        'notification_count': notification_count  
    })


# Increment quantity
@login_required(login_url='login_page')
def increment_cart(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    cart = request.session.get('cart', {})
    book_id = str(book_id)
    if cart.get(book_id, 0) < book.stock:
        cart[book_id] += 1
    request.session['cart'] = cart
    return redirect('view_cart')

# Decrement quantity
@login_required(login_url='login_page')
def decrement_cart(request, book_id):
    cart = request.session.get('cart', {})
    book_id = str(book_id)
    if cart.get(book_id, 0) > 1:
        cart[book_id] -= 1
    else:
        cart.pop(book_id, None)
    request.session['cart'] = cart
    return redirect('view_cart')

# Dummy checkout/payment
@login_required(login_url='login_page')
def checkout(request):
    cart = request.session.get('cart', {})
    if not cart:
        messages.error(request, "Your cart is empty.")
        return redirect('userhome')

    cart_items = []
    total = Decimal('0.00')
    book_titles = []  # Collect book titles here

    for book_id, quantity in cart.items():
        book = get_object_or_404(Book, id=book_id)
        item_total = book.price * quantity
        cart_items.append({'book': book, 'quantity': quantity, 'item_total': item_total})
        total += item_total

    if request.method == 'POST':
        # Save purchases
        for item in cart_items:
            book = item['book']
            qty = item['quantity']
            Purchase.objects.create(user=request.user, book=book, quantity=qty)
            # Reduce stock
            book.stock -= qty
            book.save()
            book_titles.append(book.title)  # Collect titles inside the loop

        # Clear cart after purchase
        request.session['cart'] = {}

        # Send confirmation email with all books
        subject = "Purchase Confirmation"
        books_list_str = ", ".join(book_titles)
        message = f"Thank you for your purchase! Products: {books_list_str}\n\nTotal Amount: ₹{total}\n\nRegards,\nLibrary"
        send_mail(subject, message, settings.EMAIL_HOST_USER, [request.user.email], fail_silently=False)

        return render(request, 'payment_success.html', {'total': total})

    return render(request, 'checkout.html', {'cart_items': cart_items, 'total': total})

@login_required(login_url='login_page')
def delete_cart(request, book_id):
    cart = request.session.get('cart', {})

    if str(book_id) in cart:
        del cart[str(book_id)]

    request.session['cart'] = cart
    messages.success(request, "Item removed from cart.")
    return redirect('view_cart')

@login_required(login_url='login_page')
def proceedcheckout(request):
    cart = request.session.get('cart', {})
    cart_items = []
    total = Decimal('0.00')

    with transaction.atomic():
        for book_id, quantity in cart.items():
            book = get_object_or_404(Book, id=book_id)

            if book.stock >= quantity:
                book.stock -= quantity
                book.save()

                Purchase.objects.create(user=request.user, book=book, quantity=quantity)
                total += book.price * quantity
            else:
                messages.error(request, f"Insufficient stock for {book.title}")
                return redirect('view_cart')

        # Clear session cart after successful checkout
        request.session['cart'] = {}

    messages.success(request, "Order placed successfully!")
    return render(request, 'payment_success.html', {'total': total})

def payment_success(request):
    return render(request,'payment_success.html')

@login_required(login_url='login_page')
def buy_now(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    cart = request.session.get('cart', {})
    book_id_str = str(book_id)

    # If already in cart, increment by 1 (but do not exceed stock)
    if book_id_str in cart:
        if cart[book_id_str] < book.stock:
            cart[book_id_str] += 1
        else:
            messages.error(request, "No more stock available.")
            return redirect('/')
    else:
        cart[book_id_str] = 1

    request.session['cart'] = cart
    messages.success(request, f"{book.title} added to cart.")
    return redirect('checkout')


def logout_user(request):
    auth.logout(request)
    return redirect('login_page')

def auto_send_overdue_emails():
    today = date.today()
    rentals = Rental.objects.filter(returned=False, is_lost=False, due_date__lt=today)

    for rental in rentals:
        overdue_days = (today - rental.due_date).days
        rental.fine_amount = overdue_days * 10  # ₹10 fine per day

        if not rental.email_sent:
            subject = 'Overdue Book Reminder'
            message = (
                f'Dear {rental.user.first_name},\n\n'
                f'Your rental of "{rental.book.title}" is overdue.\n'
                f'Due Date: {rental.due_date}\n'
                f'Current Fine: ₹{rental.fine_amount}\n\n'
                'Please return the book soon to avoid additional charges.\n\n'
                'Thank you.'
            )
            recipient = rental.user.email

            try:
                send_mail(
                    subject,
                    message,
                    settings.EMAIL_HOST_USER,
                    [recipient],
                    fail_silently=False  # ❗ Important for debugging
                )
                rental.email_sent = True
                print(f"✅ Email sent to {recipient}")
            except Exception as e:
                print(f"❌ Email failed for {recipient}: {e}")

        rental.save()

@login_required
def trigger_auto_send_overdue_emails(request):
    if request.method == 'POST':
        auto_send_overdue_emails()
        messages.success(request, "Overdue email check completed.")
    return redirect('rental_display')

def is_admin(user):
    return user.is_authenticated and user.is_superuser

@user_passes_test(is_admin)
def trigger_auto_send_overdue_emails(request):
    auto_send_overdue_emails()  # calling your helper here
    messages.success(request, "Overdue check completed.")
    return redirect('rental_display')

def start_overdue_email_scheduler():
    def run_task():
        while True:
            print("🔁 Running overdue check...")
            auto_send_overdue_emails()
            time.sleep(24 * 60 * 60)  # Run once every 24 hours

    thread = threading.Thread(target=run_task, daemon=True)
    thread.start()

def generate_due_notifications():
    due_rentals = Rental.objects.filter(due_date__lte=date.today(), returned=False)
    admin_user = User.objects.filter(is_superuser=True).first()

    for rental in due_rentals:
        user = rental.user
        book_title = rental.book.title

        msg_user = f"Reminder: Book '{book_title}' was due on {rental.due_date.strftime('%b %d, %Y')}."
        msg_admin = f"User '{user.username}' has an overdue book: '{book_title}' (Due: {rental.due_date.strftime('%b %d, %Y')})."

        # Exclude deleted messages when checking if already notified
        user_exists = Notification.objects.filter(user=user, message=msg_user, is_deleted=False).exists()
        admin_exists = Notification.objects.filter(user=admin_user, message=msg_admin, is_deleted=False).exists()

        if not user_exists:
            Notification.objects.create(user=user, message=msg_user)

        if admin_user and not admin_exists:
            Notification.objects.create(user=admin_user, message=msg_admin)


def is_admin(user):
    return user.is_authenticated and user.is_superuser

@login_required(login_url='login_page')
def admin_notifications(request):
    # Only show notifications for users who are superusers
    notifications = Notification.objects.filter(user__is_superuser=True, is_read=False)
    approval_count = PendingRegistration.objects.filter(is_approved=False).count()
    
    context = {
        'notifications': notifications,
        'approve': approval_count,
    }
    return render(request, 'admin_notifications.html', context)

# User Notifications – only show current user's notifications
@login_required(login_url='login_page')
def user_notifications(request):
    deleted_messages = DeletedNotification.objects.filter(user=request.user).values_list('message', flat=True)

    notifications = Notification.objects.filter(user=request.user).exclude(id__in=deleted_messages)

    notification_count = notifications.count()  # ✅ This will now be 4, not 5

    return render(request, 'user_notifications.html', {
        'notifications': notifications,
        'notification_count': notification_count,
    })
    
@login_required
def trigger_auto_send_overdue_emails(request):
    if request.method == 'POST':
        auto_send_overdue_emails()
        messages.success(request, "Overdue email check completed.")
    return redirect('rental_display')

def is_admin(user):
    return user.is_authenticated and user.is_superuser

@user_passes_test(is_admin)
def trigger_auto_send_overdue_emails(request):
    auto_send_overdue_emails()  # calling your helper here
    messages.success(request, "Overdue check completed.")
    return redirect('rental_display')

def start_overdue_email_scheduler():
    def run_task():
        while True:
            print("🔁 Running overdue check...")
            auto_send_overdue_emails()
            time.sleep(24 * 60 * 60)  # Run once every 24 hours

    thread = threading.Thread(target=run_task, daemon=True)
    thread.start()

def generate_due_notifications():
    due_rentals = Rental.objects.filter(due_date__lte=date.today(), returned=False)
    admin_user = User.objects.filter(is_superuser=True).first()

    for rental in due_rentals:
        user = rental.user
        book_title = rental.book.title

        msg_user = f"Reminder: Book '{book_title}' was due on {rental.due_date.strftime('%b %d, %Y')}."
        msg_admin = f"User '{user.username}' has an overdue book: '{book_title}' (Due: {rental.due_date.strftime('%b %d, %Y')})."

        # Check if deleted already
        user_deleted = DeletedNotification.objects.filter(user=user, message=msg_user).exists()
        admin_deleted = DeletedNotification.objects.filter(user=admin_user, message=msg_admin).exists()

        if not Notification.objects.filter(user=user, message=msg_user).exists() and not user_deleted:
            Notification.objects.create(user=user, message=msg_user)

        if admin_user and not Notification.objects.filter(user=admin_user, message=msg_admin).exists() and not admin_deleted:
            Notification.objects.create(user=admin_user, message=msg_admin)

def is_admin(user):
    return user.is_authenticated and user.is_superuser

@login_required
@user_passes_test(lambda u: u.is_superuser)
def admin_notifications(request):
    deleted_messages = DeletedNotification.objects.filter(user=request.user).values_list('message', flat=True)
    notifications = Notification.objects.filter(user=request.user, is_read=False).exclude(message__in=deleted_messages)
    approval_count = PendingRegistration.objects.filter(is_approved=False).count()

    return render(request, 'admin_notifications.html', {
        'notifications': notifications,
        'approve': approval_count,
        'notification_count': notifications.count(),
    })

# User Notifications – only show current user's notifications
@login_required
def user_notifications(request):
    cart = request.session.get('cart', {})
    cart_count = sum(cart.values())

    # Exclude deleted messages
    deleted_messages = DeletedNotification.objects.filter(user=request.user).values_list('message', flat=True)
    notifications = Notification.objects.filter(user=request.user).exclude(message__in=deleted_messages)

    notification_count = notifications.count()

    return render(request, 'user_notifications.html', {
        'cart_count': cart_count,
        'notifications': notifications,
        'notification_count': notification_count,
    })
    
@login_required(login_url='login_page')
@user_passes_test(lambda u: u.is_superuser)
def admin_delete_notifications(request, id):
    if request.method == 'POST':
        notification = get_object_or_404(Notification, id=id, user=request.user)
        DeletedNotification.objects.create(user=request.user, message=notification.message)
        notification.delete()

        return redirect('admin_notifications')
    return HttpResponseForbidden("Invalid request")

@login_required
def user_delete_notifications(request, id):
    if request.method == 'POST':
        notification = get_object_or_404(Notification, id=id, user=request.user)
        DeletedNotification.objects.create(user=request.user, message=notification.message)
        notification.delete()

        return redirect('user_notifications')
    return HttpResponseForbidden("Invalid request")




    
 
# game section views

def game_page(request):
    return render(request,"game_page.html")
    
    

  











