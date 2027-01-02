from flask import jsonify, request
from app import app, db
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, DataError, SQLAlchemyError
from models import User, Product, Category, Order, order_items
from werkzeug.security import generate_password_hash
from werkzeug.security import check_password_hash
from uuid import UUID, uuid4



def validate_product_data(data, require_all=True):
    name = data.get("name")
    price = data.get("price")
    stock = data.get("stock")
    sku = data.get("sku")
    category_id = data.get("category_id")

    # Name validation
    if require_all and name is None:
        return "name is required", 400
    if "name" in data:
        if not isinstance(name, str) or not name.strip():
            return "name cannot be empty", 400
        if len(name.strip()) > 100:
            return "name cannot exceed 100 characters", 422

    # Price validation
    if require_all and price is None:
        return "price is required", 400
    if "price" in data:
        if not isinstance(price, (int, float)) or isinstance(price, bool):
            return "price must be a number", 400
        if price <= 0:
            return "price must be greater than 0", 422

    # Stock validation
    if "stock" in data:
        if not isinstance(stock, int) or isinstance(stock, bool):
            return "stock must be an integer", 400
        if stock < 0:
            return "stock must be 0 or greater", 422

    # SKU validation
    if require_all or "sku" in data:
        if not isinstance(sku, str) or not sku.strip():
            return "sku is required and cannot be empty", 400
        if len(sku.strip()) > 20:
            return "sku cannot exceed 20 characters", 422

    # Category ID validation
    if require_all or "category_id" in data:
        if not isinstance(category_id, str) or not category_id.strip():
            return "category_id is required", 400

    return None, None

@app.route("/products", methods=["GET"])
def get_products():
    products = Product.query.all()
    return jsonify([product.to_dict() for product in products]), 200


@app.route("/products/<uuid:product_id>", methods=["GET"])
def get_product(product_id):
    product = db.session.get(Product, product_id)

    if product is None:
        return jsonify({"error": "Product not found"}), 404

    return jsonify(product.to_dict()), 200


#POST - Create a new product

@app.route("/products", methods=["POST"])
def create_product():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be JSON"}), 400

    error, code = validate_product_data(data, require_all=True)
    if error:
        return jsonify({"error": error}), code


    try:
        category = db.session.get(Category, data["category_id"].strip())

        if category is None:
            return jsonify({"error": "Category not found"}), 400

        product = Product(
            category_id=category.id,
            sku=data["sku"].strip(),
            name=data["name"].strip(),
            price=data["price"],
            stock=data.get("stock", 0)
        )

        db.session.add(product)
        db.session.commit()
        return jsonify(product.to_dict()), 201

    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Product data conflicts with existing data or constraints"}), 409

    except DataError:
        db.session.rollback()
        return jsonify({"error": "Invalid category_id or product_data"}), 400

    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "A database error occured"}), 500

    except Exception as e:
        db.session.rollback()
        print(e)
        return jsonify({"error": "An unexpected error occurred"}), 500

# PUT - Update an existing product
@app.route("/products/<uuid:product_id>", methods=["PUT"])
def update_product(product_id):
    product = db.session.get(Product, product_id)

    if product is None:
        return jsonify({"error": "Product not found"}), 404

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return jsonify({"error": "Request body must be JSON"}), 400

    error, code = validate_product_data(data, require_all=False)
    if error:
        return jsonify({"error": error}), code

    try:
        if "category_id" in data:
            category = db.session.get(Category, data["category_id"].strip())
            if category is None:
                return jsonify({"error": "Category not found"}), 404
            product.category_id = category.id

        if "sku" in data:
            product.sku = data["sku"].strip()

        if "name" in data:
            product.name = data["name"].strip()

        if "price" in data:
            product.price = data["price"]

        if "stock" in data:
            product.stock = data["stock"]

        db.session.commit()
        return jsonify(product.to_dict()), 200

    except IntegrityError:
            db.session.rollback()
            return jsonify({"error": "Product data conflicts with existing data or constraints"}), 409
    except DataError:
                db.session.rollback()
                return jsonify({"error": "Invalid category_id or product_data"}), 400   
    except SQLAlchemyError:
                db.session.rollback()
                return jsonify({"error": "A database error occured"}), 500
    except Exception as e:
                db.session.rollback()
                print(e)
                return jsonify({"error": "An unexpected error occurred"}), 500

