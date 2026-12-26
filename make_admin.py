"""Makes your admin account:  py make_admin.py
Run it again any time to set a new ID and password. It only works in this folder, never from the website."""
import getpass
import os

os.environ["NO_FEEDS"] = "1"
import app as A  # noqa: E402
import db  # noqa: E402


def main():
    with A.app.app_context():
        old = db.one("SELECT email FROM users WHERE role='admin' AND must_change=0")
        if old:
            print(f"\nYou already have an admin account. Its ID is: {old['email']}")
            if input("Set a new ID and password for it? (y/n) ").strip().lower() != "y":
                return print("Nothing was changed.")
        print("\nChoose your admin login.")
        while True:
            name = input("Your name: ")
            login = input("Admin ID or email (not your student email): ")
            pw = getpass.getpass("Password, 8 or more characters (it stays hidden while you type): ")
            if pw != getpass.getpass("Password again: "):
                print("\nThe two passwords are different. Try again.\n")
                continue
            try:
                login = A.set_admin(name, login, pw)
                return print(f"\nDone. Open the app and log in with this ID: {login}")
            except A.Fail as e:
                print(f"\n{e.message}\nTry again.\n")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. Nothing was changed.")
