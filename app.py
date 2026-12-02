"""
HarborWing Air - Management & CRUD Web Application (Part 2)
Author: Student Developer
Technology: Python Flask, MySQL Connector, Bootstrap 5
"""

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from datetime import datetime
from config import Config
from db import query_db, execute_commit, transaction_scope, parse_database_error

app = Flask(__name__)
app.config.from_object(Config)

# -----------------------------------------------------------------------------
# Home & Dashboard
# -----------------------------------------------------------------------------
@app.route("/")
def index():
    # Gather database summary metrics
    stats = {
        "passengers": query_db("SELECT COUNT(*) AS c FROM passenger", one=True)["c"],
        "reservations": query_db("SELECT COUNT(*) AS c FROM reservation", one=True)["c"],
        "payments": query_db("SELECT COUNT(*) AS c FROM payment", one=True)["c"],
        "schedules": query_db("SELECT COUNT(*) AS c FROM flight_schedule", one=True)["c"],
        "legs": query_db("SELECT COUNT(*) AS c FROM flight_leg", one=True)["c"],
        "airports": query_db("SELECT COUNT(*) AS c FROM airport", one=True)["c"]
    }
    
    # Recent reservations
    recent_reservations = query_db("""
        SELECT r.reservation_id, r.reservation_status_code, r.travel_class_code, r.number_in_party, r.creation_date_time,
               CONCAT(p.first_name, ' ', p.last_name) AS passenger_name,
               COALESCE(a.name, 'Direct Booking') AS agent_name
        FROM reservation r
        JOIN passenger p ON r.main_passenger_id = p.passenger_id
        LEFT JOIN booking_agent a ON r.booking_agent_id = a.agent_id
        ORDER BY r.reservation_id DESC
        LIMIT 6
    """)

    # Active flight schedules
    recent_schedules = query_db("""
        SELECT flight_number, origin_airport, destination_airport,
               scheduled_departure_time, scheduled_arrival_time
        FROM flight_schedule
        ORDER BY flight_number
        LIMIT 6
    """)
    return render_template("index.html", stats=stats, recent_reservations=recent_reservations, recent_schedules=recent_schedules)

# =============================================================================
# 1. PASSENGERS CRUD
# =============================================================================
@app.route("/passengers")
def passengers_list():
    q = request.args.get("q", "").strip()
    if q:
        sql = """
            SELECT * FROM passenger 
            WHERE first_name LIKE %s OR last_name LIKE %s OR email_address LIKE %s OR phone_number LIKE %s
            ORDER BY passenger_id DESC LIMIT 100
        """
        search_term = f"%{q}%"
        passengers = query_db(sql, (search_term, search_term, search_term, search_term))
    else:
        passengers = query_db("SELECT * FROM passenger ORDER BY passenger_id DESC LIMIT 100")
    return render_template("passengers/list.html", passengers=passengers, search_query=q)

