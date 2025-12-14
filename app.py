from flask import Flask, request, jsonify, render_template
from flask_pymongo import PyMongo
from bson.objectid import ObjectId
from datetime import datetime
import os

app = Flask(__name__)

# MongoDB Configuration
app.config["MONGO_URI"] = os.getenv(
    "MONGO_URI", "mongodb://localhost:27017/booktracker"
)
mongo = PyMongo(app)
# Add after: mongo = PyMongo(app)


@app.route("/api/health", methods=["GET"])
def health_check():
    try:
        # Test MongoDB connection
        mongo.db.command("ping")
        return jsonify({"status": "healthy", "database": "connected"})
    except Exception as e:
        return jsonify({"status": "unhealthy", "error": str(e)}), 500


# Helper function to serialize MongoDB documents
def serialize_book(book):
    return {
        "id": str(book["_id"]),
        "title": book["title"],
        "author": book["author"],
        "rating": book["rating"],
        "notes": book.get("notes", ""),
        "date_added": book.get("date_added", ""),
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/books", methods=["GET"])
def get_books():
    books = mongo.db.books.find().sort("date_added", -1)
    return jsonify([serialize_book(book) for book in books])


@app.route("/api/books", methods=["POST"])
def add_book():
    data = request.json

    if not data.get("title") or not data.get("author"):
        return jsonify({"error": "Title and author are required"}), 400

    rating = data.get("rating", 0)
    if not isinstance(rating, (int, float)) or rating < 0 or rating > 5:
        return jsonify({"error": "Rating must be between 0 and 5"}), 400

    book = {
        "title": data["title"],
        "author": data["author"],
        "rating": rating,
        "notes": data.get("notes", ""),
        "date_added": datetime.utcnow().isoformat(),
    }

    result = mongo.db.books.insert_one(book)
    book["_id"] = result.inserted_id

    return jsonify(serialize_book(book)), 201


@app.route("/api/books/<book_id>", methods=["PUT"])
def update_book(book_id):
    data = request.json

    update_data = {}
    if "title" in data:
        update_data["title"] = data["title"]
    if "author" in data:
        update_data["author"] = data["author"]
    if "rating" in data:
        rating = data["rating"]
        if not isinstance(rating, (int, float)) or rating < 0 or rating > 5:
            return jsonify({"error": "Rating must be between 0 and 5"}), 400
        update_data["rating"] = rating
    if "notes" in data:
        update_data["notes"] = data["notes"]

    result = mongo.db.books.update_one(
        {"_id": ObjectId(book_id)}, {"$set": update_data}
    )

    if result.matched_count == 0:
        return jsonify({"error": "Book not found"}), 404

    book = mongo.db.books.find_one({"_id": ObjectId(book_id)})
    return jsonify(serialize_book(book))


@app.route("/api/books/<book_id>", methods=["DELETE"])
def delete_book(book_id):
    result = mongo.db.books.delete_one({"_id": ObjectId(book_id)})

    if result.deleted_count == 0:
        return jsonify({"error": "Book not found"}), 404

    return jsonify({"message": "Book deleted successfully"})


@app.route("/api/stats", methods=["GET"])
def get_stats():
    total_books = mongo.db.books.count_documents({})

    pipeline = [{"$group": {"_id": None, "avg_rating": {"$avg": "$rating"}}}]

    result = list(mongo.db.books.aggregate(pipeline))
    avg_rating = round(result[0]["avg_rating"], 2) if result and total_books > 0 else 0

    return jsonify({"total_books": total_books, "average_rating": avg_rating})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
