class Booking:
    def __init__(self, id, user_id, hotel_id, check_in, check_out, guests, total_price, status):
        self.id = id
        self.user_id = user_id
        self.hotel_id = hotel_id
        self.check_in = check_in
        self.check_out = check_out
        self.guests = guests
        self.total_price = total_price
        self.status = status