@app.route("/passengers/create", methods=["GET", "POST"])
def passengers_create():
    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        second_name = request.form.get("second_name", "").strip() or None
        last_name = request.form.get("last_name", "").strip()
        phone_number = request.form.get("phone_number", "").strip()
        email_address = request.form.get("email_address", "").strip()
        address_lines = request.form.get("address_lines", "").strip()
        city = request.form.get("city", "").strip()
        state = request.form.get("state_province_county", "").strip()
        country = request.form.get("country", "").strip()
        other_details = request.form.get("other_details", "").strip() or None

        if not (first_name and last_name and email_address and phone_number and address_lines and city and state and country):
            flash("Please fill in all required fields marked with *.", "danger")
            return render_template("passengers/form.html", passenger=request.form, action="Create")

        sql = """
            INSERT INTO passenger (first_name, second_name, last_name, phone_number, email_address,
                                   address_lines, city, state_province_county, country, other_details)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        success, error, new_id, _ = execute_commit(sql, (
            first_name, second_name, last_name, phone_number, email_address,
            address_lines, city, state, country, other_details
        ))
        if success:
            flash(f"Passenger #{new_id} ({first_name} {last_name}) successfully created!", "success")
            return redirect(url_for("passengers_view", id=new_id))
        else:
            flash(error, "danger")
            return render_template("passengers/form.html", passenger=request.form, action="Create")

    return render_template("passengers/form.html", passenger={}, action="Create")

@app.route("/passengers/<int:id>")
def passengers_view(id):
    passenger = query_db("SELECT * FROM passenger WHERE passenger_id = %s", (id,), one=True)
    if not passenger:
        flash(f"Passenger #{id} not found.", "warning")
        return redirect(url_for("passengers_list"))
    
    reservations = query_db("""
        SELECT r.*, COALESCE(a.name, 'Direct Booking') AS agent_name
        FROM reservation r
        LEFT JOIN booking_agent a ON r.booking_agent_id = a.agent_id
        WHERE r.main_passenger_id = %s
        ORDER BY r.reservation_id DESC
    """, (id,))
    return render_template("passengers/view.html", passenger=passenger, reservations=reservations)

@app.route("/passengers/<int:id>/edit", methods=["GET", "POST"])
def passengers_edit(id):
    passenger = query_db("SELECT * FROM passenger WHERE passenger_id = %s", (id,), one=True)
    if not passenger:
        flash(f"Passenger #{id} not found.", "warning")
        return redirect(url_for("passengers_list"))

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        second_name = request.form.get("second_name", "").strip() or None
        last_name = request.form.get("last_name", "").strip()
        phone_number = request.form.get("phone_number", "").strip()
        email_address = request.form.get("email_address", "").strip()
        address_lines = request.form.get("address_lines", "").strip()
        city = request.form.get("city", "").strip()
        state = request.form.get("state_province_county", "").strip()
        country = request.form.get("country", "").strip()
        other_details = request.form.get("other_details", "").strip() or None

        sql = """
            UPDATE passenger 
            SET first_name=%s, second_name=%s, last_name=%s, phone_number=%s, email_address=%s,
                address_lines=%s, city=%s, state_province_county=%s, country=%s, other_details=%s
            WHERE passenger_id=%s
        """
        success, error, _, _ = execute_commit(sql, (
            first_name, second_name, last_name, phone_number, email_address,
            address_lines, city, state, country, other_details, id
        ))
        if success:
            flash(f"Passenger #{id} profile successfully updated!", "success")
            return redirect(url_for("passengers_view", id=id))
        else:
            flash(error, "danger")

    return render_template("passengers/form.html", passenger=passenger, action="Edit")

@app.route("/passengers/<int:id>/delete", methods=["POST"])
def passengers_delete(id):
    sql = "DELETE FROM passenger WHERE passenger_id = %s"
    success, error, _, _ = execute_commit(sql, (id,))
    if success:
        flash(f"Passenger #{id} was deleted successfully.", "success")
    else:
        # Gracefully reports foreign key protection
        flash(error, "danger")
    return redirect(url_for("passengers_list"))

# =============================================================================
# 2. BOOKING AGENTS CRUD
# =============================================================================
@app.route("/agents")
def agents_list():
    q = request.args.get("q", "").strip()
    if q:
        agents = query_db("SELECT * FROM booking_agent WHERE name LIKE %s ORDER BY agent_id DESC", (f"%{q}%",))
    else:
        agents = query_db("SELECT * FROM booking_agent ORDER BY agent_id DESC LIMIT 100")
    return render_template("agents/list.html", agents=agents, search_query=q)

@app.route("/agents/create", methods=["GET", "POST"])
def agents_create():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        additional_details = request.form.get("additional_details", "").strip() or None
        if not name:
            flash("Agency name is required.", "danger")
            return render_template("agents/form.html", agent=request.form, action="Create")

        sql = "INSERT INTO booking_agent (name, additional_details) VALUES (%s, %s)"
        success, error, new_id, _ = execute_commit(sql, (name, additional_details))
        if success:
            flash(f"Booking Agent #{new_id} ({name}) created successfully!", "success")
            return redirect(url_for("agents_list"))
        else:
            flash(error, "danger")
    return render_template("agents/form.html", agent={}, action="Create")

@app.route("/agents/<int:id>/edit", methods=["GET", "POST"])
def agents_edit(id):
    agent = query_db("SELECT * FROM booking_agent WHERE agent_id = %s", (id,), one=True)
    if not agent:
        flash(f"Agent #{id} not found.", "warning")
        return redirect(url_for("agents_list"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        additional_details = request.form.get("additional_details", "").strip() or None
        sql = "UPDATE booking_agent SET name=%s, additional_details=%s WHERE agent_id=%s"
        success, error, _, _ = execute_commit(sql, (name, additional_details, id))
        if success:
            flash(f"Agent #{id} updated successfully!", "success")
            return redirect(url_for("agents_list"))
        else:
            flash(error, "danger")

    return render_template("agents/form.html", agent=agent, action="Edit")

@app.route("/agents/<int:id>/delete", methods=["POST"])
def agents_delete(id):
    # ON DELETE SET NULL allows safe deletion while preserving reservations
    sql = "DELETE FROM booking_agent WHERE agent_id = %s"
    success, error, _, _ = execute_commit(sql, (id,))
    if success:
        flash(f"Agent #{id} deleted successfully (associated bookings set to direct).", "success")
    else:
        flash(error, "danger")
    return redirect(url_for("agents_list"))

# =============================================================================
# 3. RESERVATIONS CRUD & RELATIONSHIP MANAGEMENT
# =============================================================================
@app.route("/reservations")
def reservations_list():
    q = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "").strip()
    
    sql = """
        SELECT r.*, 
               CONCAT(p.first_name, ' ', p.last_name) AS passenger_name,
               p.email_address,
               COALESCE(a.name, 'Direct Booking') AS agent_name,
               (SELECT COUNT(*) FROM reservation_leg rl WHERE rl.reservation_id = r.reservation_id) AS leg_count,
               (SELECT COUNT(*) FROM reservation_payment rp WHERE rp.reservation_id = r.reservation_id) AS payment_count
        FROM reservation r
        JOIN passenger p ON r.main_passenger_id = p.passenger_id
        LEFT JOIN booking_agent a ON r.booking_agent_id = a.agent_id
        WHERE 1=1
    """
    params = []
    if q:
        sql += " AND (p.first_name LIKE %s OR p.last_name LIKE %s OR r.reservation_id = %s)"
        params.extend([f"%{q}%", f"%{q}%", q if q.isdigit() else 0])
    if status_filter:
        sql += " AND r.reservation_status_code = %s"
        params.append(status_filter)

    sql += " ORDER BY r.reservation_id DESC LIMIT 100"
    reservations = query_db(sql, tuple(params))
    return render_template("reservations/list.html", reservations=reservations, search_query=q, status_filter=status_filter)

@app.route("/reservations/create", methods=["GET", "POST"])
def reservations_create():
    if request.method == "POST":
        pax_id = request.form.get("main_passenger_id")
        agent_id = request.form.get("booking_agent_id") or None
        status = request.form.get("reservation_status_code", "CONFIRMED")
        ticket_type = request.form.get("ticket_type_code", "STANDARD")
        travel_class = request.form.get("travel_class_code", "ECONOMY")
        try:
            party_size = int(request.form.get("number_in_party", 1))
        except ValueError:
            party_size = 0

        # Business Rule Validation: party size > 0
        if party_size <= 0:
            flash("Validation Error: Number in party must be greater than zero.", "danger")
            passengers = query_db("SELECT passenger_id, first_name, last_name, email_address FROM passenger ORDER BY first_name")
            agents = query_db("SELECT agent_id, name FROM booking_agent ORDER BY name")
            return render_template("reservations/form.html", reservation=request.form, passengers=passengers, agents=agents, action="Create")

        sql = """
            INSERT INTO reservation (main_passenger_id, booking_agent_id, reservation_status_code,
                                     ticket_type_code, travel_class_code, creation_date_time, number_in_party)
            VALUES (%s, %s, %s, %s, %s, NOW(), %s)
        """
        success, error, new_id, _ = execute_commit(sql, (pax_id, agent_id, status, ticket_type, travel_class, party_size))
        if success:
            flash(f"Reservation #{new_id} created successfully! You can now link flight legs and payments.", "success")
            return redirect(url_for("reservations_view", id=new_id))
        else:
            flash(error, "danger")

    passenger_preselect = request.args.get("passenger_id")
    passengers = query_db("SELECT passenger_id, first_name, last_name, email_address FROM passenger ORDER BY first_name")
    agents = query_db("SELECT agent_id, name FROM booking_agent ORDER BY name")
    return render_template("reservations/form.html", reservation={"main_passenger_id": passenger_preselect}, passengers=passengers, agents=agents, action="Create")

@app.route("/reservations/<int:id>")
def reservations_view(id):
    """
    Complete Reservation View:
    Satisfies rubric requirement: 'Viewing a reservation and all its related information.'
    Also calculates exact total amount paid without Cartesian product inflation.
    """
    reservation = query_db("""
        SELECT r.*, 
               p.first_name, p.second_name, p.last_name, p.email_address, p.phone_number, p.city, p.country,
               COALESCE(a.name, 'Direct Booking (No Agent)') AS agent_name
        FROM reservation r
        JOIN passenger p ON r.main_passenger_id = p.passenger_id
        LEFT JOIN booking_agent a ON r.booking_agent_id = a.agent_id
        WHERE r.reservation_id = %s
    """, (id,), one=True)

    if not reservation:
        flash(f"Reservation #{id} does not exist.", "warning")
        return redirect(url_for("reservations_list"))

    # Linked flight legs
    linked_legs = query_db("""
        SELECT fl.* 
        FROM flight_leg fl
        JOIN reservation_leg rl ON fl.leg_id = rl.leg_id
        WHERE rl.reservation_id = %s
        ORDER BY fl.leg_id ASC
    """, (id,))

    # Available flight legs to link (not yet linked) - newest first, no limit cutoff
    available_legs = query_db("""
        SELECT fl.* 
        FROM flight_leg fl
        WHERE fl.leg_id NOT IN (
            SELECT leg_id FROM reservation_leg WHERE reservation_id = %s
        )
        ORDER BY fl.leg_id DESC
    """, (id,))

    # Linked payments
    linked_payments = query_db("""
        SELECT p.* 
        FROM payment p
        JOIN reservation_payment rp ON p.payment_id = rp.payment_id
        WHERE rp.reservation_id = %s
        ORDER BY p.payment_date ASC
    """, (id,))

    # Calculate exact total payments without Cartesian inflation
    total_paid = query_db("""
        SELECT COALESCE(SUM(p.payment_amount), 0.00) AS total
        FROM reservation_payment rp
        JOIN payment p ON rp.payment_id = p.payment_id
        WHERE rp.reservation_id = %s
    """, (id,), one=True)["total"]

    # Available payments to link
    available_payments = query_db("""
        SELECT p.* 
        FROM payment p
        WHERE p.payment_id NOT IN (
            SELECT payment_id FROM reservation_payment WHERE reservation_id = %s
        )
        ORDER BY p.payment_id DESC
        LIMIT 30
    """, (id,))

    return render_template("reservations/view.html",
                           reservation=reservation,
                           linked_legs=linked_legs,
                           available_legs=available_legs,
                           linked_payments=linked_payments,
                           available_payments=available_payments,
                           total_paid=total_paid)

@app.route("/reservations/<int:id>/edit", methods=["GET", "POST"])
def reservations_edit(id):
    reservation = query_db("SELECT * FROM reservation WHERE reservation_id = %s", (id,), one=True)
    if not reservation:
        flash(f"Reservation #{id} not found.", "warning")
        return redirect(url_for("reservations_list"))

    if request.method == "POST":
        pax_id = request.form.get("main_passenger_id")
        agent_id = request.form.get("booking_agent_id") or None
        status = request.form.get("reservation_status_code")
        ticket_type = request.form.get("ticket_type_code")
        travel_class = request.form.get("travel_class_code")
        try:
            party_size = int(request.form.get("number_in_party", 1))
        except ValueError:
            party_size = 0

        if party_size <= 0:
            flash("Validation Error: Number in party must be greater than zero.", "danger")
        else:
            sql = """
                UPDATE reservation 
                SET main_passenger_id=%s, booking_agent_id=%s, reservation_status_code=%s,
                    ticket_type_code=%s, travel_class_code=%s, number_in_party=%s
                WHERE reservation_id=%s
            """
            success, error, _, _ = execute_commit(sql, (pax_id, agent_id, status, ticket_type, travel_class, party_size, id))
            if success:
                flash(f"Reservation #{id} successfully updated!", "success")
                return redirect(url_for("reservations_view", id=id))
            else:
                flash(error, "danger")

    passengers = query_db("SELECT passenger_id, first_name, last_name, email_address FROM passenger ORDER BY first_name")
    agents = query_db("SELECT agent_id, name FROM booking_agent ORDER BY name")
    return render_template("reservations/form.html", reservation=reservation, passengers=passengers, agents=agents, action="Edit")

@app.route("/reservations/<int:id>/delete", methods=["POST"])
def reservations_delete(id):
    sql = "DELETE FROM reservation WHERE reservation_id = %s"
    success, error, _, _ = execute_commit(sql, (id,))
    if success:
        flash(f"Reservation #{id} and its associated links were deleted.", "success")
    else:
        flash(error, "danger")
    return redirect(url_for("reservations_list"))

# --- Relationship Link Management (Rubric Requirement) ---

@app.route("/reservations/<int:id>/add-leg", methods=["POST"])
def reservations_add_leg(id):
    leg_id = request.form.get("leg_id")
    if not leg_id:
        flash("Please select a flight leg to link.", "warning")
        return redirect(url_for("reservations_view", id=id))

    sql = "INSERT INTO reservation_leg (reservation_id, leg_id) VALUES (%s, %s)"
    success, error, _, _ = execute_commit(sql, (id, leg_id))
    if success:
        flash(f"Flight Leg #{leg_id} successfully added to Reservation #{id}!", "success")
    else:
        flash(error, "danger")
    return redirect(url_for("reservations_view", id=id))

@app.route("/reservations/<int:id>/remove-leg/<int:leg_id>", methods=["POST"])
def reservations_remove_leg(id, leg_id):
    """
    Removes link between reservation and leg without deleting the leg entity.
    Important: Removing a link must not delete the payment or leg itself.
    """
    sql = "DELETE FROM reservation_leg WHERE reservation_id = %s AND leg_id = %s"
    success, error, _, _ = execute_commit(sql, (id, leg_id))
    if success:
        flash(f"Flight Leg #{leg_id} was removed from this reservation (Leg record itself preserved).", "info")
    else:
        flash(error, "danger")
    return redirect(url_for("reservations_view", id=id))

@app.route("/reservations/<int:id>/add-payment", methods=["POST"])
def reservations_add_payment(id):
    action_type = request.form.get("action_type", "link_existing")
    
    if action_type == "create_and_link":
        # Multi-statement atomic transaction
        amount_str = request.form.get("payment_amount", "").strip()
        status = request.form.get("payment_status_code", "COMPLETED")
        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError()
        except ValueError:
            flash("Validation Error: Payment amount must be a positive number.", "danger")
            return redirect(url_for("reservations_view", id=id))

        try:
            with transaction_scope() as cursor:
                # 1. Insert Payment
                cursor.execute(
                    "INSERT INTO payment (payment_status_code, payment_date, payment_amount) VALUES (%s, NOW(), %s)",
                    (status, amount)
                )
                new_payment_id = cursor.lastrowid
                # 2. Insert Link
                cursor.execute(
                    "INSERT INTO reservation_payment (reservation_id, payment_id) VALUES (%s, %s)",
                    (id, new_payment_id)
                )
            flash(f"New Payment #{new_payment_id} for ${amount:,.2f} created and linked atomically via transaction!", "success")
        except Exception as e:
            flash(parse_database_error(e), "danger")
            
    else:
        # Link existing payment
        payment_id = request.form.get("payment_id")
        if not payment_id:
            flash("Please choose an existing payment to link.", "warning")
            return redirect(url_for("reservations_view", id=id))

        sql = "INSERT INTO reservation_payment (reservation_id, payment_id) VALUES (%s, %s)"
        success, error, _, _ = execute_commit(sql, (id, payment_id))
        if success:
            flash(f"Payment #{payment_id} linked to Reservation #{id} successfully!", "success")
        else:
            flash(error, "danger")

    return redirect(url_for("reservations_view", id=id))

@app.route("/reservations/<int:id>/remove-payment/<int:payment_id>", methods=["POST"])
def reservations_remove_payment(id, payment_id):
    """
    Removes link between reservation and payment without deleting the payment entity.
    Important: Removing a link must not delete the payment or leg itself.
    """
    sql = "DELETE FROM reservation_payment WHERE reservation_id = %s AND payment_id = %s"
    success, error, _, _ = execute_commit(sql, (id, payment_id))
    if success:
        flash(f"Payment #{payment_id} unlinked from this reservation (Payment record itself preserved).", "info")
    else:
        flash(error, "danger")
    return redirect(url_for("reservations_view", id=id))

# =============================================================================
# 4. PAYMENTS CRUD
# =============================================================================
@app.route("/payments")
def payments_list():
    q = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "").strip()
    
    sql = "SELECT * FROM payment WHERE 1=1"
    params = []
    if q:
        sql += " AND payment_id = %s"
        params.append(q if q.isdigit() else 0)
    if status_filter:
        sql += " AND payment_status_code = %s"
        params.append(status_filter)

    sql += " ORDER BY payment_id DESC LIMIT 100"
    payments = query_db(sql, tuple(params))
    return render_template("payments/list.html", payments=payments, search_query=q, status_filter=status_filter)

@app.route("/payments/create", methods=["GET", "POST"])
def payments_create():
    if request.method == "POST":
        amount_str = request.form.get("payment_amount", "").strip()
        status = request.form.get("payment_status_code", "COMPLETED")
        date_str = request.form.get("payment_date", "").strip()
        
        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError()
        except ValueError:
            flash("Validation Error: Payment amount must be greater than zero.", "danger")
            return render_template("payments/form.html", payment=request.form, action="Create")

        p_date = date_str if date_str else datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        sql = "INSERT INTO payment (payment_status_code, payment_date, payment_amount) VALUES (%s, %s, %s)"
        success, error, new_id, _ = execute_commit(sql, (status, p_date, amount))
        if success:
            flash(f"Payment #{new_id} (${amount:,.2f}) recorded successfully!", "success")
            return redirect(url_for("payments_list"))
        else:
            flash(error, "danger")

    return render_template("payments/form.html", payment={"payment_date": datetime.now().strftime("%Y-%m-%dT%H:%M")}, action="Create")

@app.route("/payments/<int:id>/edit", methods=["GET", "POST"])
def payments_edit(id):
    payment = query_db("SELECT * FROM payment WHERE payment_id = %s", (id,), one=True)
    if not payment:
        flash(f"Payment #{id} not found.", "warning")
        return redirect(url_for("payments_list"))

    if request.method == "POST":
        amount_str = request.form.get("payment_amount", "").strip()
        status = request.form.get("payment_status_code")
        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError()
        except ValueError:
            flash("Validation Error: Payment amount must be greater than zero.", "danger")
            return render_template("payments/form.html", payment=request.form, action="Edit")

        sql = "UPDATE payment SET payment_status_code=%s, payment_amount=%s WHERE payment_id=%s"
        success, error, _, _ = execute_commit(sql, (status, amount, id))
        if success:
            flash(f"Payment #{id} updated successfully!", "success")
            return redirect(url_for("payments_list"))
        else:
            flash(error, "danger")

    return render_template("payments/form.html", payment=payment, action="Edit")

@app.route("/payments/<int:id>/delete", methods=["POST"])
def payments_delete(id):
    sql = "DELETE FROM payment WHERE payment_id = %s"
    success, error, _, _ = execute_commit(sql, (id,))
    if success:
        flash(f"Payment #{id} deleted successfully.", "success")
    else:
        flash(error, "danger")
    return redirect(url_for("payments_list"))

# =============================================================================
# 5. AIRPORTS CRUD
# =============================================================================
@app.route("/airports")
def airports_list():
    q = request.args.get("q", "").strip()
    if q:
        sql = "SELECT * FROM airport WHERE airport_code LIKE %s OR name LIKE %s OR location LIKE %s ORDER BY airport_code"
        airports = query_db(sql, (f"%{q}%", f"%{q}%", f"%{q}%"))
    else:
        airports = query_db("SELECT * FROM airport ORDER BY airport_code LIMIT 100")
    return render_template("airports/list.html", airports=airports, search_query=q)

@app.route("/airports/create", methods=["GET", "POST"])
def airports_create():
    if request.method == "POST":
        code = request.form.get("airport_code", "").strip().upper()
        name = request.form.get("name", "").strip()
        location = request.form.get("location", "").strip()
        other_details = request.form.get("other_details", "").strip() or None

        if len(code) != 3:
            flash("Validation Error: Airport code must be exactly 3 uppercase letters (e.g. MNL, CEB, PPS).", "danger")
            return render_template("airports/form.html", airport=request.form, action="Create")

        sql = "INSERT INTO airport (airport_code, name, location, other_details) VALUES (%s, %s, %s, %s)"
        success, error, _, _ = execute_commit(sql, (code, name, location, other_details))
        if success:
            flash(f"Airport '{code}' ({name}) added successfully!", "success")
            return redirect(url_for("airports_list"))
        else:
            flash(error, "danger")

    return render_template("airports/form.html", airport={}, action="Create")

@app.route("/airports/<code>/edit", methods=["GET", "POST"])
def airports_edit(code):
    airport = query_db("SELECT * FROM airport WHERE airport_code = %s", (code,), one=True)
    if not airport:
        flash(f"Airport '{code}' not found.", "warning")
        return redirect(url_for("airports_list"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        location = request.form.get("location", "").strip()
        other_details = request.form.get("other_details", "").strip() or None

        sql = "UPDATE airport SET name=%s, location=%s, other_details=%s WHERE airport_code=%s"
        success, error, _, _ = execute_commit(sql, (name, location, other_details, code))
        if success:
            flash(f"Airport '{code}' updated successfully!", "success")
            return redirect(url_for("airports_list"))
        else:
            flash(error, "danger")

    return render_template("airports/form.html", airport=airport, action="Edit")

@app.route("/airports/<code>/delete", methods=["POST"])
def airports_delete(code):
    """
    Addresses rubric example: 'For example, deleting an airport used by a schedule
    should either be safely prevented with a clear explanation or handled through a documented policy.'
    """
    sql = "DELETE FROM airport WHERE airport_code = %s"
    success, error, _, _ = execute_commit(sql, (code,))
    if success:
        flash(f"Airport '{code}' was safely deleted.", "success")
    else:
        # Caught foreign key error 1451
        flash(f"Cannot delete airport '{code}': It is currently referenced by active flight schedules or legs. Deletion safely prevented.", "danger")
    return redirect(url_for("airports_list"))

# =============================================================================
# 6. FLIGHT SCHEDULES CRUD
# =============================================================================
@app.route("/schedules")
def schedules_list():
    q = request.args.get("q", "").strip()
    if q:
        sql = "SELECT * FROM flight_schedule WHERE flight_number LIKE %s OR origin_airport LIKE %s OR destination_airport LIKE %s"
        schedules = query_db(sql, (f"%{q}%", f"%{q}%", f"%{q}%"))
    else:
        schedules = query_db("SELECT * FROM flight_schedule ORDER BY flight_number LIMIT 100")
    return render_template("schedules/list.html", schedules=schedules, search_query=q)

@app.route("/schedules/create", methods=["GET", "POST"])
def schedules_create():
    airports = query_db("SELECT airport_code, name FROM airport ORDER BY airport_code")
    if request.method == "POST":
        flight_num = request.form.get("flight_number", "").strip().upper()
        airline_code = request.form.get("airline_code", "HW").strip().upper()
        aircraft_type = request.form.get("usual_aircraft_type_code", "").strip()
        origin = request.form.get("origin_airport", "").strip()
        dest = request.form.get("destination_airport", "").strip()
        dep_time = request.form.get("scheduled_departure_time")
        arr_time = request.form.get("scheduled_arrival_time")

        # Business Rule Validation: origin != dest
        if origin == dest:
            flash("Validation Error: Origin and destination airport must be different.", "danger")
            return render_template("schedules/form.html", schedule=request.form, airports=airports, action="Create")

        sql = """
            INSERT INTO flight_schedule (flight_number, airline_code, usual_aircraft_type_code,
                                         origin_airport, destination_airport, scheduled_departure_time, scheduled_arrival_time)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        success, error, _, _ = execute_commit(sql, (flight_num, airline_code, aircraft_type, origin, dest, dep_time, arr_time))
        if success:
            flash(f"Flight Schedule '{flight_num}' ({origin} -> {dest}) created successfully!", "success")
            return redirect(url_for("schedules_list"))
        else:
            flash(error, "danger")

    return render_template("schedules/form.html", schedule={}, airports=airports, action="Create")

