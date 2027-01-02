from flask import jsonify, request
from app import app, db
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, DataError, SQLAlchemyError
from models import User, Product, Category
from werkzeug.security import generate_password_hash
from werkzeug.security import check_password_hash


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
