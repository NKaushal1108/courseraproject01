from rest_framework import generics, viewsets, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from rest_framework.response import Response
from django.shortcuts import get_object_or_404, render
from django.contrib.auth.models import User, Group
from django.db.models import Q

from .models import MenuItem, Category, Cart, Order, OrderItem, Booking
from .serializers import (
    CategorySerializer, MenuItemSerializer, CartSerializer,
    OrderSerializer, OrderItemSerializer, UserSerializer, BookingSerializer
)

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def categories(request):
    if request.method == 'GET':
        categories = Category.objects.all()
        serializer = CategorySerializer(categories, many=True)
        return Response(serializer.data)
    elif request.method == 'POST':
        if not request.user.is_staff:
            return Response({'message': 'Not authorized'}, status=status.HTTP_403_FORBIDDEN)
        serializer = CategorySerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def menu_items(request):
    if request.method == 'GET':
        items = MenuItem.objects.select_related('category').all()
        
        # Filtering
        category = request.query_params.get('category')
        if category:
            items = items.filter(category__slug=category)
        
        # Search
        search = request.query_params.get('search')
        if search:
            items = items.filter(Q(title__icontains=search) | Q(description__icontains=search))
        
        # Sorting
        ordering = request.query_params.get('ordering')
        if ordering:
            ordering_fields = ordering.split(',')
            items = items.order_by(*ordering_fields)
        
        # Pagination
        perpage = request.query_params.get('perpage', default=10)
        page = request.query_params.get('page', default=1)
        
        try:
            perpage = int(perpage)
            page = int(page)
        except ValueError:
            perpage = 10
            page = 1
        
        start = (page - 1) * perpage
        end = start + perpage
        
        serializer = MenuItemSerializer(items[start:end], many=True)
        return Response({
            'count': items.count(),
            'next': f'?page={page+1}&perpage={perpage}' if end < items.count() else None,
            'previous': f'?page={page-1}&perpage={perpage}' if page > 1 else None,
            'results': serializer.data
        })
    
    elif request.method == 'POST':
        if not request.user.is_staff:
            return Response({'message': 'Not authorized'}, status=status.HTTP_403_FORBIDDEN)
        serializer = MenuItemSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def menu_item_detail(request, pk):
    item = get_object_or_404(MenuItem, pk=pk)
    
    if request.method == 'GET':
        serializer = MenuItemSerializer(item)
        return Response(serializer.data)
    
    if not request.user.is_staff:
        return Response({'message': 'Not authorized'}, status=status.HTTP_403_FORBIDDEN)
    
    if request.method == 'PUT' or request.method == 'PATCH':
        serializer = MenuItemSerializer(item, data=request.data, partial=request.method == 'PATCH')
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