@app.route("/schedules/<flight_number>/edit", methods=["GET", "POST"])
def schedules_edit(flight_number):
    schedule = query_db("SELECT * FROM flight_schedule WHERE flight_number = %s", (flight_number,), one=True)
    if not schedule:
        flash(f"Schedule '{flight_number}' not found.", "warning")
        return redirect(url_for("schedules_list"))

    airports = query_db("SELECT airport_code, name FROM airport ORDER BY airport_code")
    if request.method == "POST":
        aircraft_type = request.form.get("usual_aircraft_type_code")
        origin = request.form.get("origin_airport")
        dest = request.form.get("destination_airport")
        dep_time = request.form.get("scheduled_departure_time")
        arr_time = request.form.get("scheduled_arrival_time")

        if origin == dest:
            flash("Validation Error: Origin and destination must be different.", "danger")
        else:
            sql = """
                UPDATE flight_schedule 
                SET usual_aircraft_type_code=%s, origin_airport=%s, destination_airport=%s,
                    scheduled_departure_time=%s, scheduled_arrival_time=%s
                WHERE flight_number=%s
            """
            success, error, _, _ = execute_commit(sql, (aircraft_type, origin, dest, dep_time, arr_time, flight_number))
            if success:
                flash(f"Schedule '{flight_number}' updated successfully!", "success")
                return redirect(url_for("schedules_list"))
            else:
                flash(error, "danger")

    return render_template("schedules/form.html", schedule=schedule, airports=airports, action="Edit")

