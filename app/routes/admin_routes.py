from flask import Blueprint, render_template, request, redirect, url_for, session, flash, current_app
from werkzeug.utils import secure_filename
import os
from app import mysql, cache
from app.utils import hash_password, verify_password
import MySQLdb.cursors

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

# Adding this function to check if file is allowed
def allowed_file(filename):
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Admin Login and Auto-Register
@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    default_admin = {
        'full_name': 'Admin',
        'phone': '7452321456',
        'email': 'admin@gmail.com',
        'username': 'admin',
        'password': 'admin123'
    }

    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM users WHERE username = %s AND role = 'admin'", (default_admin['username'],))
    if not cur.fetchone():
        hashed_pw = hash_password(default_admin['password'])
        cur.execute("""
            INSERT INTO users (full_name, phone, email, username, password_hash, role)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (default_admin['full_name'], default_admin['phone'], default_admin['email'],
              default_admin['username'], hashed_pw, 'admin'))
        mysql.connection.commit()
        flash('Default admin created. Use username: admin, password: admin123', 'info')
    cur.close()

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cur.execute("SELECT * FROM users WHERE username = %s AND role = 'admin'", (username,))
        user = cur.fetchone()
        cur.close()

        if user and verify_password(password, user['password_hash']):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            return redirect(url_for('admin.dashboard'))

        flash('Invalid credentials', 'danger')

    return render_template('auth/login.html')



# Admin Dashboard with Caching
@admin_bp.route('/dashboard')
@cache.cached(timeout=20)
def dashboard():
    if session.get('role') != 'admin':
        return redirect(url_for('admin.login'))

    print("Querying DB...")

    cur = mysql.connection.cursor()

    # Explain for performance
    cur.execute("EXPLAIN SELECT * FROM hotels")
    explain_hotels = cur.fetchall()

    cur.execute("SELECT * FROM hotels")
    hotels = cur.fetchall()

    cur.execute("""
        EXPLAIN SELECT b.*, u.full_name, h.name FROM bookings b
        JOIN users u ON b.user_id = u.id
        JOIN hotels h ON b.hotel_id = h.id
        ORDER BY b.created_at DESC
    """)
    explain_bookings = cur.fetchall()

    cur.execute("""
        SELECT b.*, u.full_name, h.name FROM bookings b
        JOIN users u ON b.user_id = u.id
        JOIN hotels h ON b.hotel_id = h.id
        ORDER BY b.created_at DESC
    """)
    bookings = cur.fetchall()

    cur.close()

    return render_template('admin/dashboard.html', hotels=hotels, bookings=bookings,
                           explain_hotels=explain_hotels, explain_bookings=explain_bookings)


# Add Hotel
@admin_bp.route('/add-hotel', methods=['GET', 'POST'])
def add_hotel():
    if session.get('role') != 'admin':
        return redirect(url_for('admin.login'))

    if request.method == 'POST':
        name = request.form['name']
        location = request.form['location']
        description = request.form['description']
        price = request.form['price']
        rooms = request.form['rooms']
        image = request.files.get('image')

        rel_image_path = None
        if image and image.filename != '' and allowed_file(image.filename):
            filename = secure_filename(image.filename)
            
            # Create uploads directory if it doesn't exist
            upload_folder = os.path.join(current_app.static_folder, 'uploads')
            os.makedirs(upload_folder, exist_ok=True)
            
            # Save the image
            image_path = os.path.join(upload_folder, filename)
            image.save(image_path)
            
            # Store only the filename in database
            rel_image_path = filename
            
            print(f"Image saved to: {image_path}")  # Debug print

        cur = mysql.connection.cursor()
        cur.execute("""
            INSERT INTO hotels (name, location, description, price_per_night, rooms_available, image_path)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (name, location, description, price, rooms, rel_image_path))
        mysql.connection.commit()
        cur.close()

        flash('Hotel added successfully', 'success')
        cache.clear()
        return redirect(url_for('admin.dashboard'))

    return render_template('admin/add_hotel.html')

# Edit Hotel
@admin_bp.route('/edit-hotel/<int:hotel_id>', methods=['GET', 'POST'])
def edit_hotel(hotel_id):
    if session.get('role') != 'admin':
        return redirect(url_for('admin.login'))

    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM hotels WHERE id = %s", (hotel_id,))
    hotel = cur.fetchone()

    if request.method == 'POST':
        name = request.form['name']
        location = request.form['location']
        description = request.form['description']
        price = request.form['price']
        rooms = request.form['rooms']
        image = request.files.get('image')

        if image and image.filename and allowed_file(image.filename):
            filename = secure_filename(image.filename)
            
            # Create uploads directory if it doesn't exist
            upload_folder = os.path.join(current_app.static_folder, 'uploads')
            os.makedirs(upload_folder, exist_ok=True)
            
            # Save the new image
            image_path = os.path.join(upload_folder, filename)
            image.save(image_path)
            
            # Store only the filename
            rel_image_path = filename
            
            print(f"Image updated and saved to: {image_path}")  # Debug print
        else:
            # Keep the existing image filename
            rel_image_path = hotel[6]

        cur.execute("""
            UPDATE hotels
            SET name = %s, location = %s, description = %s, price_per_night = %s, rooms_available = %s, image_path = %s
            WHERE id = %s
        """, (name, location, description, price, rooms, rel_image_path, hotel_id))
        mysql.connection.commit()
        cur.close()
        flash('Hotel updated', 'success')
        cache.clear()
        return redirect(url_for('admin.dashboard'))

    return render_template('admin/edit_hotel.html', hotel=hotel)


# Delete Hotel
@admin_bp.route('/delete-hotel/<int:hotel_id>', methods=['POST'])
def delete_hotel(hotel_id):
    if session.get('role') != 'admin':
        return redirect(url_for('admin.login'))

    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM hotels WHERE id = %s", (hotel_id,))
    mysql.connection.commit()
    cur.close()

    flash('Hotel deleted', 'success')
    cache.clear()
    return redirect(url_for('admin.dashboard'))


# View All Bookings Page
@admin_bp.route('/bookings')
def view_bookings():
    if 'username' not in session or session.get('role') != 'admin':
        return redirect(url_for('admin.login'))

    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT b.id, u.username, u.email, h.name, b.check_in_date, b.check_out_date,
            b.guests, b.total_price, b.status, b.created_at
        FROM bookings b
        JOIN users u ON b.user_id = u.id
        JOIN hotels h ON b.hotel_id = h.id
        ORDER BY b.created_at DESC
    """)

    bookings = cur.fetchall()
    cur.close()

    return render_template('admin/view_bookings.html', bookings=bookings)


@admin_bp.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('admin.login'))