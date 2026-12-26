"""Deletes every student account and everything saved with it:  py clear_students.py
The admin account, videos and syllabus stay. It shows the list and asks before it deletes."""
import db


def clear(con):
    """Everything tied to a student goes with the account (ON DELETE CASCADE)."""
    con.execute("DELETE FROM users WHERE role='student'")
    con.execute("DELETE FROM tickets")            # help requests sent without an account
    con.execute("DELETE FROM notifications")      # the admin's old messages about these students
    con.execute("DELETE FROM attempts")
    con.commit()
    con.execute("VACUUM")                         # removes the deleted names from the file itself
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def main():
    db.init()
    con = db.connect()
    rows = con.execute("SELECT name,email FROM users WHERE role='student' ORDER BY id").fetchall()
    if not rows:
        return print("\nThere are no student accounts.")
    print(f"\nStudent accounts: {len(rows)}\n")
    for r in rows:
        print(f"  {r['name']}  ({r['email']})")
    print("\nThis deletes these accounts with their subjects, progress, streaks and chats. It cannot be undone.")
    if input("Type DELETE to go on, or press Enter to stop: ").strip().upper() != "DELETE":
        return print("Nothing was deleted.")
    clear(con)
    con.close()
    print("\nDone. All student accounts are deleted. The admin account is safe.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. Nothing was deleted.")