@app.route("/products/<uuid:product_id>", methods=["DELETE"])
def delete_product(product_id):
     product = db.session.get(Product, product_id)

     if product is None:
          return jsonify({"error": "Product not found"}), 404
     
     try:
          linked_orders = len(product.orders)

          if linked_orders > 0:
               return jsonify({"error": f"Cannot delete product. {linked_orders} order(s) are still linked to this product."}), 400

          db.session.delete(product)
          db.session.commit()
          return jsonify({"message": "Product deleted succesfully"}), 200

     except IntegrityError:
          db.session.rollback()
          return jsonify({"error": "Product is still referenced by existing orders"}), 409
     except SQLAlchemyError:
          db.session.rollback()
          return jsonify({"error": "A database error occurred"}), 500
     except Exception:
          db.session.rollback()
          return jsonify({"error": "An unexpected error occured"}), 500

          

    
                                

# POST - Register a new user
@app.route("/users/register", methods=["POST"])
def register_user():


    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not all(
        data.get(field)
        for field in ["name", "username", "email", "password"]):
        return jsonify({
            "error": "name, username, email, and password are required"}), 400

    user = User(
        name=data["name"],
        username=data["username"],
        email=data["email"],
        password_hash=generate_password_hash(data["password"]))
    try:
        db.session.add(user)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Email already registered"}), 409

    return jsonify(user.to_dict()), 201





# GET - Test koneksi database
@app.route("/database", methods=["GET"])
def database_connection():

    result = db.session.execute(
    text("SELECT current_database()"))

    return jsonify({
        "status" : "connected",
        "database": result.scalar()}), 200

@app.route("/users/<uuid:user_id>", methods=["GET"])
def get_user(user_id):


    user = db.session.get(User, user_id)

    
    if user is None:
        return jsonify({
            "error": "User not found"}), 404

    return jsonify(user.to_dict()), 200

# GET Retreive all categories
@app.route("/categories", methods=["GET"])
def get_categories():
     categories = Category.query.all()
     return jsonify([category.to_dict() for category in categories]), 200

# GET Retreive category by ID
@app.route("/categories/<uuid:category_id>", methods=["GET"])
def get_category(category_id):
     category = db.session.get(Category, category_id)

     if category is None:
          return jsonify({"error": "Category not found"}), 404

     products = Product.query.filter_by(category_id=category.id).all()

     data = category.to_dict()
     data["products"] = [product.to_dict() for product in products]

     return jsonify(data), 200



# POST - Create a new category
@app.route("/categories", methods=["POST"])
def create_category():
     data = request.get_json(silent=True)

     if not isinstance(data, dict):
        return jsonify({"error": "Request body must be JSON"}), 400

     name = data.get("name")

     if name is None:
        return jsonify({"error": "name is required"}), 400

     if not isinstance(name, str) or not name.strip():
        return jsonify({"error": "name must be a non-empty string"}), 400

     try:
          category = Category(name=name.strip())

          db.session.add(category)
          db.session.commit()

          return jsonify(category.to_dict()), 201

     except IntegrityError:
          db.session.rollback()
          return jsonify({"error": "Category name already exist"}), 409

     except DataError:
          db.session.rollback()
          return jsonify({"error": "Invalid category data"}), 422
     except SQLAlchemyError:
          db.session.rollback()
          return jsonify({"error": "A database error occurred"}), 500
     except Exception as e:
          db.session.rollback()
          print(e)
          return jsonify({"error": "An unexpected error occurred"}), 500