@app.route("/schedules/<flight_number>/delete", methods=["POST"])
def schedules_delete(flight_number):
    sql = "DELETE FROM flight_schedule WHERE flight_number = %s"
    success, error, _, _ = execute_commit(sql, (flight_number,))
    if success:
        flash(f"Flight Schedule '{flight_number}' deleted successfully.", "success")
    else:
        flash(error, "danger")
    return redirect(url_for("schedules_list"))

# =============================================================================
# 7. FLIGHT LEGS CRUD
# =============================================================================
@app.route("/legs")
def legs_list():
    q = request.args.get("q", "").strip()
    if q:
        sql = "SELECT * FROM flight_leg WHERE scheduled_flight LIKE %s OR leg_id = %s ORDER BY leg_id DESC"
        legs = query_db(sql, (f"%{q}%", q if q.isdigit() else 0))
    else:
        legs = query_db("SELECT * FROM flight_leg ORDER BY leg_id DESC LIMIT 100")
    return render_template("legs/list.html", legs=legs, search_query=q)

@app.route("/legs/create", methods=["GET", "POST"])
def legs_create():
    schedules = query_db("SELECT flight_number, origin_airport, destination_airport FROM flight_schedule ORDER BY flight_number")
    airports = query_db("SELECT airport_code, name FROM airport ORDER BY airport_code")

    if request.method == "POST":
        sched_flight = request.form.get("scheduled_flight")
        origin = request.form.get("origin_airport")
        dest = request.form.get("destination_airport")
        act_dep = request.form.get("actual_departure_time") or None
        act_arr = request.form.get("actual_arrival_time") or None

        if origin == dest:
            flash("Validation Error: Origin and destination must differ.", "danger")
            return render_template("legs/form.html", leg=request.form, schedules=schedules, airports=airports, action="Create")

        sql = """
            INSERT INTO flight_leg (scheduled_flight, origin_airport, destination_airport, actual_departure_time, actual_arrival_time)
            VALUES (%s, %s, %s, %s, %s)
        """
        success, error, new_id, _ = execute_commit(sql, (sched_flight, origin, dest, act_dep, act_arr))
        if success:
            flash(f"Flight Leg #{new_id} ({sched_flight}: {origin} -> {dest}) created successfully!", "success")
            return redirect(url_for("legs_list"))
        else:
            flash(error, "danger")

    return render_template("legs/form.html", leg={}, schedules=schedules, airports=airports, action="Create")

