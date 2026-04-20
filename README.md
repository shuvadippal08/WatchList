# 1. Create the database
mysql -u root -p < schema.sql

# 2. Install Python deps
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# 3. Set your DB credentials
cp .env.example .env   # then edit .env

# 4. Run
python app.py          # → http://localhost:5000