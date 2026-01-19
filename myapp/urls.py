from django.urls import path
from .import views

urlpatterns = [
    path('',views.home,name='home'),

    path('book',views.book,name='book'),
    path('add_book',views.add_book,name='add_book'),
    path('showbook',views.showbook,name='showbook'),
    path('edit/<int:p>',views.edit,name='edit'),
    path('edit_details/<int:p>',views.edit_details,name='edit_details'),
    path('delete/<int:p>',views.delete,name='delete'),

    path('login_page',views.login_page,name='login_page'),
    path('login_fun',views.login_fun,name='login_fun'),

    path('adminhome',views.adminhome,name='adminhome'),
    path('adminapproval',views.adminapproval,name='adminapproval'),
    path('approve/<int:id>/', views.approve_user, name='approve_user'),
    path('disapprove/<int:id>/', views.disapprove_user, name='disapprove_user'),
    path('logout_admin',views.logout_admin,name='logout_admin'),
    path('adminuser',views.adminuser,name='adminuser'),
    path('admin_delete/<int:p>',views.admin_delete,name='admin_delete'),
    path('aboutus',views.aboutus,name='aboutus'),

    path('signuppage',views.signuppage,name='signuppage'),
    path('user_register_fun',views.user_register_fun,name='user_register_fun'),

     path('userhome',views.userhome,name='userhome'),
     path('edituser/<int:p>',views.edituser,name='edituser'),
     path('edituserdetails/<int:p>',views.edituserdetails,name='edituserdetails'),
     path('check_user_exists/', views.check_user_exists, name='check_user_exists'),
     path('check_current_password/', views.check_current_password, name='check_current_password'),
     path('logout_user',views.logout_user,name='logout_user'),
     path('purchase_history',views.purchase_history,name='purchase_history'),
     path('reset_password/<int:p>',views.reset_password,name='reset_password'),
     path('purchase-history/', views.user_purchase_history, name='user_purchase_history'),
     path('user_notifications',views.user_notifications,name='user_notifications'),
     path('admin_notifications',views.admin_notifications,name='admin_notifications'),
     path('admin_delete_notifications/<int:id>/', views.admin_delete_notifications, name='admin_delete_notifications'),
     path('user_delete_notifications/<int:id>',views.user_delete_notifications,name='user_delete_notifications'),

    path('check_user_exists/', views.check_user_exists, name='check_user_exists'),
    path('search_books',views.search_books,name='search_books'),
    path('search_books1',views.search_books1,name='search_books1'),
    path('search_rental',views.search_rental,name='search_rental'),
    path('rent_book/<int:book_id>',views.rent_book,name='rent_book'),
    path('rental_history',views.rental_history,name='rental_history'),
    path('report_lost/<int:rental_id>',views.report_lost,name='report_lost'),
    path('rental_display',views.rental_display,name='rental_display'),
    path('return_book/<int:rental_id>/', views.return_book, name='return_book'),
    path('auto_send_overdue/', views.trigger_auto_send_overdue_emails, name='auto_send_overdue'),
    

    
    path('view_cart',views.view_cart,name='view_cart'),
    path('add_to_cart/<int:book_id>',views.add_to_cart,name='add_to_cart'),
    path('cart/increment/<int:book_id>/', views.increment_cart, name='increment_cart'),
    path('cart/decrement/<int:book_id>/', views.decrement_cart, name='decrement_cart'),
    path('cart/delete/<int:book_id>/', views.delete_cart, name='delete_cart'),
    path('checkout',views.checkout,name='checkout'),
    path('proceedcheckout',views.proceedcheckout,name='proceedcheckout'),
    path('payment_sucess',views.payment_success,name='payment_success'),
    path('buy_now/<int:book_id>/', views.buy_now, name='buy_now'),



    # game urls
    path("game_page",views.game_page,name="game_page"),
]