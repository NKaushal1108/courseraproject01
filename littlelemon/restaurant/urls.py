from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

urlpatterns = [
    # Djoser auth endpoints
    path('auth/', include('djoser.urls')),
    path('auth/', include('djoser.urls.authtoken')),
    
    # Categories
    path('api/categories', views.categories, name='categories'),
    
    # Menu items
    path('api/menu-items', views.menu_items, name='menu-items'),
    path('api/menu-items/<int:pk>', views.menu_item_detail, name='menu-item-detail'),
    
    # Cart
    path('api/cart/menu-items', views.cart, name='cart'),
    
    # Orders
    path('api/orders', views.orders, name='orders'),
    path('api/orders/<int:pk>', views.order_detail, name='order-detail'),
    
    # Managers
    path('api/groups/manager/users', views.managers, name='managers'),
    path('api/groups/manager/users/<int:pk>', views.manager_detail, name='manager-detail'),
    
    # Delivery crew
    path('api/groups/delivery-crew/users', views.delivery_crew, name='delivery-crew'),
    path('api/groups/delivery-crew/users/<int:pk>', views.delivery_crew_detail, name='delivery-crew-detail'),
    
    # Featured item (item of the day)
    path('api/menu-items/featured', views.featured_item, name='featured-item'),
    
    # Bookings
    path('api/bookings', views.bookings, name='bookings'),
    path('api/reservations', views.reservations, name='reservations'),
    
    # Booking form page
    path('book/', views.book, name='book'),
    
    # HTML pages
    path('', views.home, name='home'),
    path('menu/', views.menu, name='menu'),
    path('menu/<int:pk>/', views.menu_item, name='menu_item'),
]
