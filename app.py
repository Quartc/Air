from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import os
import json
from werkzeug.utils import secure_filename
from database import (
    init_db, get_all_items, get_item, create_order, 
    get_all_orders, confirm_order, cancel_order, get_order,
    add_item, update_item, delete_item, update_item_quantity
)

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this-in-production-12345'

# Настройки загрузки фото
UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Инициализация БД
init_db()

@app.context_processor
def utility_processor():
    def cart_count():
        cart = session.get('cart', {})
        return sum(item['quantity'] for item in cart.values())
    return dict(cart_count=cart_count)

# Главная страница
@app.route('/')
def index():
    items = get_all_items()
    return render_template('index.html', items=items)

# Добавление в корзину
@app.route('/api/add_to_cart/<int:item_id>', methods=['POST'])
def api_add_to_cart(item_id):
    data = request.get_json()
    quantity = int(data.get('quantity', 1))
    item = get_item(item_id)
    
    if not item:
        return jsonify({'success': False, 'error': 'Товар не найден'}), 404
    
    cart = session.get('cart', {})
    item_id_str = str(item_id)
    
    if item_id_str in cart:
        new_quantity = cart[item_id_str]['quantity'] + quantity
    else:
        new_quantity = quantity
    
    if new_quantity > item['quantity']:
        return jsonify({'success': False, 'error': f'Доступно только {item["quantity"]} шт.'}), 400
    
    if item_id_str in cart:
        cart[item_id_str]['quantity'] = new_quantity
    else:
        cart[item_id_str] = {
            'name': item['name'],
            'quantity': quantity,
            'price': item['price'],
            'max_quantity': item['quantity'],
            'image': item['photo']
        }
    
    session['cart'] = cart
    total_items = sum(item['quantity'] for item in cart.values())
    
    return jsonify({'success': True, 'cart_count': total_items})

# Обновление корзины
@app.route('/api/update_cart/<int:item_id>', methods=['POST'])
def api_update_cart(item_id):
    data = request.get_json()
    quantity = int(data.get('quantity', 0))
    cart = session.get('cart', {})
    item_id_str = str(item_id)
    
    if quantity <= 0:
        if item_id_str in cart:
            del cart[item_id_str]
    else:
        item = get_item(item_id)
        if item and quantity <= item['quantity']:
            cart[item_id_str]['quantity'] = quantity
        else:
            return jsonify({'success': False, 'error': 'Недопустимое количество'}), 400
    
    session['cart'] = cart
    total_items = sum(item['quantity'] for item in cart.values())
    total_price = sum(item['quantity'] * item['price'] for item in cart.values())
    
    return jsonify({'success': True, 'cart_count': total_items, 'total_price': total_price})

# Просмотр корзины
@app.route('/cart')
def view_cart():
    cart = session.get('cart', {})
    total = sum(item['quantity'] * item['price'] for item in cart.values())
    return render_template('cart.html', cart=cart, total=total)

# Удаление из корзины
@app.route('/api/remove_from_cart/<int:item_id>', methods=['DELETE'])
def api_remove_from_cart(item_id):
    cart = session.get('cart', {})
    if str(item_id) in cart:
        del cart[str(item_id)]
    session['cart'] = cart
    total_items = sum(item['quantity'] for item in cart.values())
    return jsonify({'success': True, 'cart_count': total_items})

# Оформление заказа (исправленная версия)
@app.route('/checkout', methods=['POST'])
def checkout():
    cart = session.get('cart', {})
    if not cart:
        return redirect(url_for('index'))
    
    full_name = request.form.get('full_name')
    phone = request.form.get('phone')
    email = request.form.get('email', '')
    comment = request.form.get('comment', '')
    
    if not full_name or not phone:
        cart_total = sum(item['quantity'] * item['price'] for item in cart.values())
        return render_template('cart.html', cart=cart, total=cart_total, 
                             error='Пожалуйста, заполните все обязательные поля')
    
    # Создаем заказ с полной информацией
    order_id = create_order(full_name, phone, email, comment, cart)
    
    # Очищаем корзину
    session.pop('cart', None)
    
    return render_template('order_success.html', order_id=order_id)

