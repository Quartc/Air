import sqlite3
import json
from datetime import datetime

DATABASE = 'instance/rental.db'

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Инициализация базы данных"""
    conn = get_db()
    cursor = conn.cursor()
    
    # Таблица предметов для аренды
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            price REAL NOT NULL,
            photo TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Таблица заказов
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT,
            comment TEXT,
            items TEXT NOT NULL,
            total_price REAL DEFAULT 0,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            confirmed_at TIMESTAMP
        )
    ''')
    
    # Таблица админов
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')
    
    # Добавляем тестового админа
    cursor.execute("SELECT * FROM admins WHERE username = 'admin'")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO admins (username, password) VALUES (?, ?)", 
                      ('admin', 'admin123'))
    
    conn.commit()
    conn.close()

def add_item(name, quantity, price, photo_filename):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO items (name, quantity, price, photo)
        VALUES (?, ?, ?, ?)
    ''', (name, quantity, price, photo_filename))
    conn.commit()
    conn.close()

def get_all_items():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM items ORDER BY created_at DESC")
    items = cursor.fetchall()
    conn.close()
    return items

def get_item(item_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM items WHERE id = ?", (item_id,))
    item = cursor.fetchone()
    conn.close()
    return item

def update_item(item_id, name, quantity, price, photo_filename=None):
    conn = get_db()
    cursor = conn.cursor()
    if photo_filename:
        cursor.execute('''
            UPDATE items 
            SET name = ?, quantity = ?, price = ?, photo = ?
            WHERE id = ?
        ''', (name, quantity, price, photo_filename, item_id))
    else:
        cursor.execute('''
            UPDATE items 
            SET name = ?, quantity = ?, price = ?
            WHERE id = ?
        ''', (name, quantity, price, item_id))
    conn.commit()
    conn.close()

def update_item_quantity(item_id, new_quantity):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE items SET quantity = ? WHERE id = ?", (new_quantity, item_id))
    conn.commit()
    conn.close()

def delete_item(item_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM items WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()

def create_order(full_name, phone, email, comment, cart):
    """Создание заказа с полной информацией о товарах"""
    conn = get_db()
    cursor = conn.cursor()
    
    # Рассчитываем общую сумму
    total_price = sum(item['quantity'] * item['price'] for item in cart.values())
    
    # Сохраняем корзину как JSON для правильного отображения
    cart_data = []
    for item_id, item_data in cart.items():
        cart_data.append({
            'id': int(item_id),
            'name': item_data['name'],
            'quantity': item_data['quantity'],
            'price': item_data['price'],
            'total': item_data['quantity'] * item_data['price'],
            'image': item_data.get('image', '')
        })
    
    items_json = json.dumps(cart_data, ensure_ascii=False)
    
    cursor.execute('''
        INSERT INTO orders (full_name, phone, email, comment, items, total_price, status)
        VALUES (?, ?, ?, ?, ?, ?, 'pending')
    ''', (full_name, phone, email, comment, items_json, total_price))
    
    order_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return order_id

def get_all_orders():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM orders ORDER BY created_at DESC")
    orders = cursor.fetchall()
    conn.close()
    
    # Преобразуем JSON обратно в список
    result = []
    for order in orders:
        order_dict = dict(order)
        try:
            order_dict['items_list'] = json.loads(order['items'])
        except:
            order_dict['items_list'] = []
        result.append(order_dict)
    
    return result

def get_order(order_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
    order = cursor.fetchone()
    conn.close()
    
    if order:
        order_dict = dict(order)
        try:
            order_dict['items_list'] = json.loads(order['items'])
        except:
            order_dict['items_list'] = []
        return order_dict
    return None

def confirm_order(order_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE orders 
        SET status = 'confirmed', confirmed_at = CURRENT_TIMESTAMP
        WHERE id = ?
    ''', (order_id,))
    conn.commit()
    conn.close()

def cancel_order(order_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE orders SET status = 'cancelled' WHERE id = ?", (order_id,))
    conn.commit()
    conn.close()