# PUT - Update existing category
@app.route("/categories/<uuid:category_id>", methods=["PUT"])
def update_category(category_id):
     try:
          category = db.session.get(Category, category_id)

          if category is None:
               return jsonify({"error": "Category not found"}), 404

          data = request.get_json(silent=True)

          if not isinstance(data, dict):
               return jsonify({"error": "Request body must be JSON"}), 400

          name = data.get("name")

          if name is None:
               return jsonify({"error": "name is required"}), 400

          if not isinstance(name, str) or not name.strip():
               return jsonify({"error": "name must be a non-empty string"}), 400

          category.name = name.strip()
          db.session.commit()

          return jsonify(category.to_dict()), 200

     except IntegrityError:
          db.session.rollback()
          return jsonify({"error": "Category name already exists"}), 409
     except DataError:
          db.session.rollback()
          return jsonify({"error": "Invalid category data"}), 422
     except SQLAlchemyError:
          db.session.rollback()
          return jsonify({"error": "A database error occurred"}), 500
     except Exception:
          db.session.rollback()
          return jsonify({"error": "An unexpected error occured"}), 500



# DELETE - Delete an existing category
@app.route("/categories/<uuid:category_id>", methods=["DELETE"])
def delete_category(category_id):
    try:
        category = db.session.get(Category, category_id)

        if category is None:
            return jsonify({"error": "Category not found"}), 404

        product = Product.query.filter_by(category_id=category_id).first()

        if product is not None:
            return jsonify({"error": "Category is still referenced by products"}), 409

        db.session.delete(category)
        db.session.commit()

        return jsonify({"message": "Category deleted successfully"}), 200

    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Category cannot be deleted"}), 409
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "A database error occurred"}), 500
    except Exception:
        db.session.rollback()
        return jsonify({"error": "An unexpected error occurred"}), 500

# POST - User login
@app.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be JSON"}), 400

    email = data.get("email")
    password = data.get("password")

    if email is None or password is None:
        return jsonify({"error": "Email and password are required"}), 400

    if not isinstance(email, str) or not email.strip():
        return jsonify({"error": "Invalid email"}), 400

    if not isinstance(password, str) or not password.strip():
        return jsonify({"error": "Invalid password"}), 400

    try:
        user = User.query.filter_by(email=email.strip()).first()

        if user is None or not check_password_hash(user.password_hash, password):
            return jsonify({"error": "Invalid email or password"}), 401

        user_data = user.to_dict()
        user_data.pop("password_hash", None)
        user_data.pop("password", None)

        return jsonify(user_data), 200

    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "A database error occurred"}), 500
    except Exception:
        db.session.rollback()
        return jsonify({"error": "An unexpected error occurred"}), 500

def parse_uuid(value):
    if not isinstance(value, str):
        return None
    try:
        return UUID(value)
    except ValueError:
        return None


def serialize_order(order):
    rows = db.session.execute(
        order_items.select().where(order_items.c.order_id == order.id)
    ).mappings().all()

    items = [
        {
            "product_id": str(row["product_id"]),
            "quantity": row["quantity"],
            "unit_price": str(row["unit_price"])
        }
        for row in rows
    ]

    total = sum(row["quantity"] * row["unit_price"] for row in rows)

    return {
        "id": str(order.id),
        "user_id": str(order.user_id),
        "order_code": order.order_code,
        "status": order.status,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "items": items,
        "total": str(total)
    }


def validate_order_items(items):
    if not isinstance(items, list) or not items:
        return None, (jsonify({"error": "items must be a non-empty list"}), 400)

    rows = []
    product_ids = set()

    for item in items:
        if not isinstance(item, dict):
            return None, (jsonify({"error": "Invalid order item"}), 400)

        product_id = parse_uuid(item.get("product_id"))
        quantity = item.get("quantity")

        if product_id is None:
            return None, (jsonify({"error": "Invalid product ID"}), 400)

        if type(quantity) is not int or quantity <= 0:
            return None, (jsonify({"error": "Quantity must be a positive integer"}), 400)

        if product_id in product_ids:
            return None, (jsonify({"error": "Duplicate product in order items"}), 400)

        product = db.session.get(Product, product_id)

        if product is None:
            return None, (jsonify({"error": "Product not found"}), 404)

        product_ids.add(product_id)

        rows.append({
            "id": uuid4(),
            "product_id": product_id,
            "quantity": quantity,
            "unit_price": product.price
        })

    return rows, None    

