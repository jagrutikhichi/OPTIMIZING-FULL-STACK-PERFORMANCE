from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from app import mysql, cache  # Add cache here
from app.utils import hash_password, verify_password
from datetime import datetime

customer_bp = Blueprint('customer', __name__, url_prefix='/customer')

# Registration
@customer_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        full_name = request.form['full_name']
        phone = request.form['phone']
        email = request.form['email']
        username = request.form['username']
        password = request.form['password']

        password_hash = hash_password(password)

        cur = mysql.connection.cursor()
        try:
            cur.execute("""
                INSERT INTO users (full_name, phone, email, username, password_hash, role)
                VALUES (%s, %s, %s, %s, %s, 'customer')
            """, (full_name, phone, email, username, password_hash))
            mysql.connection.commit()
            flash('Registration successful. Please log in.', 'success')
            return redirect(url_for('customer.login'))
        except:
            mysql.connection.rollback()
            flash('Username or Email already exists.', 'danger')
        finally:
            cur.close()

    return render_template('auth/register.html')

# Login
@customer_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE username = %s AND role = 'customer'", (username,))
        user = cur.fetchone()
        cur.close()

        if user and verify_password(password, user[5]):
            session['user_id'] = user[0]
            session['username'] = user[4]
            session['role'] = user[6]
            return redirect(url_for('customer.dashboard'))

        flash('Invalid credentials', 'danger')

    return render_template('auth/login.html')

