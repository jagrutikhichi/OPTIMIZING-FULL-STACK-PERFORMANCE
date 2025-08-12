import sqlite3
import json

# Connect to SQLite database
conn = sqlite3.connect('flask_profiler.db')
cursor = conn.cursor()

# Fetch all data from the measurements table
cursor.execute("SELECT * FROM measurements")
rows = cursor.fetchall()

# Fetch column names
columns = [description[0] for description in cursor.description]

# Convert rows to list of dictionaries
data = [dict(zip(columns, row)) for row in rows]

# Write to JSON file
with open('measurements.json', 'w', encoding='utf-8') as f:
    json.dump(data, f, indent=4)

# Close the connection
conn.close()

print("✅ Conversion complete. Data saved to 'measurements.json'")
