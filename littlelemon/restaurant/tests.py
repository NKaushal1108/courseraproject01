from django.test import TestCase, Client
from django.contrib.auth.models import User, Group
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from .models import Category, MenuItem, Booking, Cart, Order, OrderItem
from datetime import date, timedelta


class CategoryModelTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(
            slug='test-category',
            title='Test Category'
        )
    
    def test_category_str(self):
        self.assertEqual(str(self.category), 'Test Category')
    
    def test_category_fields(self):
        self.assertEqual(self.category.slug, 'test-category')
        self.assertEqual(self.category.title, 'Test Category')


class MenuItemModelTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(
            slug='appetizers',
            title='Appetizers'
        )
        self.menu_item = MenuItem.objects.create(
            title='Greek Salad',
            price=12.50,
            featured=True,
            category=self.category,
            description='Fresh vegetables with feta cheese'
        )
    
    def test_menu_item_str(self):
        self.assertEqual(str(self.menu_item), 'Greek Salad')
    
    def test_menu_item_fields(self):
        self.assertEqual(self.menu_item.title, 'Greek Salad')
        self.assertEqual(float(self.menu_item.price), 12.50)
        self.assertTrue(self.menu_item.featured)
        self.assertEqual(self.menu_item.category, self.category)


class BookingModelTest(TestCase):
    def setUp(self):
        tomorrow = date.today() + timedelta(days=1)
        self.booking = Booking.objects.create(
            first_name='John Doe',
            reservation_date=tomorrow,
            reservation_slot=14
        )
    
    def test_booking_str(self):
        self.assertIn('John Doe', str(self.booking))
    
    def test_booking_fields(self):
        self.assertEqual(self.booking.first_name, 'John Doe')
        self.assertEqual(self.booking.reservation_slot, 14)


class MenuAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + self.token.key)
        
        self.category = Category.objects.create(
            slug='appetizers',
            title='Appetizers'
        )
        self.menu_item = MenuItem.objects.create(
            title='Greek Salad',
            price=12.50,
            featured=False,
            category=self.category,
            description='Fresh vegetables'
        )
    
    def test_get_menu_items(self):
        url = reverse('menu-items')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('results', response.data)
    
    def test_create_menu_item_as_staff(self):
        self.user.is_staff = True
        self.user.save()
        url = reverse('menu-items')
        data = {
            'title': 'New Item',
            'price': '15.00',
            'category_id': self.category.id,
            'featured': False
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
    
    def test_create_menu_item_as_non_staff(self):
        url = reverse('menu-items')
        data = {
            'title': 'New Item',
            'price': '15.00',
            'category_id': self.category.id
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
    
    def test_get_menu_item_detail(self):
        url = reverse('menu-item-detail', kwargs={'pk': self.menu_item.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], 'Greek Salad')


class BookingAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        tomorrow = date.today() + timedelta(days=1)
        self.booking_data = {
            'first_name': 'Jane Doe',
            'reservation_date': str(tomorrow),
            'reservation_slot': 15
        }
    
    def test_create_booking(self):
        url = reverse('bookings')
        response = self.client.post(url, self.booking_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Booking.objects.count(), 1)
    
    def test_get_bookings(self):
        tomorrow = date.today() + timedelta(days=1)
        Booking.objects.create(
            first_name='Test User',
            reservation_date=tomorrow,
            reservation_slot=14
        )
        url = reverse('bookings')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
    
    def test_duplicate_booking_prevention(self):
        tomorrow = date.today() + timedelta(days=1)
        Booking.objects.create(
            first_name='First User',
            reservation_date=tomorrow,
            reservation_slot=14
        )
        url = reverse('bookings')
        duplicate_data = {
            'first_name': 'Second User',
            'reservation_date': str(tomorrow),
            'reservation_slot': 14
        }
        response = self.client.post(url, duplicate_data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class AuthenticationTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
    
    def test_user_registration(self):
        url = '/auth/users/'
        data = {
            'username': 'newuser',
            'password': 'newpass123',
            'email': 'newuser@example.com'
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
    
    def test_user_login(self):
        url = '/auth/token/login/'
        data = {
            'username': 'testuser',
            'password': 'testpass123'
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('auth_token', response.data)
    
    def test_protected_endpoint_without_auth(self):
        url = reverse('menu-items')
        client = APIClient()
        response = client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class CartAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + self.token.key)
        
        self.category = Category.objects.create(
            slug='appetizers',
            title='Appetizers'
        )
        self.menu_item = MenuItem.objects.create(
            title='Greek Salad',
            price=12.50,
            featured=False,
            category=self.category
        )
    
    def test_add_to_cart(self):
        url = reverse('cart')
        data = {
            'menuitem_id': self.menu_item.id,
            'quantity': 2
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Cart.objects.filter(user=self.user).count(), 1)
    
    def test_get_cart(self):
        Cart.objects.create(
            user=self.user,
            menuitem=self.menu_item,
            quantity=2,
            unit_price=12.50,
            price=25.00
        )
        url = reverse('cart')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
    
    def test_delete_cart(self):
        Cart.objects.create(
            user=self.user,
            menuitem=self.menu_item,
            quantity=1,
            unit_price=12.50,
            price=12.50
        )
        url = reverse('cart')
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Cart.objects.filter(user=self.user).count(), 0)


class OrderAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + self.token.key)
        
        self.category = Category.objects.create(
            slug='appetizers',
            title='Appetizers'
        )
        self.menu_item = MenuItem.objects.create(
            title='Greek Salad',
            price=12.50,
            featured=False,
            category=self.category
        )
        Cart.objects.create(
            user=self.user,
            menuitem=self.menu_item,
            quantity=2,
            unit_price=12.50,
            price=25.00
        )
    
    def test_create_order(self):
        url = reverse('orders')
        response = self.client.post(url, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Order.objects.filter(user=self.user).count(), 1)
        self.assertEqual(Cart.objects.filter(user=self.user).count(), 0)
    
    def test_get_orders(self):
        order = Order.objects.create(user=self.user, total=25.00)
        OrderItem.objects.create(
            order=order,
            menuitem=self.menu_item,
            quantity=2,
            unit_price=12.50,
            price=25.00
        )
        url = reverse('orders')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)


class HTMLPagesTest(TestCase):
    def setUp(self):
        self.client = Client()
    
    def test_home_page(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'index.html')
    
    def test_menu_page(self):
        category = Category.objects.create(slug='appetizers', title='Appetizers')
        MenuItem.objects.create(
            title='Greek Salad',
            price=12.50,
            category=category
        )
        response = self.client.get('/menu/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'menu.html')
    
    def test_book_page(self):
        response = self.client.get('/book/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'book.html')