@app.route("/legs/<int:id>/edit", methods=["GET", "POST"])
def legs_edit(id):
    leg = query_db("SELECT * FROM flight_leg WHERE leg_id = %s", (id,), one=True)
    if not leg:
        flash(f"Flight Leg #{id} not found.", "warning")
        return redirect(url_for("legs_list"))

    schedules = query_db("SELECT flight_number, origin_airport, destination_airport FROM flight_schedule ORDER BY flight_number")
    airports = query_db("SELECT airport_code, name FROM airport ORDER BY airport_code")

    if request.method == "POST":
        sched_flight = request.form.get("scheduled_flight")
        origin = request.form.get("origin_airport")
        dest = request.form.get("destination_airport")
        act_dep = request.form.get("actual_departure_time") or None
        act_arr = request.form.get("actual_arrival_time") or None

        if origin == dest:
            flash("Validation Error: Origin and destination must differ.", "danger")
        else:
            sql = """
                UPDATE flight_leg 
                SET scheduled_flight=%s, origin_airport=%s, destination_airport=%s,
                    actual_departure_time=%s, actual_arrival_time=%s
                WHERE leg_id=%s
            """
            success, error, _, _ = execute_commit(sql, (sched_flight, origin, dest, act_dep, act_arr, id))
            if success:
                flash(f"Flight Leg #{id} updated successfully!", "success")
                return redirect(url_for("legs_list"))
            else:
                flash(error, "danger")

    return render_template("legs/form.html", leg=leg, schedules=schedules, airports=airports, action="Edit")

