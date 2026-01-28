# Auto-Regenerate Vectorstore Feature

This feature automatically regenerates vectorstores when data is added to the database tables (summaries, experiences, etc.).

## How It Works

When enabled, the system will automatically trigger vectorstore regeneration in the background after:
- Adding/updating documents (`add_document()`) → triggers summaries vectorstore regeneration
- Adding/updating summaries (`add_summary()`) → triggers summaries vectorstore regeneration
- Adding/updating offers (`add_offer()`) → triggers offers vectorstore regeneration

The regeneration runs in the background to avoid blocking database operations.

## Enabling Auto-Regeneration

Set the environment variable `AUTO_REGENERATE_VECTORSTORE=true`:

### Windows (PowerShell)
```powershell
$env:AUTO_REGENERATE_VECTORSTORE="true"
python your_script.py
```

### Windows (Command Prompt)
```cmd
set AUTO_REGENERATE_VECTORSTORE=true
python your_script.py
```

### Linux/Mac
```bash
export AUTO_REGENERATE_VECTORSTORE=true
python your_script.py
```

### In Python Code
```python
import os
os.environ["AUTO_REGENERATE_VECTORSTORE"] = "true"

from database_schema import SummaryDatabase
db = SummaryDatabase("rag_summaries.db")
# Now adding documents/summaries will trigger regeneration
```

## Manual Trigger

You can also manually trigger vectorstore regeneration:

```python
from database_schema import SummaryDatabase

db = SummaryDatabase("rag_summaries.db")

# Regenerate summaries vectorstore
db.trigger_vectorstore_regeneration("summaries", background=True)

# Regenerate experiences vectorstore
db.trigger_vectorstore_regeneration("experiences", background=True)

# Regenerate offers vectorstore
db.trigger_vectorstore_regeneration("offers", background=True)

# Regenerate all vectorstores
db.trigger_vectorstore_regeneration("all", background=True)
```

## For Experiences Table

Since experiences are often added via direct SQL INSERT statements, you can trigger regeneration after adding experiences:

```python
from database_schema import SummaryDatabase

db = SummaryDatabase("rag_summaries.db")
cursor = db.conn.cursor()

# Add experience via SQL
cursor.execute("""
    INSERT INTO experiences (experience_id, title, description, ...)
    VALUES (?, ?, ?, ...)
""", (exp_id, title, desc, ...))
db.conn.commit()

# Trigger experiences vectorstore regeneration
db.trigger_vectorstore_regeneration("experiences", background=True)
```

## Logging

Regeneration activities are logged to `logs/vectorstore_regeneration.log`.

## Background vs Synchronous

- **Background (default)**: Regeneration runs in a separate process, doesn't block your code
- **Synchronous**: Waits for regeneration to complete (can take several minutes)

```python
# Background (non-blocking)
db.trigger_vectorstore_regeneration("summaries", background=True)

# Synchronous (blocking)
db.trigger_vectorstore_regeneration("summaries", background=False)
```

## Disabling Auto-Regeneration

By default, auto-regeneration is disabled. To disable it explicitly:

```python
import os
os.environ["AUTO_REGENERATE_VECTORSTORE"] = "false"
```

Or simply don't set the environment variable.

## Notes

- Regeneration can take several minutes depending on the amount of data
- Background regeneration doesn't provide immediate feedback - check the log file
- If you add multiple items in quick succession, multiple regeneration processes may start (they will handle this gracefully)
- The system uses the existing `rebuild_vectorstore_from_db.py` and `index_experiences_to_vectorstore.py` scripts

