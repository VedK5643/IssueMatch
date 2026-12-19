import os
import sqlite3
import time
from contextlib import closing

database = os.getenv("DATABASE_URL")


def connect():
    if database:
        import psycopg
        return psycopg.connect(database, connect_timeout=5)
    return sqlite3.connect("activity.db")


def setup():
    with closing(connect()) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS activity (
                visitor TEXT,
                issue BIGINT,
                action TEXT,
                recorded BIGINT,
                PRIMARY KEY (visitor, issue, action)
            )
        """)
        db.commit()


def record(visitor, issue_ids, action):
    now = int(time.time())
    sql = """
        INSERT INTO activity VALUES (?, ?, ?, ?)
        ON CONFLICT (visitor, issue, action)
        DO UPDATE SET recorded = excluded.recorded
    """
    if action == "stop":
        sql = "DELETE FROM activity WHERE visitor = ? AND issue = ? AND action = 'working'"
    if action == "forget":
        sql = "DELETE FROM activity WHERE visitor = ?"
    if database:
        sql = sql.replace("?", "%s")

    with closing(connect()) as db:
        if action == "forget":
            db.execute(sql, (visitor,))
        for issue in issue_ids:
            if action in ["useful", "unsuitable"]:
                clear = "DELETE FROM activity WHERE visitor = ? AND issue = ? AND action IN ('useful','unsuitable')"
                if database:
                    clear = clear.replace("?", "%s")
                db.execute(clear, (visitor, issue))
            if action == "stop":
                db.execute(sql, (visitor, issue))
            elif action != "forget":
                db.execute(sql, (visitor, issue, action, now))
        db.commit()


def counts(visitor):
    now = int(time.time())
    query = """
        SELECT issue,
          SUM(CASE WHEN action = 'view' AND recorded > ? THEN 1 ELSE 0 END),
          SUM(CASE WHEN action = 'working' THEN 1 ELSE 0 END)
        FROM activity
        WHERE visitor <> ?
        GROUP BY issue
    """
    delete = "DELETE FROM activity WHERE recorded <= ?"
    if database:
        query = query.replace("?", "%s")
        delete = delete.replace("?", "%s")
    with closing(connect()) as db:
        db.execute(delete, (now - 48 * 3600,))
        rows = db.execute(query, (now - 24 * 3600, visitor)).fetchall()
        db.commit()
    return {issue: (views, working) for issue, views, working in rows}