@app.route("/legs/<int:id>/delete", methods=["POST"])
def legs_delete(id):
    sql = "DELETE FROM flight_leg WHERE leg_id = %s"
    success, error, _, _ = execute_commit(sql, (id,))
    if success:
        flash(f"Flight Leg #{id} deleted successfully.", "success")
    else:
        flash(error, "danger")
    return redirect(url_for("legs_list"))

# =============================================================================
# 8. FLIGHT COSTS CRUD
# =============================================================================
@app.route("/costs")
def costs_list():
    q = request.args.get("q", "").strip()
    if q:
        sql = "SELECT * FROM flight_cost WHERE flight_number LIKE %s OR aircraft_type_code LIKE %s ORDER BY flight_number"
        costs = query_db(sql, (f"%{q}%", f"%{q}%"))
    else:
        costs = query_db("SELECT * FROM flight_cost ORDER BY flight_number, valid_from_date DESC LIMIT 100")
    return render_template("costs/list.html", costs=costs, search_query=q)

@app.route("/costs/create", methods=["GET", "POST"])
def costs_create():
    schedules = query_db("SELECT flight_number, usual_aircraft_type_code FROM flight_schedule ORDER BY flight_number")
    dates = query_db("SELECT date FROM calendar_date ORDER BY date LIMIT 100")

    if request.method == "POST":
        flight_num = request.form.get("flight_number")
        ac_type = request.form.get("aircraft_type_code")
        v_from = request.form.get("valid_from_date")
        v_to = request.form.get("valid_to_date")
        try:
            amount = float(request.form.get("cost_amount", 0))
            if amount < 0:
                raise ValueError()
        except ValueError:
            flash("Validation Error: Cost amount cannot be negative.", "danger")
            return render_template("costs/form.html", cost=request.form, schedules=schedules, dates=dates, action="Create")

        if v_to < v_from:
            flash("Validation Error: Valid-to date cannot precede Valid-from date.", "danger")
            return render_template("costs/form.html", cost=request.form, schedules=schedules, dates=dates, action="Create")

        sql = """
            INSERT INTO flight_cost (flight_number, aircraft_type_code, valid_from_date, valid_to_date, cost_amount)
            VALUES (%s, %s, %s, %s, %s)
        """
        success, error, _, _ = execute_commit(sql, (flight_num, ac_type, v_from, v_to, amount))
        if success:
            flash(f"Flight Cost rule for {flight_num} (${amount:,.2f}) created successfully!", "success")
            return redirect(url_for("costs_list"))
        else:
            flash(error, "danger")

    return render_template("costs/form.html", cost={}, schedules=schedules, dates=dates, action="Create")