@api_view(['GET', 'POST', 'DELETE'])
@permission_classes([IsAuthenticated])
def cart(request):
    if request.method == 'GET':
        cart_items = Cart.objects.filter(user=request.user).select_related('menuitem')
        serializer = CartSerializer(cart_items, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = CartSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        Cart.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def orders(request):
    if request.method == 'GET':
        if request.user.groups.filter(name='Manager').exists():
            orders = Order.objects.all()
        elif request.user.groups.filter(name='Delivery crew').exists():
            orders = Order.objects.filter(delivery_crew=request.user)
        else:
            orders = Order.objects.filter(user=request.user)
        
        orders = orders.prefetch_related('orderitems__menuitem')
        serializer = OrderSerializer(orders, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        cart_items = Cart.objects.filter(user=request.user)
        if not cart_items.exists():
            return Response({'message': 'Cart is empty'}, status=status.HTTP_400_BAD_REQUEST)
        
        total = sum(item.price for item in cart_items)
        order = Order.objects.create(user=request.user, total=total)
        
        for cart_item in cart_items:
            OrderItem.objects.create(
                order=order,
                menuitem=cart_item.menuitem,
                quantity=cart_item.quantity,
                unit_price=cart_item.unit_price,
                price=cart_item.price
            )
        
        cart_items.delete()
        serializer = OrderSerializer(order)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def order_detail(request, pk):
    order = get_object_or_404(Order, pk=pk)
    
    # Check permissions
    is_manager = request.user.groups.filter(name='Manager').exists()
    is_delivery = request.user.groups.filter(name='Delivery crew').exists()
    is_owner = order.user == request.user
    
    if not (is_manager or is_delivery or is_owner):
        return Response({'message': 'Not authorized'}, status=status.HTTP_403_FORBIDDEN)
    
    if request.method == 'GET':
        if is_delivery and order.delivery_crew != request.user:
            return Response({'message': 'Not authorized'}, status=status.HTTP_403_FORBIDDEN)
        serializer = OrderSerializer(order)
        return Response(serializer.data)
    
    elif request.method == 'PUT' or request.method == 'PATCH':
        if is_manager:
            # Manager can assign delivery crew and update status
            if 'delivery_crew_id' in request.data:
                delivery_crew_id = request.data['delivery_crew_id']
                if delivery_crew_id:
                    delivery_crew = get_object_or_404(User, id=delivery_crew_id)
                    if not delivery_crew.groups.filter(name='Delivery crew').exists():
                        return Response({'message': 'User is not in Delivery crew'}, status=status.HTTP_400_BAD_REQUEST)
                    order.delivery_crew = delivery_crew
                else:
                    order.delivery_crew = None
            
            if 'status' in request.data:
                order.status = request.data['status']
            
            order.save()
            serializer = OrderSerializer(order)
            return Response(serializer.data)
        
        elif is_delivery:
            # Delivery crew can only update status
            if 'status' in request.data:
                order.status = request.data['status']
                order.save()
                serializer = OrderSerializer(order)
                return Response(serializer.data)
            return Response({'message': 'Delivery crew can only update status'}, status=status.HTTP_403_FORBIDDEN)
        
        return Response({'message': 'Not authorized'}, status=status.HTTP_403_FORBIDDEN)
    
    elif request.method == 'DELETE':
        if not is_manager:
            return Response({'message': 'Not authorized'}, status=status.HTTP_403_FORBIDDEN)
        order.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

@api_view(['GET', 'POST'])
@permission_classes([IsAdminUser])
def managers(request):
    manager_group, _ = Group.objects.get_or_create(name='Manager')
    
    if request.method == 'GET':
        managers = User.objects.filter(groups=manager_group)
        serializer = UserSerializer(managers, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        username = request.data.get('username')
        if not username:
            return Response({'message': 'username is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        user = get_object_or_404(User, username=username)
        manager_group.user_set.add(user)
        return Response({'message': 'User added to Manager group'}, status=status.HTTP_201_CREATED)

@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def manager_detail(request, pk):
    manager_group = get_object_or_404(Group, name='Manager')
    user = get_object_or_404(User, pk=pk)
    manager_group.user_set.remove(user)
    return Response({'message': 'User removed from Manager group'}, status=status.HTTP_200_OK)

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def delivery_crew(request):
    if not request.user.groups.filter(name='Manager').exists():
        return Response({'message': 'Not authorized'}, status=status.HTTP_403_FORBIDDEN)
    
    delivery_group, _ = Group.objects.get_or_create(name='Delivery crew')
    
    if request.method == 'GET':
        crew = User.objects.filter(groups=delivery_group)
        serializer = UserSerializer(crew, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        username = request.data.get('username')
        if not username:
            return Response({'message': 'username is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        user = get_object_or_404(User, username=username)
        delivery_group.user_set.add(user)
        return Response({'message': 'User added to Delivery crew'}, status=status.HTTP_201_CREATED)

@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delivery_crew_detail(request, pk):
    if not request.user.groups.filter(name='Manager').exists():
        return Response({'message': 'Not authorized'}, status=status.HTTP_403_FORBIDDEN)
    
    delivery_group = get_object_or_404(Group, name='Delivery crew')
    user = get_object_or_404(User, pk=pk)
    delivery_group.user_set.remove(user)
    return Response({'message': 'User removed from Delivery crew'}, status=status.HTTP_200_OK)

@api_view(['GET', 'PATCH'])
@permission_classes([IsAuthenticated])
def featured_item(request):
    if request.method == 'GET':
        featured = MenuItem.objects.filter(featured=True).first()
        if featured:
            serializer = MenuItemSerializer(featured)
            return Response(serializer.data)
        return Response({'message': 'No featured item'}, status=status.HTTP_404_NOT_FOUND)
    
    elif request.method == 'PATCH':
        if not request.user.groups.filter(name='Manager').exists():
            return Response({'message': 'Not authorized'}, status=status.HTTP_403_FORBIDDEN)
        
        menuitem_id = request.data.get('menuitem_id')
        if not menuitem_id:
            return Response({'message': 'menuitem_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        # Unset all featured items
        MenuItem.objects.filter(featured=True).update(featured=False)
        
        # Set new featured item
        menuitem = get_object_or_404(MenuItem, id=menuitem_id)
        menuitem.featured = True
        menuitem.save()
        
        serializer = MenuItemSerializer(menuitem)
        return Response(serializer.data)

@api_view(['GET', 'POST'])
@permission_classes([AllowAny])
def bookings(request):
    if request.method == 'GET':
        bookings = Booking.objects.all()
        
        # Filter by date if provided
        date = request.query_params.get('date')
        if date:
            bookings = bookings.filter(reservation_date=date)
        
        serializer = BookingSerializer(bookings, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        # Check for duplicate booking
        reservation_date = request.data.get('reservation_date')
        reservation_slot = request.data.get('reservation_slot')
        
        if reservation_date and reservation_slot:
            existing_booking = Booking.objects.filter(
                reservation_date=reservation_date,
                reservation_slot=reservation_slot
            ).exists()
            
            if existing_booking:
                return Response(
                    {'message': 'This time slot is already booked for this date'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        serializer = BookingSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([AllowAny])
def reservations(request):
    # Get date from query parameters
    date = request.query_params.get('date')
    bookings = Booking.objects.all()
    
    if date:
        bookings = bookings.filter(reservation_date=date)
    
    serializer = BookingSerializer(bookings, many=True)
    return Response(serializer.data)

def book(request):
    return render(request, 'book.html')

def home(request):
    return render(request, 'index.html')

def menu(request):
    menu_items = MenuItem.objects.select_related('category').all()
    # Format menu items for template
    menu_list = []
    for item in menu_items:
        menu_list.append({
            'id': item.id,
            'name': item.title,
            'price': item.price,
        })
    return render(request, 'menu.html', {'menu': menu_list})

def menu_item(request, pk):
    item = get_object_or_404(MenuItem, pk=pk)
    menu_item_data = {
        'id': item.id,
        'name': item.title,
        'price': item.price,
        'description': item.description if item.description else 'No description available.',
        'image': None,  # Can be extended if images are added
    }
    return render(request, 'menu_item.html', {'item': menu_item_data})