# Dashboard
@customer_bp.route('/dashboard')
def dashboard():
    if session.get('role') != 'customer':
        return redirect(url_for('customer.login'))

    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT b.id, h.name, b.check_in_date, b.check_out_date, b.guests, b.total_price, b.status
        FROM bookings b
        JOIN hotels h ON b.hotel_id = h.id
        WHERE b.user_id = %s
        ORDER BY b.created_at DESC
    """, (session['user_id'],))
    bookings = cur.fetchall()
    cur.close()

    return render_template('customer/dashboard.html', bookings=bookings, username=session['username'])

# View Hotels (with caching)
@customer_bp.route('/hotels')
@cache.cached(timeout=60, key_prefix='hotels_listing')
def view_hotels():
    if session.get('role') != 'customer':
        return redirect(url_for('customer.login'))

    cur = mysql.connection.cursor()
    today = datetime.today().strftime('%Y-%m-%d')

    cur.execute("""
        SELECT h.id, h.name, h.location, h.description, h.price_per_night,
               h.rooms_available, h.image_path,
               (h.rooms_available - IFNULL(SUM(b.guests), 0)) AS available_rooms
        FROM hotels h
        LEFT JOIN bookings b ON h.id = b.hotel_id
            AND b.status = 'booked'
            AND %s < b.check_out_date
        GROUP BY h.id
    """, (today,))

    hotels = cur.fetchall()
    cur.close()

    return render_template('customer/hotels.html', hotels=hotels)

# Book Hotel
@customer_bp.route('/book/<int:hotel_id>', methods=['GET', 'POST'])
def book_hotel(hotel_id):
    if session.get('role') != 'customer':
        return redirect(url_for('customer.login'))

    cur = mysql.connection.cursor()
    cur.execute("SELECT id, name, price_per_night, rooms_available FROM hotels WHERE id = %s", (hotel_id,))
    hotel = cur.fetchone()

    if not hotel:
        flash("Hotel not found", "danger")
        return redirect(url_for('customer.view_hotels'))

    if request.method == 'POST':
        check_in = request.form['check_in']
        check_out = request.form['check_out']
        guests = int(request.form['guests'])

        try:
            d1 = datetime.strptime(check_in, "%Y-%m-%d")
            d2 = datetime.strptime(check_out, "%Y-%m-%d")
            nights = (d2 - d1).days
            if nights <= 0:
                raise ValueError("Invalid date range")
        except Exception:
            flash("Invalid check-in or check-out date", "danger")
            return redirect(url_for('customer.book_hotel', hotel_id=hotel_id))

        cur.execute("""
            SELECT SUM(guests) FROM bookings
            WHERE hotel_id = %s AND status = 'booked' AND (
                (%s < check_out_date AND %s >= check_in_date) OR
                (%s > check_in_date AND %s <= check_out_date)
            )
        """, (hotel_id, check_in, check_in, check_out, check_out))

        already_booked = cur.fetchone()[0] or 0
        available_rooms = hotel[3] - already_booked

        if guests > available_rooms:
            flash(f"Only {available_rooms} room(s) available for selected dates.", "warning")
            cur.close()
            return redirect(url_for('customer.book_hotel', hotel_id=hotel_id))

        total_price = nights * hotel[2]

        cur.execute("""
            INSERT INTO bookings (user_id, hotel_id, check_in_date, check_out_date, guests, total_price, status)
            VALUES (%s, %s, %s, %s, %s, %s, 'booked')
        """, (session['user_id'], hotel_id, check_in, check_out, guests, total_price))
        mysql.connection.commit()
        cur.close()

        cache.delete('hotels_listing')  
        flash("Booking successful!", "success")
        return redirect(url_for('customer.dashboard'))

    cur.close()
    return render_template('customer/book_hotel.html', hotel=hotel)

# Edit Booking
@customer_bp.route('/edit_booking/<int:booking_id>', methods=['GET', 'POST'])
def edit_booking(booking_id):
    if session.get('role') != 'customer':
        return redirect(url_for('customer.login'))

    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT b.id, b.hotel_id, h.name, h.price_per_night, h.rooms_available,
               b.check_in_date, b.check_out_date, b.guests
        FROM bookings b
        JOIN hotels h ON b.hotel_id = h.id
        WHERE b.id = %s AND b.user_id = %s
    """, (booking_id, session['user_id']))

    booking = cur.fetchone()
    if not booking:
        flash("Booking not found", "danger")
        cur.close()
        return redirect(url_for('customer.dashboard'))

    if request.method == 'POST':
        check_in = request.form['check_in']
        check_out = request.form['check_out']
        guests = int(request.form['guests'])

        try:
            d1 = datetime.strptime(check_in, "%Y-%m-%d")
            d2 = datetime.strptime(check_out, "%Y-%m-%d")
            nights = (d2 - d1).days
            if nights <= 0:
                raise ValueError("Invalid date range")
        except Exception:
            flash("Invalid date input", "danger")
            return redirect(url_for('customer.edit_booking', booking_id=booking_id))

        cur.execute("""
            SELECT SUM(guests) FROM bookings
            WHERE hotel_id = %s AND status = 'booked' AND id != %s AND (
                (%s < check_out_date AND %s >= check_in_date) OR
                (%s > check_in_date AND %s <= check_out_date)
            )
        """, (booking[1], booking_id, check_in, check_in, check_out, check_out))

        already_booked = cur.fetchone()[0] or 0
        available_rooms = booking[4] - already_booked

        if guests > available_rooms:
            flash(f"Only {available_rooms} room(s) available for selected dates.", "warning")
            cur.close()
            return redirect(url_for('customer.edit_booking', booking_id=booking_id))

        total_price = nights * booking[3]

        cur.execute("""
            UPDATE bookings
            SET check_in_date = %s, check_out_date = %s, guests = %s, total_price = %s
            WHERE id = %s AND user_id = %s
        """, (check_in, check_out, guests, total_price, booking_id, session['user_id']))
        mysql.connection.commit()
        cur.close()

        cache.delete('hotels_listing')  
        flash("Booking updated successfully!", "success")
        return redirect(url_for('customer.dashboard'))

    cur.close()
    return render_template('customer/edit_booking.html', booking=booking)

# Delete Booking
@customer_bp.route('/delete_booking/<int:booking_id>', methods=['POST'])
def delete_booking(booking_id):
    if session.get('role') != 'customer':
        return redirect(url_for('customer.login'))

    cur = mysql.connection.cursor()
    cur.execute("""
        DELETE FROM bookings
        WHERE id = %s AND user_id = %s
    """, (booking_id, session['user_id']))
    mysql.connection.commit()
    cur.close()

    cache.delete('hotels_listing')  
    flash("Booking cancelled.", "info")
    return redirect(url_for('customer.dashboard'))