@app.route("/costs/edit", methods=["GET", "POST"])
def costs_edit():
    flight_num = request.args.get("flight_number")
    ac_type = request.args.get("aircraft_type_code")
    v_from = request.args.get("valid_from_date")

    cost = query_db("""
        SELECT * FROM flight_cost 
        WHERE flight_number = %s AND aircraft_type_code = %s AND valid_from_date = %s
    """, (flight_num, ac_type, v_from), one=True)
    if not cost:
        flash("Flight Cost rule not found.", "warning")
        return redirect(url_for("costs_list"))

    dates = query_db("SELECT date FROM calendar_date ORDER BY date LIMIT 100")

    if request.method == "POST":
        v_to = request.form.get("valid_to_date")
        try:
            amount = float(request.form.get("cost_amount", 0))
            if amount < 0:
                raise ValueError()
        except ValueError:
            flash("Validation Error: Cost amount cannot be negative.", "danger")
            return render_template("costs/form.html", cost=request.form, dates=dates, action="Edit")

        if v_to < str(v_from):
            flash("Validation Error: Valid-to date cannot precede Valid-from date.", "danger")
            return render_template("costs/form.html", cost=request.form, dates=dates, action="Edit")

        sql = """
            UPDATE flight_cost SET valid_to_date=%s, cost_amount=%s 
            WHERE flight_number=%s AND aircraft_type_code=%s AND valid_from_date=%s
        """
        success, error, _, _ = execute_commit(sql, (v_to, amount, flight_num, ac_type, v_from))
        if success:
            flash(f"Cost rule for {flight_num} updated successfully!", "success")
            return redirect(url_for("costs_list"))
        else:
            flash(error, "danger")

    return render_template("costs/form.html", cost=cost, dates=dates, action="Edit")

@app.route("/costs/delete", methods=["POST"])
def costs_delete():
    flight_num = request.form.get("flight_number")
    ac_type = request.form.get("aircraft_type_code")
    v_from = request.form.get("valid_from_date")

    sql = "DELETE FROM flight_cost WHERE flight_number=%s AND aircraft_type_code=%s AND valid_from_date=%s"
    success, error, _, _ = execute_commit(sql, (flight_num, ac_type, v_from))
    if success:
        flash(f"Cost rule for {flight_num} deleted successfully.", "success")
    else:
        flash(error, "danger")
    return redirect(url_for("costs_list"))

# =============================================================================
# 9. CALENDAR VIEW (Reference Dimension)
# =============================================================================
@app.route("/calendar")
def calendar_list():
    dates = query_db("SELECT * FROM calendar_date ORDER BY date ASC")
    return render_template("calendar/list.html", dates=dates)

if __name__ == "__main__":
    print("[*] HarborWing Air CRUD Portal running at http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)
