from __future__ import annotations
import os
from flask import Flask, jsonify, request, render_template, abort
from flask_cors import CORS
from dotenv import load_dotenv
import mysql.connector
from db import get_connection, ping

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY","dot-secret")
CORS(app)

def row_to_dict(cursor, row: tuple) -> dict:
    cols = [d[0] for d in cursor.description]
    return dict(zip(cols,row))

def ok(data=None,msg:str="ok",status:int=200):
    payload = {"status":"success","message":msg}
    if data is not None:
        payload["data"] = data
    return jsonify(payload),status

def err(msg:str,status:int=400):
    return jsonify({"status":"error","message":msg}),status

ALLOWED_GENERES = {
    "Action", "Animation", "Comedy", "Documentary", "Drama",
    "Fantasy", "Horror", "Romance", "Sci-Fi", "Thriller", "Other"
}


## FRONTEND
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/health")
def health():
    db_ok = ping()
    return ok({"db":db_ok},status=200 if db_ok else 503)



@app.route("/api/movies",methods=["GET"])
def list_movies():
    genre = request.args.get("genre","").strip()
    watched = request.args.get("watched","").strip().lower()
    search = request.args.get("q","").strip()
    
    filters, params = [], []
    if genre:
        filters.append("genre = %s")
        params.append(genre)
    
    if watched in ("true","1","yes"):
        filters.append("watched = TRUE")
    elif watched in("false","0","no"):
        filters.append("watched = FALSE")
    
    if search:
        filters.append("title LIKE %s")
        params.append(f"%{search}%")
    
    
    where = ("WHERE " + " AND ".join(filters)) if filters else ""
    sql = f"""
        SELECT id, title, genre, watched, rating, notes,
               added_on, updated_on
        FROM movies
        {where}
        ORDER BY added_on DESC
    """
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        rows = [row_to_dict(cur, r) for r in cur.fetchall()]
        # convert datetime → string & bool fix
        for r in rows:
            r["watched"]    = bool(r["watched"])
            r["added_on"]   = r["added_on"].isoformat()  if r["added_on"]   else None
            r["updated_on"] = r["updated_on"].isoformat() if r["updated_on"] else None
        return ok(rows)
    except mysql.connector.Error as e:
        return err(str(e), 500)
    finally:
        conn.close()
        

@app.route("/api/movies",methods=["POST"])
def add_movie():
    body = request.get_json(silent=True) or {}
    title = (body.get("title") or "").strip()
    genre  = (body.get("genre") or "Other").strip()
    watched = bool(body.get("watched", False))
    rating = body.get("rating")
    notes  = (body.get("notes") or "").strip() or None
    
    if not title:
        return err("'title' is required")
    if genre not in ALLOWED_GENERES:
        return err(f"'genre' must be one of : {', '.join(sorted(ALLOWED_GENERES))}")
    if rating is not None:
        try:
            rating = int(rating)
            if not (1 <= rating <= 10):
                raise ValueError
        except (ValueError,TypeError):
            return err("'rating' must be an integer 1-10")
        
    sql = """
        INSERT INTO movies (title, genre, watched, rating, notes)
        VALUES (%s, %s, %s, %s, %s)
    """
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(sql, (title, genre, watched, rating, notes))
        conn.commit()
        new_id = cur.lastrowid

        cur.execute("SELECT id, title, genre, watched, rating, notes, added_on, updated_on FROM movies WHERE id = %s", (new_id,))
        row = row_to_dict(cur, cur.fetchone())
        row["watched"]    = bool(row["watched"])
        row["added_on"]   = row["added_on"].isoformat()
        row["updated_on"] = row["updated_on"].isoformat()
        return ok(row, "Movie added", 201)
    except mysql.connector.Error as e:
        conn.rollback()
        return err(str(e), 500)
    finally:
        conn.close()
        
        
        
@app.route("/api/movies/<int:movie_id>",methods=["GET"])
def get_movie(movie_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, title, genre, watched, rating, notes , added_on, updated_on FROM movies where id = %s",
            (movie_id,)
        )
        row = cur.fetchone()
        if not row:
            return err("Movie not found",404)
        data = row_to_dict(cur,row)
        data["watched"] = bool(data["watched"])
        data["added_on"] = data["added_on"].isoformat()
        data["updated_on"] = data["updated_on"].isoformat()
        
        return ok(data)
    finally:
        conn.close()
        
## may occur error here

@app.route("/api/movies/<int:movie_id>",methods=["PUT"])
def update_movie(movie_id):
    body = request.get_json(silent=True) or {}

    title   = (body.get("title") or "").strip()
    genre   = (body.get("genre") or "").strip()
    watched = body.get("watched")
    rating  = body.get("rating")
    notes   = body.get("notes")

    if not title:
        return err("'title' is required")
    if genre and genre not in ALLOWED_GENERES:
        return err(f"'genre' must be one of: {', '.join(sorted(ALLOWED_GENERES))}")
    if rating is not None:
        try:
            rating = int(rating)
            if not (1 <= rating <= 10):
                raise ValueError
        except (ValueError, TypeError):
            return err("'rating' must be an integer 1-10")

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id FROM movies WHERE id = %s", (movie_id,))
        if not cur.fetchone():
            return err("Movie not found", 404)

        cur.execute("""
            UPDATE movies
            SET title = %s, genre = %s, watched = %s, rating = %s, notes = %s
            WHERE id = %s
        """, (title, genre or "Other", bool(watched), rating, notes or None, movie_id))
        conn.commit()
        
        cur.execute("SELECT id, title, genre, watched, rating, notes, added_on, updated_on FROM movies WHERE id = %s", (movie_id,))
        row = row_to_dict(cur, cur.fetchone())
        row["watched"]    = bool(row["watched"])
        row["added_on"]   = row["added_on"].isoformat()
        row["updated_on"] = row["updated_on"].isoformat()
        return ok(row, "Movie updated")
    except mysql.connector.Error as e:
        conn.rollback()
        return err(str(e), 500)
    finally:
        conn.close()
        
        
@app.route("/api/movies/<int:movie_id>/watched",methods=["PATCH"])
def toggle_watched(movie_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT watched FROM movies WHERE id = %s", (movie_id,))
        row = cur.fetchone()
        if not row:
            return err("Movie not found", 404)

        new_state = not bool(row[0])
        cur.execute("UPDATE movies SET watched = %s WHERE id = %s", (new_state, movie_id))
        conn.commit()
        return ok({"id": movie_id, "watched": new_state}, "Watched status toggled")
    except mysql.connector.Error as e:
        conn.rollback()
        return err(str(e), 500)
    finally:
        conn.close()
        

@app.route("/api/movies/<int:movie_id>",methods=["DELETE"])
def delete_movies(movie_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id FROM movies WHERE id = %s",(movie_id,))
        if not cur.fetchone():
            return err("Movie Not Found",404)
        cur.execute("DELETE FROM movies WHERE id = %s",(movie_id,))
        conn.commit()
        return ok({"id": movie_id},"Movie Deleted")
    except mysql.connector.Error as e:
        conn.rollback()
        return err(str(e),500)
    finally:
        conn.close()
@app.route("/api/genres")
def list_genres():
    return ok(sorted(ALLOWED_GENERES))

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT",5000)),
        debug=os.getenv("FLASK_ENV","True")=="True"
    )