# GET - Get all orders
@app.route("/orders", methods=["GET"])
def get_orders():
    try:
        orders = Order.query.all()

        return jsonify([serialize_order(order) for order in orders]), 200

    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "A database error occurred"}), 500
    except Exception:
        db.session.rollback()
        return jsonify({"error": "An unexpected error occurred"}), 500

# GET - Get an existing order
@app.route("/orders/<uuid:order_id>", methods=["GET"])
def get_order(order_id):
    try:
        order = db.session.get(Order, order_id)

        if order is None:
            return jsonify({"error": "Order not found"}), 404

        return jsonify(serialize_order(order)), 200

    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "A database error occurred"}), 500
    except Exception:
        db.session.rollback()
        return jsonify({"error": "An unexpected error occurred"}), 500

# POST - Create a new order
@app.route("/orders", methods=["POST"])
def create_order():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be JSON"}), 400

    user_id = parse_uuid(data.get("user_id"))
    order_code = data.get("order_code")
    status = data.get("status", "Pending")
    items = data.get("items")

    if user_id is None:
        return jsonify({"error": "Invalid user ID"}), 400

    if not isinstance(order_code, str) or not order_code.strip():
        return jsonify({"error": "order_code is required"}), 400

    if status not in ("Pending", "Completed", "Canceled"):
        return jsonify({"error": "Invalid order status"}), 400

    try:
        user = db.session.get(User, user_id)

        if user is None:
            return jsonify({"error": "User not found"}), 404

        rows, error = validate_order_items(items)

        if error is not None:
            return error

        order = Order(user_id=user_id, order_code=order_code.strip(), status=status)

        db.session.add(order)
        db.session.flush()

        for row in rows:
            row["order_id"] = order.id

        db.session.execute(order_items.insert(), rows)

        result = serialize_order(order)
        db.session.commit()

        return jsonify(result), 201

    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Order data conflicts with existing data"}), 409
    except DataError:
        db.session.rollback()
        return jsonify({"error": "Invalid order data"}), 422
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "A database error occurred"}), 500
    except Exception:
        db.session.rollback()
        return jsonify({"error": "An unexpected error occurred"}), 500

# PUT - Update an existing order
@app.route("/orders/<uuid:order_id>", methods=["PUT"])
def update_order(order_id):
    try:
        order = db.session.get(Order, order_id)

        if order is None:
            return jsonify({"error": "Order not found"}), 404

        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({"error": "Request body must be JSON"}), 400

        if "status" not in data and "items" not in data:
            return jsonify({"error": "No valid fields to update"}), 400

        if "status" in data:
            status = data.get("status")

            if status not in ("Pending", "Completed", "Canceled"):
                return jsonify({"error": "Invalid order status"}), 400

        rows = None

        if "items" in data:
            rows, error = validate_order_items(data.get("items"))

            if error is not None:
                return error

        if "status" in data:
            order.status = data["status"]

        if rows is not None:
            db.session.execute(order_items.delete().where(order_items.c.order_id == order_id))

            for row in rows:
                row["order_id"] = order.id

            db.session.execute(order_items.insert(), rows)

        result = serialize_order(order)
        db.session.commit()

        return jsonify(result), 200

    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Order data conflicts with existing data"}), 409
    except DataError:
        db.session.rollback()
        return jsonify({"error": "Invalid order data"}), 422
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "A database error occurred"}), 500
    except Exception:
        db.session.rollback()
        return jsonify({"error": "An unexpected error occurred"}), 500

# DELETE - Delete an existing order
@app.route("/orders/<uuid:order_id>", methods=["DELETE"])
def delete_order(order_id):
    try:
        order = db.session.get(Order, order_id)

        if order is None:
            return jsonify({"error": "Order not found"}), 404

        db.session.delete(order)
        db.session.commit()

        return jsonify({"message": "Order deleted successfully"}), 200

    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Order cannot be deleted"}), 409
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"error": "A database error occurred"}), 500
    except Exception:
        db.session.rollback()
        return jsonify({"error": "An unexpected error occurred"}), 500

