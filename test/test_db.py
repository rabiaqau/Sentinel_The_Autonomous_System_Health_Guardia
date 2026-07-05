from database.db import Database

db = Database()

result = db.run_query("SELECT sqlite_version();")
print(result)