# АДМИНКА
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if username == 'admin' and password == 'admin123':
            session['admin_logged_in'] = True
            return redirect(url_for('admin_dashboard'))
        else:
            return render_template('admin_login.html', error='Неверный логин или пароль')
    
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/admin')
@admin_required
def admin_dashboard():
    items = get_all_items()
    orders = get_all_orders()
    pending_orders = [o for o in orders if o['status'] == 'pending']
    confirmed_orders = [o for o in orders if o['status'] == 'confirmed']
    
    total_revenue = sum(o.get('total_price', 0) for o in orders if o['status'] == 'confirmed')
    
    return render_template('admin_dashboard.html', 
                         items=items, 
                         orders=orders,
                         pending_count=len(pending_orders),
                         confirmed_count=len(confirmed_orders),
                         total_revenue=total_revenue)

@app.route('/admin/items')
@admin_required
def admin_items():
    items = get_all_items()
    return render_template('admin_items.html', items=items)

@app.route('/admin/item/add', methods=['GET', 'POST'])
@admin_required
def admin_add_item():
    if request.method == 'POST':
        name = request.form.get('name')
        quantity = int(request.form.get('quantity'))
        price = float(request.form.get('price'))
        
        photo = request.files.get('photo')
        photo_filename = None
        
        if photo and allowed_file(photo.filename):
            photo_filename = secure_filename(photo.filename)
            import time
            name_part = photo_filename.rsplit('.', 1)
            photo_filename = f"{int(time.time())}_{name_part[0]}.{name_part[1]}"
            photo.save(os.path.join(app.config['UPLOAD_FOLDER'], photo_filename))
        
        add_item(name, quantity, price, photo_filename)
        return redirect(url_for('admin_items'))
    
    return render_template('admin_item_form.html', item=None)

@app.route('/admin/item/edit/<int:item_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit_item(item_id):
    item = get_item(item_id)
    if not item:
        return redirect(url_for('admin_items'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        quantity = int(request.form.get('quantity'))
        price = float(request.form.get('price'))
        
        photo = request.files.get('photo')
        photo_filename = item['photo']
        
        if photo and allowed_file(photo.filename):
            photo_filename = secure_filename(photo.filename)
            import time
            name_part = photo_filename.rsplit('.', 1)
            photo_filename = f"{int(time.time())}_{name_part[0]}.{name_part[1]}"
            photo.save(os.path.join(app.config['UPLOAD_FOLDER'], photo_filename))
        
        update_item(item_id, name, quantity, price, photo_filename)
        return redirect(url_for('admin_items'))
    
    return render_template('admin_item_form.html', item=item)

@app.route('/admin/item/delete/<int:item_id>')
@admin_required
def admin_delete_item(item_id):
    delete_item(item_id)
    return redirect(url_for('admin_items'))

@app.route('/admin/orders')
@admin_required
def admin_orders():
    orders = get_all_orders()
    return render_template('admin_orders.html', orders=orders)

@app.route('/admin/order/confirm/<int:order_id>')
@admin_required
def admin_confirm_order(order_id):
    # Получаем заказ
    order = get_order(order_id)
    
    if order:
        # Списываем количество товаров
        for item in order.get('items_list', []):
            db_item = get_item(item['id'])
            if db_item:
                new_quantity = db_item['quantity'] - item['quantity']
                if new_quantity >= 0:
                    update_item_quantity(item['id'], new_quantity)
    
    confirm_order(order_id)
    return redirect(url_for('admin_orders'))

@app.route('/admin/order/cancel/<int:order_id>')
@admin_required
def admin_cancel_order(order_id):
    cancel_order(order_id)
    return redirect(url_for('admin_orders'))

if __name__ == '__main__':
    app.run(debug=True)