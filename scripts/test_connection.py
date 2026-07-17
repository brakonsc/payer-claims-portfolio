"""
Quick sanity check that .env, docker-compose, and psycopg2 are all talking
to each other correctly before we build anything on top of it.

Run this after `docker compose up -d` and `pip install -r requirements.txt`.
"""

import os

import psycopg2
from dotenv import load_dotenv

load_dotenv()  # reads .env in the project root

conn_params = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": os.getenv("POSTGRES_PORT", "5432"),
    "dbname": os.getenv("POSTGRES_DB", "synpuf_claims"),
    "user": os.getenv("POSTGRES_USER", "synpuf_user"),
    "password": os.getenv("POSTGRES_PASSWORD"),
}

try:
    conn = psycopg2.connect(**conn_params)
    cur = conn.cursor()
    cur.execute("SELECT version();")
    version = cur.fetchone()[0]
    print("✅ Connected successfully.")
    print(f"Postgres version: {version}")
    cur.close()
    conn.close()
except psycopg2.OperationalError as e:
    print("❌ Could not connect. Common causes:")
    print("  - docker compose isn't running (`docker compose up -d`)")
    print("  - .env doesn't exist yet (copy .env.example -> .env)")
    print("  - wrong port if something else is already using 5432")
    print(f"\nOriginal error:\n{e}")
