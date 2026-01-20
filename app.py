from flask import Flask, render_template, session, redirect, url_for, request
import sqlite3
import os

app = Flask(__name__)
app.secret_key = "technest_secret_key"
DB_NAME = "database.db"

# ---------------- DATABASE ----------------
def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    # USERS
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        password TEXT
    )
    """)

    # PRODUCTS
    cur.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        category TEXT,
        price INTEGER,
        image TEXT
    )
    """)

    # INSERT PRODUCTS ONLY ONCE
    count = cur.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if count == 0:
        products = [
            ("iPhone 14", "Mobile", 79999, "images/iphone14.png"),
            ("Samsung Galaxy S23", "Mobile", 74999, "images/samsung_s23.png"),
            ("Redmi Note 12 Pro", "Mobile", 21999, "images/redmi_note12.png"),
            ("OnePlus Nord CE", "Mobile", 24999, "images/oneplus_nord.png"),

            ("MacBook Air M1", "Laptop", 99999, "images/macbook_air.png"),
            ("Dell Inspiron 14", "Laptop", 54999, "images/dell_inspiron.png"),
            ("HP Pavilion 15", "Laptop", 58999, "images/hp_pavilion.png"),
            ("ASUS TUF Gaming", "Laptop", 72999, "images/asus_tuf.png"),

            ("Wireless Headphones", "Accessory", 12999, "images/headphones.png"),
            ("True Wireless Earbuds", "Accessory", 6999, "images/earbuds.png"),
            ("Smart Watch", "Accessory", 19999, "images/smartwatch.png"),
            ("Mechanical Keyboard", "Accessory", 4999, "images/keyboard.png"),
            ("Wireless Mouse", "Accessory", 2999, "images/mouse.png"),
        ]

        cur.executemany(
            "INSERT INTO products (name, category, price, image) VALUES (?,?,?,?)",
            products
        )

    conn.commit()
    conn.close()

# ---------------- HOME ----------------
@app.route("/")
def home():
    conn = get_db()
    products = conn.execute("SELECT * FROM products").fetchall()
    conn.close()
    return render_template("index.html", products=products)

# ---------------- PRODUCT ----------------
@app.route("/product/<int:product_id>")
def product_detail(product_id):
    conn = get_db()
    product = conn.execute(
        "SELECT * FROM products WHERE id=?",
        (product_id,)
    ).fetchone()
    conn.close()

    if not product:
        return "Product not found", 404

    return render_template("product.html", product=product)

# ---------------- AUTH ----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (name,email,password) VALUES (?,?,?)",
                (request.form["name"], request.form["email"], request.form["password"])
            )
            conn.commit()
        except:
            return "User already exists"
        finally:
            conn.close()
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE email=? AND password=?",
            (request.form["email"], request.form["password"])
        ).fetchone()
        conn.close()

        if user:
            session["user"] = user["name"]
            return redirect(url_for("home"))
        return "Invalid credentials"

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

# ---------------- CART (LOGIN REQUIRED) ----------------
@app.route("/add-to-cart/<int:product_id>")
def add_to_cart(product_id):
    if not session.get("user"):
        return redirect(url_for("login"))

    cart = session.get("cart", {})
    cart[str(product_id)] = cart.get(str(product_id), 0) + 1
    session["cart"] = cart
    return redirect(url_for("cart"))


@app.route("/cart")
def cart():
    cart = session.get("cart", {})
    items, total = [], 0

    conn = get_db()
    for pid, qty in cart.items():
        product = conn.execute(
            "SELECT * FROM products WHERE id=?",
            (pid,)
        ).fetchone()
        if product:
            subtotal = product["price"] * qty
            total += subtotal
            items.append({
                "product": product,
                "qty": qty,
                "subtotal": subtotal
            })
    conn.close()

    return render_template("cart.html", items=items, total=total)


@app.route("/increase/<int:product_id>")
def increase(product_id):
    if "cart" in session and str(product_id) in session["cart"]:
        session["cart"][str(product_id)] += 1
    return redirect(url_for("cart"))


@app.route("/decrease/<int:product_id>")
def decrease(product_id):
    if "cart" in session and str(product_id) in session["cart"]:
        if session["cart"][str(product_id)] > 1:
            session["cart"][str(product_id)] -= 1
    return redirect(url_for("cart"))


@app.route("/remove-from-cart/<int:product_id>")
def remove_from_cart(product_id):
    if "cart" in session:
        session["cart"].pop(str(product_id), None)
    return redirect(url_for("cart"))

# ---------------- WISHLIST (LOGIN REQUIRED) ----------------
@app.route("/wishlist")
def wishlist():
    wishlist_ids = session.get("wishlist", [])
    items = []

    conn = get_db()
    for pid in wishlist_ids:
        product = conn.execute(
            "SELECT * FROM products WHERE id=?",
            (pid,)
        ).fetchone()
        if product:
            items.append(product)
    conn.close()

    return render_template("wishlist.html", items=items)


@app.route("/add-to-wishlist/<int:product_id>")
def add_to_wishlist(product_id):
    if not session.get("user"):
        return redirect(url_for("login"))

    wishlist = session.get("wishlist", [])
    if product_id not in wishlist:
        wishlist.append(product_id)
    session["wishlist"] = wishlist
    return redirect(url_for("wishlist"))


@app.route("/remove-from-wishlist/<int:product_id>")
def remove_from_wishlist(product_id):
    wishlist = session.get("wishlist", [])
    if product_id in wishlist:
        wishlist.remove(product_id)
    session["wishlist"] = wishlist
    return redirect(url_for("wishlist"))

# ---------------- CHECKOUT ----------------
@app.route("/checkout")
def checkout():
    if not session.get("user"):
        return redirect(url_for("login"))

    cart = session.get("cart", {})
    items, total = [], 0

    conn = get_db()
    for pid, qty in cart.items():
        product = conn.execute(
            "SELECT * FROM products WHERE id=?",
            (pid,)
        ).fetchone()
        if product:
            subtotal = product["price"] * qty
            total += subtotal
            items.append({
                "product": product,
                "qty": qty,
                "subtotal": subtotal
            })
    conn.close()

    return render_template("checkout.html", items=items, total=total)


@app.route("/place-order", methods=["POST"])
def place_order():
    if not session.get("user"):
        return redirect(url_for("login"))

    session.pop("cart", None)
    return redirect(url_for("success"))


@app.route("/success")
def success():
    return render_template("success.html")

# ---------------- START SERVER ----------------
if __name__ == "__main__":
    init_db()
    app.run(debug=True)
